"""Live self-test of the running TTS service (default http://127.0.0.1:8001). Needs only the Python standard library.
Run it on the machine that runs the service (it needs the real Edge voices):   python scripts\\tts_selftest.py
Arabic here is plain Python source (UTF-8), so Windows PowerShell/console encodings cannot corrupt it.
Writes MP3 files to scripts/_tts_out/ - LISTEN to them: only a human ear can judge Egyptian pronunciation."""
import json, os, sys, urllib.error, urllib.request

BASE = (sys.argv[1] if len(sys.argv) > 1 else os.getenv("TTS_URL", "http://127.0.0.1:8001")).rstrip("/")
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_tts_out"); os.makedirs(OUT, exist_ok=True)
CASES = [
    ("01_greeting", "أهلاً بيك، أنا ذكرة، مساعدتك الذكية.", "female"),
    ("02_questions", "إزيك؟ عاملة إيه؟ أقدر أساعدك إزاي النهارده؟", "female"),
    ("03_explain", "خليني أوضحلك الموضوع خطوة بخطوة.", "male"),
    ("04_formal", "تم تحليل البيانات بنجاح.", "male"),
    ("05_mixed", "Hello, أنا ذكرة، وهساعدك في كل اللي تحتاجيه.", "female"),
    ("06_basic", "\u0645\u0631\u062d\u0628\u0627 \u0628\u0643\u060c \u0623\u0646\u0627 \u0630\u0643\u0631\u0629\u060c \u0645\u0633\u0627\u0639\u062f\u062a\u0643 \u0627\u0644\u0630\u0643\u064a\u0629.", "female"),
    ("07_english", "Hello, I am Zakera, your smart assistant.", "female"),
]
WANT = {"female": "edge:ar-EG-SalmaNeural", "male": "edge:ar-EG-ShakirNeural"}

def call(path, payload=None):
    data = None if payload is None else json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(BASE + path, data=data, headers={"Content-Type": "application/json; charset=utf-8"} if data else {})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return r.status, dict(r.headers), r.read()
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers), e.read()
    except Exception as e:
        return 0, {}, repr(e).encode()

s, _, b = call("/health"); print("health:", s, b[:300].decode("utf-8", "replace"))
s, _, b = call("/voices"); voices = json.loads(b) if s == 200 else []
print("voices listed:", len(voices), "| Arabic:", sum(v["language"] == "ar" for v in voices), "(listed != working)")
bad = 0
for name, text, gender in CASES:
    lang = "en" if name.endswith("english") else "ar"
    want = WANT[gender] if lang == "ar" else None
    s, h, body = call("/tts", {"text": text, "language": lang, "voice_id": want, "gender": gender})
    h = {k.lower(): v for k, v in h.items()}
    if s == 200 and body[:3] == b"ID3" or (s == 200 and body[:1] == b"\xff"):
        open(os.path.join(OUT, name + ".mp3"), "wb").write(body)
        used = h.get("x-tts-voice"); fb = h.get("x-tts-fallback") == "1"
        print(f"OK   {name:12} {len(body):7} bytes  voice={used}{'  (FALLBACK, wanted ' + str(want) + ')' if fb else ''}")
    else:
        bad += 1; print(f"FAIL {name:12} HTTP {s}  {body[:300].decode('utf-8', 'replace')}")
print("\nMP3 files:", OUT); print("RESULT:", "all synthesised" if not bad else f"{bad} failed"); sys.exit(1 if bad else 0)
