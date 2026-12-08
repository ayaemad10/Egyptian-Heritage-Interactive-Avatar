"""Deterministic tests for the TTS stabilisation work. No network: the Edge provider gets fake list/stream functions."""
import asyncio
import json
import sys
import unittest
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient

import app as A
from providers.base import EmptyAudio, InvalidAudio, NetworkFailure, SynthTimeout, validate_audio
from providers.edge import EdgeProvider
from registry import AllVoicesFailed, NoVoice, Registry

ROWS = [
    {"ShortName": "ar-EG-SalmaNeural", "Locale": "ar-EG", "Gender": "Female"},
    {"ShortName": "ar-EG-ShakirNeural", "Locale": "ar-EG", "Gender": "Male"},
    {"ShortName": "ar-SA-ZariyahNeural", "Locale": "ar-SA", "Gender": "Female"},
    {"ShortName": "ar-SA-HamedNeural", "Locale": "ar-SA", "Gender": "Male"},
    {"ShortName": "en-US-AriaNeural", "Locale": "en-US", "Gender": "Female"},
    {"ShortName": "en-US-GuyNeural", "Locale": "en-US", "Gender": "Male"},
]
MP3 = b"ID3\x03" + bytes(600)


class NoAudioReceived(Exception):          # same class name edge-tts uses
    pass


async def list_ok():
    return ROWS


class Fake:
    """Programmable stand-in for edge-tts' streaming call. behaviour[voice] = 'ok' | 'empty' | 'garbage' | 'net' | 'slow' | 'boom' | list of those (per call)."""
    def __init__(self, behaviour=None):
        self.behaviour = behaviour or {}
        self.calls = []                    # (voice, text)

    async def __call__(self, text, name):
        self.calls.append((name, text))
        b = self.behaviour.get(name, "ok")
        if isinstance(b, list):
            seq = [c for c in self.calls if c[0] == name]
            b = b[min(len(seq) - 1, len(b) - 1)]
        if b == "ok":
            return MP3
        if b == "empty":
            raise NoAudioReceived("No audio was received.")
        if b == "garbage":
            return b"x" * 900
        if b == "net":
            raise ConnectionResetError("reset")
        if b == "slow":
            await asyncio.sleep(5)
        if b == "boom":
            raise ValueError("bug")
        return MP3


def make(fake, **kw):
    sleeps = []
    edge = EdgeProvider(list_voices=list_ok, stream=fake, sleep=sleeps.append, **kw)
    return Registry([edge]), sleeps


def client(reg):
    A.registry = reg
    return TestClient(A.app)


def post_utf8(c, payload):
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")      # real Arabic bytes on the wire, not \u escapes
    return c.post("/tts", content=body, headers={"Content-Type": "application/json; charset=utf-8"})


SENTENCES = [
    "أهلاً بيك، أنا ذكرة، مساعدتك الذكية.",
    "إزيك؟ عاملة إيه؟ أقدر أساعدك إزاي النهارده؟",
    "خليني أوضحلك الموضوع خطوة بخطوة.",
    "تم تحليل البيانات بنجاح.",
    "Hello, أنا ذكرة، وهساعدك في كل اللي تحتاجيه.",
    "\u0645\u0631\u062d\u0628\u0627 \u0628\u0643\u060c \u0623\u0646\u0627 \u0630\u0643\u0631\u0629\u060c \u0645\u0633\u0627\u0639\u062f\u062a\u0643 \u0627\u0644\u0630\u0643\u064a\u0629.",
]


class Utf8(unittest.TestCase):
    def test_arabic_reaches_the_engine_unchanged(self):
        fake = Fake(); c = client(make(fake)[0])
        for s in SENTENCES:
            r = post_utf8(c, {"text": s, "language": "auto", "gender": "female"})
            self.assertEqual(r.status_code, 200, r.text)
            self.assertEqual(fake.calls[-1][1], unicodedata.normalize("NFC", s))      # no '?', no loss, no translation
        self.assertEqual(r.headers["content-type"], "audio/mpeg")

    def test_mixed_language_follows_dominant_script_and_keeps_both(self):
        fake = Fake(); c = client(make(fake)[0])
        r = post_utf8(c, {"text": SENTENCES[4]})
        self.assertTrue(r.headers["x-tts-voice"].startswith("edge:ar-"))
        self.assertIn("Hello", fake.calls[-1][1]); self.assertIn("ذكرة", fake.calls[-1][1])

    def test_normalisation_keeps_diacritics_and_punctuation_drops_controls(self):
        t = "مَرْحَباً\u200f بك\x07،\n  كيف الحال؟"
        n = A.normalize_text(t)
        self.assertEqual(n, "مَرْحَباً بك، كيف الحال؟")

    def test_corrupted_question_marks_are_rejected_before_the_engine(self):
        fake = Fake(); c = client(make(fake)[0])
        r = post_utf8(c, {"text": "???? ??? ???????", "language": "ar"})
        self.assertEqual(r.status_code, 400); self.assertEqual(r.json()["detail"]["code"], "encoding_error")
        self.assertEqual(fake.calls, [])

    def test_non_utf8_body_gets_a_clear_400(self):
        c = client(make(Fake())[0])
        body = '{"text": "مرحبا"}'.encode("cp1256")
        r = c.post("/tts", content=body, headers={"Content-Type": "application/json"})
        self.assertEqual(r.status_code, 400); self.assertEqual(r.json()["detail"]["code"], "invalid_json_or_encoding")

    def test_punctuation_only_is_not_sent_to_the_engine(self):
        fake = Fake(); c = client(make(fake)[0])
        r = post_utf8(c, {"text": "؟ ! ..."})
        self.assertEqual(r.status_code, 422); self.assertEqual(fake.calls, [])


class Selection(unittest.TestCase):
    def test_female_and_male_arabic_prefer_the_egyptian_voices(self):
        reg, _ = make(Fake())
        self.assertEqual(reg.pick("ar", None, "female").id, "edge:ar-EG-SalmaNeural")
        self.assertEqual(reg.pick("ar", None, "male").id, "edge:ar-EG-ShakirNeural")
        self.assertEqual([v.id for v in reg.candidates("ar", None, "female")][:3],
                         ["edge:ar-EG-SalmaNeural", "edge:ar-SA-ZariyahNeural", "edge:ar-EG-ShakirNeural"])   # same gender first

    def test_exact_voice_is_kept_when_available(self):
        reg, _ = make(Fake())
        self.assertEqual(reg.pick("ar", "edge:ar-SA-HamedNeural", "female").id, "edge:ar-SA-HamedNeural")

    def test_english_synthesis_uses_an_english_voice(self):
        fake = Fake(); c = client(make(fake)[0])
        r = post_utf8(c, {"text": "Hello, I am Zakera.", "language": "en", "gender": "female"})
        self.assertEqual(r.status_code, 200); self.assertEqual(r.headers["x-tts-voice"], "edge:en-US-AriaNeural")

    def test_arabic_is_never_sent_to_an_english_voice(self):
        rows = [r for r in ROWS if r["ShortName"].startswith("en-")]
        async def only_en(): return rows
        reg = Registry([EdgeProvider(list_voices=only_en, stream=Fake(), sleep=lambda s: None)])
        r = post_utf8(client(reg), {"text": SENTENCES[0], "language": "ar"})
        self.assertEqual(r.status_code, 503); self.assertEqual(r.json()["detail"]["code"], "no_voice")


class Fallback(unittest.TestCase):
    def test_salma_fails_next_arabic_female_speaks_and_headers_tell_the_truth(self):
        fake = Fake({"ar-EG-SalmaNeural": "empty"}); reg, _ = make(fake); c = client(reg)
        r = post_utf8(c, {"text": SENTENCES[0], "language": "ar", "voice_id": "edge:ar-EG-SalmaNeural", "gender": "female"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.headers["x-tts-voice"], "edge:ar-SA-ZariyahNeural")           # the ACTUAL voice
        self.assertEqual(r.headers["x-tts-requested-voice"], "edge:ar-EG-SalmaNeural")
        self.assertEqual(r.headers["x-tts-fallback"], "1"); self.assertEqual(r.headers["x-tts-locale"], "ar_SA")
        self.assertEqual(r.headers["x-tts-provider"], "edge")
        self.assertEqual(r.headers["x-tts-failed-attempts"], "1")

    def test_failed_voice_is_not_reported_as_working_and_is_demoted(self):
        fake = Fake({"ar-EG-SalmaNeural": "empty"}); reg, _ = make(fake); c = client(reg)
        post_utf8(c, {"text": SENTENCES[0], "language": "ar", "gender": "female"})
        info = {v["id"]: v for v in c.get("/voices").json()}
        self.assertEqual(info["edge:ar-EG-SalmaNeural"]["synthesis"], "failed")
        self.assertEqual(info["edge:ar-EG-SalmaNeural"]["last_error"], "empty_audio")
        self.assertEqual(info["edge:ar-SA-ZariyahNeural"]["synthesis"], "ok")
        self.assertEqual(info["edge:ar-EG-ShakirNeural"]["synthesis"], "untested")       # listed != tested
        self.assertEqual(reg.pick("ar", None, "female").id, "edge:ar-SA-ZariyahNeural")  # demoted during the cool-down

    def test_all_voices_fail_returns_502_json_never_empty_200(self):
        fake = Fake({n["ShortName"]: "empty" for n in ROWS}); c = client(make(fake)[0])
        r = post_utf8(c, {"text": SENTENCES[0], "language": "ar"})
        self.assertEqual(r.status_code, 502)
        d = r.json()["detail"]; self.assertEqual(d["code"], "synthesis_failed"); self.assertEqual(d["category"], "empty_audio")
        self.assertEqual(len(d["attempts"]), 3)                                           # bounded: at most MAX_VOICES voices
        self.assertNotIn("أهلاً", json.dumps(d, ensure_ascii=False))                      # user text never echoed
        self.assertEqual(c.get("/health").json()["last_synthesis"]["ok"], False)

    def test_invalid_audio_is_rejected_and_next_voice_is_tried(self):
        fake = Fake({"ar-EG-SalmaNeural": "garbage"}); c = client(make(fake)[0])
        r = post_utf8(c, {"text": SENTENCES[0], "language": "ar", "gender": "female"})
        self.assertEqual(r.status_code, 200); self.assertNotEqual(r.headers["x-tts-voice"], "edge:ar-EG-SalmaNeural")
        self.assertTrue(r.content.startswith(b"ID3"))

    def test_invalid_audio_everywhere_is_an_error(self):
        fake = Fake({n["ShortName"]: "garbage" for n in ROWS}); c = client(make(fake)[0])
        r = post_utf8(c, {"text": SENTENCES[0], "language": "ar"})
        self.assertEqual(r.status_code, 502); self.assertEqual(r.json()["detail"]["category"], "invalid_audio")


class Retry(unittest.TestCase):
    def test_transient_failures_are_retried_with_exponential_backoff_then_succeed(self):
        fake = Fake({"ar-EG-SalmaNeural": ["empty", "net", "ok"]}); reg, sleeps = make(fake)
        r = reg.synthesize_ex(SENTENCES[0], "ar", "edge:ar-EG-SalmaNeural", "female")
        self.assertFalse(r.fallback); self.assertEqual(r.voice.id, "edge:ar-EG-SalmaNeural")
        self.assertEqual(len([c for c in fake.calls if c[0] == "ar-EG-SalmaNeural"]), 3)
        self.assertEqual(sleeps, [0.4, 0.8])

    def test_retries_are_capped_at_three_attempts(self):
        fake = Fake({"ar-EG-SalmaNeural": "empty"}); edge = EdgeProvider(list_voices=list_ok, stream=fake, attempts=10, sleep=lambda s: None)
        voice = edge.voices()[0]
        with self.assertRaises(EmptyAudio): edge.synthesize("مرحبا", voice)
        self.assertEqual(len(fake.calls), 3)

    def test_non_transient_errors_are_not_retried(self):
        fake = Fake({"ar-EG-SalmaNeural": "boom"}); edge = EdgeProvider(list_voices=list_ok, stream=fake, sleep=lambda s: None)
        with self.assertRaises(Exception) as cm: edge.synthesize("مرحبا", edge.voices()[0])
        self.assertEqual(len(fake.calls), 1); self.assertEqual(cm.exception.category, "error")

    def test_network_failure_category(self):
        fake = Fake({"ar-EG-SalmaNeural": "net"}); edge = EdgeProvider(list_voices=list_ok, stream=fake, attempts=2, sleep=lambda s: None)
        with self.assertRaises(NetworkFailure): edge.synthesize("مرحبا", edge.voices()[0])
        self.assertEqual(len(fake.calls), 2)

    def test_timeout_is_a_timeout_not_a_generic_error(self):
        fake = Fake({"ar-EG-SalmaNeural": "slow"}); edge = EdgeProvider(list_voices=list_ok, stream=fake, attempts=2, timeout=0.05, sleep=lambda s: None)
        with self.assertRaises(SynthTimeout): edge.synthesize("مرحبا", edge.voices()[0])
        self.assertEqual(len(fake.calls), 2)

    def test_http_504_when_every_voice_times_out(self):
        fake = Fake({n["ShortName"]: "slow" for n in ROWS}); c = client(make(fake, timeout=0.05, attempts=1)[0])
        r = post_utf8(c, {"text": SENTENCES[0], "language": "ar"})
        self.assertEqual(r.status_code, 504); self.assertEqual(r.json()["detail"]["category"], "timeout")


class AudioValidation(unittest.TestCase):
    def test_validate(self):
        validate_audio(MP3, "audio/mpeg")
        validate_audio(b"\xff\xfb" + bytes(400), "audio/mpeg")
        with self.assertRaises(EmptyAudio): validate_audio(b"", "audio/mpeg")
        with self.assertRaises(InvalidAudio): validate_audio(b"<html>" + bytes(400), "audio/mpeg")
        with self.assertRaises(InvalidAudio): validate_audio(b"RIFF" + bytes(400), "audio/wav")   # no WAVE tag


if __name__ == "__main__":
    unittest.main()
