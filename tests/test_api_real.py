"""Zakera API against the REAL FastAPI/Starlette stack (TestClient) and the REAL index (540 chunks).
The LLM is `none` (extractive mode) unless a test injects `FakeLLM`: a clearly named TEST DOUBLE used to check the plumbing
(translation -> Arabic retrieval -> English generation request). It proves nothing about real translation quality."""
import importlib.util
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
os.environ.update({"WATCH_DATA": "0", "ADMIN_TOKEN": "", "LLM_PROVIDER": "none"})
sys.path.insert(0, str(ROOT / "backend-zakera"))
spec = importlib.util.spec_from_file_location("zakera_app_real", ROOT / "backend-zakera" / "app.py")
zk = importlib.util.module_from_spec(spec); spec.loader.exec_module(zk)
from fastapi.testclient import TestClient  # noqa: E402
from rag import personas  # noqa: E402
from rag.pipeline import detect_language  # noqa: E402

Q_AR = "احكيلي عن صناعة الفخار في مصر"
CHARS = ["egyptian_craftsman", "egyptian_craftswoman", "egyptian_historian"]
AR_QUERY_FOR = "ما هي خطوات صناعة المشبك الدمياطي؟"


class FakeLLM:
    """TEST DOUBLE. Translates the one English question the tests use and records every prompt it receives."""
    name = "fake"
    def __init__(self): self.calls = []
    def generate(self, system, messages, temperature=0.2):
        self.calls.append((system, messages))
        if system == personas.TRANSLATE_SYSTEM:
            return AR_QUERY_FOR if "Damietta" in messages[-1]["content"] else "سؤال"
        return "Short answer from the context [1]."


class Api(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cm = TestClient(zk.app); cls.c = cls.cm.__enter__()

    @classmethod
    def tearDownClass(cls): cls.cm.__exit__(None, None, None)

    def setUp(self):
        zk.engine.llm = None; zk.engine.history.clear(); zk.config.ADMIN_TOKEN = ""

    # ---- existing contract ----------------------------------------------------------------------------------------
    def test_health_reports_index(self):
        d = self.c.get("/health").json()
        self.assertEqual((d["status"], d["chunks"]), ("ok", 540))

    def test_chat_contract_is_preserved_and_answer_is_found_with_real_sources(self):
        d = self.c.post("/chat", json={"question": Q_AR, "session_id": "t1"}).json()
        for k in ("answer", "sources", "references", "found", "mode"): self.assertIn(k, d)
        self.assertTrue(d["found"]); self.assertGreaterEqual(len(d["sources"]), 1)
        self.assertEqual({s["id"] for s in d["sources"]}, {i for r in d["references"] for i in r["source_ids"]})   # nothing cited that was not retrieved
        self.assertEqual((d["language"], d["answer_language"]), ("ar", "ar"))

    def test_off_topic_arabic_is_honestly_not_found(self):
        d = self.c.post("/chat", json={"question": "كم سعر الدولار اليوم؟"}).json()
        self.assertFalse(d["found"]); self.assertEqual(d["sources"], []); self.assertEqual(d["answer"], personas.NOT_FOUND["ar"])

    def test_validation(self):
        self.assertEqual(self.c.post("/chat", json={"question": ""}).status_code, 422)
        self.assertEqual(self.c.post("/chat", json={"question": "x" * 1001}).status_code, 422)
        self.assertEqual(self.c.post("/chat", json={"question": "hi", "character": "pharaoh"}).status_code, 422)
        self.assertEqual(self.c.post("/chat", json={"question": "hi", "language": "fr"}).status_code, 422)
        self.assertEqual(self.c.post("/chat", json={"question": "hi", "session_id": "s" * 101}).status_code, 422)

    def test_crafts_endpoint(self):
        d = self.c.get("/crafts").json(); self.assertGreater(len(d), 3); self.assertIn("name", d[0])

    # ---- security -------------------------------------------------------------------------------------------------
    def test_cors_allows_local_dev_and_rejects_foreign_origins_and_wildcard(self):
        ok = self.c.options("/chat", headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "POST"})
        self.assertEqual(ok.headers.get("access-control-allow-origin"), "http://localhost:5173")
        bad = self.c.options("/chat", headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "POST"})
        self.assertIsNone(bad.headers.get("access-control-allow-origin"))
        self.assertNotEqual(ok.headers.get("access-control-allow-origin"), "*")

    def test_reindex_is_closed_without_a_configured_token(self):
        for h in ({}, {"X-Admin-Token": "anything"}, {"X-Admin-Token": ""}):
            self.assertEqual(self.c.post("/reindex", headers=h).status_code, 503)
        zk.config.ADMIN_TOKEN = "correct-horse"
        self.assertEqual(self.c.post("/reindex", headers={"X-Admin-Token": "wrong"}).status_code, 401)

    # ---- language policy ------------------------------------------------------------------------------------------
    def test_language_detection(self):
        self.assertEqual(detect_language("ما هي خطوات صناعة الفخار؟"), "ar")
        self.assertEqual(detect_language("How is Damietta lattice work made?"), "en")
        self.assertEqual(detect_language("صناعة الفخار pottery"), "ar")      # dominant script wins

    def test_english_question_without_llm_reports_the_limitation_and_invents_nothing(self):
        d = self.c.post("/chat", json={"question": "How is Damietta lattice work made?"}).json()
        self.assertFalse(d["found"]); self.assertEqual(d["sources"], []); self.assertEqual(d["limitation"], "translation_unavailable")
        self.assertEqual(d["answer"], personas.LIMITATION_EN_NEEDS_LLM); self.assertEqual(d["answer_language"], "en")

    def test_english_answer_for_arabic_question_without_llm_is_not_an_arabic_text_in_disguise(self):
        d = self.c.post("/chat", json={"question": Q_AR, "language": "en"}).json()
        self.assertFalse(d["found"]); self.assertEqual(d["limitation"], "translation_unavailable")

    def test_english_question_is_translated_retrieved_in_arabic_and_answered_in_english_with_the_original_sources(self):
        arabic = self.c.post("/chat", json={"question": AR_QUERY_FOR, "session_id": "a"}).json()
        llm = zk.engine.llm = FakeLLM()
        d = self.c.post("/chat", json={"question": "What are the steps of Damietta lattice work?", "session_id": "b"}).json()
        self.assertEqual((d["language"], d["answer_language"]), ("en", "en")); self.assertTrue(d["found"])
        self.assertEqual(d["translated_query"], AR_QUERY_FOR)                           # shown so the translation can be checked
        self.assertEqual(d["sources"], arabic["sources"])                               # same retrieval, original Arabic metadata untouched
        self.assertEqual(d["references"], arabic["references"])
        gen_system, gen_msgs = llm.calls[-1]
        self.assertIn("ANSWER LANGUAGE", gen_system); self.assertIn(AR_QUERY_FOR, gen_msgs[-1]["content"])
        self.assertIn("السياق:", gen_msgs[-1]["content"])                               # the Arabic context is what the model translates from

    def test_unsupported_english_question_is_honest_in_english_for_every_character(self):
        zk.engine.llm = FakeLLM()
        for ch in CHARS:
            d = self.c.post("/chat", json={"question": "What is the capital of France?", "character": ch}).json()
            self.assertFalse(d["found"]); self.assertEqual(d["answer"], personas.NOT_FOUND["en"]); self.assertEqual(d["sources"], [])

    # ---- one knowledge base, three presentation styles --------------------------------------------------------------
    def test_all_characters_get_identical_retrieval_and_citations_and_only_the_style_differs(self):
        out = {}
        for ch in CHARS:
            zk.engine.llm = llm = FakeLLM()
            out[ch] = (self.c.post("/chat", json={"question": Q_AR, "character": ch, "session_id": ch}).json(), llm.calls[-1][0])
        base = out[CHARS[0]][0]
        for ch in CHARS:
            d, system = out[ch]
            self.assertEqual(d["sources"], base["sources"]); self.assertEqual(d["references"], base["references"]); self.assertEqual(d["character"], ch)
            self.assertTrue(system.startswith(importlib.import_module("rag.pipeline").SYSTEM_PROMPT))         # grounding rules come first, untouched
            self.assertIn(personas.STYLE[ch]["ar"], system)
        styles = {out[ch][1] for ch in CHARS}; self.assertEqual(len(styles), 3)
        self.assertIn("1-6", out[CHARS[0]][1]); self.assertIn("المحتوى", out[CHARS[0]][1])            # the style says content rules win

    def test_no_character_means_no_persona_text(self):
        zk.engine.llm = llm = FakeLLM(); self.c.post("/chat", json={"question": Q_AR})
        self.assertNotIn("أسلوب العرض", llm.calls[-1][0])


import importlib  # noqa: E402

if __name__ == "__main__":
    unittest.main()
