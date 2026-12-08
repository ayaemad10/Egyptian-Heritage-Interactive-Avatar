"""Calls the REAL route handlers of backend-zakera/app.py and tts-service/app.py (fastapi is stubbed, see
tests/support/fake_fastapi.py). Run: python -m unittest tests.test_handlers -v   (from the project root)"""
import hashlib
import importlib.util
import sys
import unittest
from pathlib import Path

# These tests were written for an OFFLINE sandbox where fastapi could not be installed (tests/support/fake_fastapi.py stands in for it).
# With the real package available the stub is both unnecessary and out of date, and the same behaviour is covered against the REAL
# framework in tests/test_api_real.py, so this module only runs when fastapi is absent.
if importlib.util.find_spec("fastapi") is not None:
    raise unittest.SkipTest("real fastapi is installed: see tests/test_api_real.py")

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests" / "support"))
from load_apps import load  # noqa: E402
import fake_fastapi as ff  # noqa: E402

zk = load("backend-zakera", "zakera_app", {"WATCH_DATA": "0", "ADMIN_TOKEN": ""})
tts = load("tts-service", "tts_app", {"TTS_PROVIDERS": "testtone", "TTS_ENABLE_TEST_PROVIDER": "1"})

IDX = [ROOT / "backend-zakera" / "index" / n for n in ("index.pkl", "chunks.json")]
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
HASH_BEFORE = {p.name: sha(p) for p in IDX}
routes = lambda app: {(m, p): fn for m, p, fn in app.routes}


class ZakeraSecurity(unittest.TestCase):
    def test_cors_has_no_wildcard(self):
        origins = zk.app.middleware[0][1]["allow_origins"]
        self.assertNotIn("*", origins)
        self.assertIn("http://localhost:5173", origins)

    def test_parse_origins_rejects_wildcard(self):
        self.assertEqual(zk.security.parse_origins("*"), ["http://localhost:5173", "http://127.0.0.1:5173"])
        self.assertEqual(zk.security.parse_origins("https://a.example, *,https://b.example/"), ["https://a.example", "https://b.example"])

    def test_reindex_disabled_when_token_empty_or_missing(self):
        fn = routes(zk.app)[("POST", "/reindex")]
        for configured in ("", "   "):
            zk.config.ADMIN_TOKEN = configured
            for header in ("", "anything", "   "):
                with self.assertRaises(ff.HTTPException) as c:
                    fn(x_admin_token=header)
                self.assertEqual(c.exception.status_code, 503, (configured, header))

    def test_reindex_rejects_wrong_or_missing_token(self):
        fn = routes(zk.app)[("POST", "/reindex")]
        zk.config.ADMIN_TOKEN = "s3cret-token"
        for header in ("", "wrong", "s3cret-token "):
            with self.assertRaises(ff.HTTPException) as c:
                fn(x_admin_token=header)
            self.assertEqual(c.exception.status_code, 401)

    def test_reindex_accepts_correct_token(self):
        fn = routes(zk.app)[("POST", "/reindex")]
        zk.config.ADMIN_TOKEN = "s3cret-token"
        real = zk.reindex
        zk.reindex = lambda: {"ok": True, "stubbed": True}  # never run a real reindex from a test
        try:
            self.assertEqual(fn(x_admin_token="s3cret-token"), {"ok": True, "stubbed": True})
        finally:
            zk.reindex = real
            zk.config.ADMIN_TOKEN = ""


class ZakeraRoutes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        zk.startup()

    def test_health(self):
        h = routes(zk.app)[("GET", "/health")]()
        self.assertEqual((h["status"], h["chunks"], h["llm"]), ("ok", 540, "none"))

    def test_chat_arabic_found_with_sources(self):
        r = routes(zk.app)[("POST", "/chat")](zk.ChatRequest(question="ازاي بيعملوا المشبك الدمياطي؟", session_id="t"))
        self.assertTrue(r["found"]); self.assertTrue(r["sources"]); self.assertEqual(r["mode"], "extractive")

    def test_chat_offtopic_not_found_no_sources(self):
        r = routes(zk.app)[("POST", "/chat")](zk.ChatRequest(question="سعر الذهب النهاردة", session_id="t"))
        self.assertFalse(r["found"]); self.assertEqual(r["sources"], [])

    def test_chat_empty_question_rejected(self):
        with self.assertRaises(ff.ValidationError):
            zk.ChatRequest(question="", session_id="t")

    def test_index_files_unchanged(self):
        self.assertEqual({p.name: sha(p) for p in IDX}, HASH_BEFORE)


class TtsRoutes(unittest.TestCase):
    def test_tts_returns_valid_wav_both_languages(self):
        from providers.wav import wav_info
        fn = routes(tts.app)[("POST", "/tts")]
        for lang, text in (("ar", "مرحبا بكم في ذاكرة"), ("en", "Hello and welcome")):
            r = fn(tts.TTSRequest(text=text, language=lang))
            self.assertEqual(r.media_type, "audio/wav")
            self.assertGreater(wav_info(r.content)["duration_s"], 0.3)

    def test_tts_errors(self):
        fn = routes(tts.app)[("POST", "/tts")]
        with self.assertRaises(ff.HTTPException) as c: fn(tts.TTSRequest(text="   "))
        self.assertEqual(c.exception.status_code, 400)
        with self.assertRaises(ff.HTTPException) as c: fn(tts.TTSRequest(text="x" * 5000))
        self.assertEqual(c.exception.status_code, 413)
        real = tts.registry; tts.registry = tts.Registry([])
        try:
            with self.assertRaises(ff.HTTPException) as c: fn(tts.TTSRequest(text="مرحبا", language="ar"))
            self.assertEqual(c.exception.status_code, 503)
        finally:
            tts.registry = real

    def test_tts_cors_no_wildcard(self):
        self.assertNotIn("*", tts.app.middleware[0][1]["allow_origins"])
        self.assertEqual(tts.parse_origins("*"), ["http://localhost:5173", "http://127.0.0.1:5173"])

    def test_voices_and_health(self):
        self.assertEqual({v["language"] for v in routes(tts.app)[("GET", "/voices")]()}, {"ar", "en"})
        self.assertEqual(routes(tts.app)[("GET", "/health")]()["status"], "ok")


if __name__ == "__main__":
    unittest.main()
