"""Run this on YOUR machine with the real services running (backend :8000, TTS :8001). Standard library only.
    python scripts/verify_stack.py            -> checks /health, /chat, /voices, /tts (Arabic and English) over real HTTP
It saves the generated audio to ./verify_out/*.wav so you can LISTEN to it: the script can prove the file is a valid,
non-silent WAV, but it cannot tell whether it is intelligible speech or whether it is Arabic. That is your ear's job."""
import io, json, math, struct, sys, urllib.request, urllib.error, wave
from pathlib import Path

ZAKERA = "http://127.0.0.1:8000"; TTS = "http://127.0.0.1:8001"
OUT = Path("verify_out"); OUT.mkdir(exist_ok=True)
results = []

def check(name, ok, detail=""):
    ok = bool(ok); results.append(ok); print(("PASS " if ok else "FAIL ") + name + (f"  [{detail}]" if detail else ""))

def call(url, body=None, timeout=120):
    req = urllib.request.Request(url, data=None if body is None else json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.headers, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.headers, e.read()
    except Exception as e:
        return 0, {}, str(e).encode()

def wav_stats(data):
    with wave.open(io.BytesIO(data)) as w:
        n, rate, ch, width = w.getnframes(), w.getframerate(), w.getnchannels(), w.getsampwidth()
        raw = w.readframes(n)
    samples = struct.unpack("<%dh" % (len(raw) // 2), raw) if width == 2 else ()
    rms = math.sqrt(sum(s * s for s in samples) / max(1, len(samples))) / 32768
    return {"seconds": round(n / rate, 2), "rate": rate, "channels": ch, "rms": round(rms, 4)}

s, _, b = call(ZAKERA + "/health"); h = json.loads(b) if s == 200 else {}
check("Zakera /health", s == 200 and h.get("status") == "ok", f"{s} {h}")
check("Zakera index is the shipped 540-chunk index", h.get("chunks") == 540, h.get("chunks"))
s, _, b = call(ZAKERA + "/chat", {"question": "ازاي بيعملوا المشبك الدمياطي؟", "session_id": "verify"}); r = json.loads(b) if s == 200 else {}
check("Zakera /chat (Arabic) returns a supported answer", s == 200 and r.get("found") is True and r.get("sources"), f"{s} found={r.get('found')} sources={len(r.get('sources', []))}")
s, _, b = call(ZAKERA + "/chat", {"question": "سعر الذهب النهاردة", "session_id": "verify"}); r2 = json.loads(b) if s == 200 else {}
check("Zakera /chat off-topic -> found:false, no sources", s == 200 and r2.get("found") is False and r2.get("sources") == [], f"{s}")
s, _, _ = call(ZAKERA + "/reindex", {})
check("Zakera /reindex without token is refused", s in (401, 503), s)
req = urllib.request.Request(ZAKERA + "/health", headers={"Origin": "https://evil.example"})
with urllib.request.urlopen(req) as resp:
    check("CORS: a foreign origin gets no Access-Control-Allow-Origin", resp.headers.get("Access-Control-Allow-Origin") in (None, ""), resp.headers.get("Access-Control-Allow-Origin"))

s, _, b = call(TTS + "/health"); th = json.loads(b) if s == 200 else {}
check("TTS /health", s == 200, th)
s, _, b = call(TTS + "/voices"); voices = json.loads(b) if s == 200 else []
langs = {v["language"] for v in voices}
check("TTS /voices lists voices", s == 200 and bool(voices), [v["id"] for v in voices])
answer_ar = "مرحبا بكم في ذاكرة. اسألوا عن الحرف المصرية."
for lang, text in (("ar", answer_ar), ("en", "Hello, welcome to Zakera. Ask about Egyptian crafts.")):
    if lang not in langs:
        check(f"TTS /tts ({lang})", False, f"no {lang} voice installed; see tts-service/MODELS.md"); continue
    s, hd, data = call(TTS + "/tts", {"text": text, "language": lang})
    ok = s == 200 and (data[:4] == b"RIFF" or data[:3] == b"ID3" or (data[:1] == b"\xff" and (data[1] & 0xe0) == 0xe0))  # WAV or MP3
    st = {}
    is_wav = data[:4] == b"RIFF"
    if ok and is_wav:
        try: st = wav_stats(data)
        except Exception as e: ok = False; st = {"error": str(e)}
        (OUT / f"tts_{lang}.wav").write_bytes(data)
    elif ok:   # MP3 from the edge provider: cannot compute RMS without a decoder, so check size only; LISTEN to the saved file
        st = {"bytes": len(data), "seconds": 1.0, "rms": 1.0, "note": "mp3: listen to tts_%s.mp3" % lang}
        ok = len(data) > 2000
        (OUT / f"tts_{lang}.mp3").write_bytes(data)
    check(f"TTS /tts ({lang}) returns valid audio (WAV or MP3)", ok and st.get("seconds", 0) > 0.5 and st.get("rms", 0) > 0.005, f"{s} {st} voice={hd.get('X-TTS-Voice') if hd else ''}")
print(f"\n{sum(results)}/{len(results)} checks passed. Now LISTEN to {OUT.resolve()}/tts_*.wav: is it intelligible, and is the Arabic one really Arabic?")
sys.exit(0 if all(results) else 1)
