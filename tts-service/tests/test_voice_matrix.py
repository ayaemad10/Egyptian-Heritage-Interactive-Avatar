"""The six character voice profiles (3 characters x ar/en): distinct, server-side, routed by character + language."""
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import voice_profiles
from providers.edge import EdgeProvider
from registry import Registry
from test_stabilize import Fake, client, post_utf8

ROWS_ALL = [{"ShortName": n, "Locale": n[:5], "Gender": g} for n, g in [
    ("ar-EG-ShakirNeural", "Male"), ("ar-EG-SalmaNeural", "Female"), ("ar-SA-HamedNeural", "Male"),
    ("en-US-GuyNeural", "Male"), ("en-US-AriaNeural", "Female"), ("en-GB-RyanNeural", "Male")]]


async def list_all():
    return ROWS_ALL


class Rec(Fake):
    async def __call__(self, text, name, rate=None, pitch=None):
        self.calls = getattr(self, "calls", []) + [(name, rate, pitch)]
        return await super().__call__(text, name)


def make():
    fake = Rec()
    return fake, Registry([EdgeProvider(list_voices=list_all, stream=fake, sleep=lambda s: None, extra_names=voice_profiles.all_voice_names)])


class VoiceMatrix(unittest.TestCase):
    @patch.dict(os.environ, {}, clear=True)
    def test_six_profiles_have_six_distinct_provider_voice_ids_by_default(self):
        ids = [voice_profiles.resolve(c, l)["voice_id"] for c in voice_profiles.CHARACTERS for l in ("ar", "en")]
        self.assertEqual(len(ids), 6); self.assertEqual(len(set(ids)), 6, ids)
        self.assertTrue(all(i and i.startswith("edge:") for i in ids))
        self.assertTrue(all(voice_profiles.resolve(c, l)["source"] == "default" for c in voice_profiles.CHARACTERS for l in ("ar", "en")))

    @patch.dict(os.environ, {}, clear=True)
    def test_the_two_male_characters_never_share_a_voice_in_either_language(self):
        for lang in ("ar", "en"):
            self.assertNotEqual(voice_profiles.resolve("egyptian_craftsman", lang)["voice_id"], voice_profiles.resolve("egyptian_historian", lang)["voice_id"])

    @patch.dict(os.environ, {}, clear=True)
    def test_historian_arabic_default_is_documented_as_not_egyptian(self):
        row = {r["id"]: r for r in voice_profiles.describe()}["egyptian_historian"]["ar"]
        self.assertIn("not Egyptian", row["accent"])

    @patch.dict(os.environ, {"HISTORIAN_AR_VOICE": "edge:ar-EG-ShakirNeural"}, clear=True)
    def test_env_voice_replaces_default_and_does_not_inherit_the_default_voices_prosody(self):
        r = voice_profiles.resolve("egyptian_historian", "ar")
        self.assertEqual((r["voice_id"], r["source"], r["rate"], r["pitch"]), ("edge:ar-EG-ShakirNeural", "env", None, None))

    @patch.dict(os.environ, {"CRAFTSMAN_EN_VOICE": "en-US-GuyNeural", "CRAFTSMAN_EN_RATE": "+5%"}, clear=True)
    def test_env_prosody_overrides_default_prosody_for_the_same_voice(self):
        r = voice_profiles.resolve("egyptian_craftsman", "en")
        self.assertEqual((r["rate"], r["pitch"]), ("+5%", "-4Hz"))

    @patch.dict(os.environ, {}, clear=True)
    def test_every_character_and_language_reaches_its_own_voice_through_POST_tts(self):
        fake, reg = make(); c = client(reg); got = {}
        text = {"ar": "أهلاً بيك يا فندم", "en": "Welcome, let me show you how it is made."}
        for ch in voice_profiles.CHARACTERS:
            for lang in ("ar", "en"):
                r = post_utf8(c, {"text": text[lang], "language": lang, "character": ch})
                self.assertEqual(r.status_code, 200, r.text); got[(ch, lang)] = r.headers["x-tts-voice"]
                self.assertEqual(r.headers["x-tts-fallback"], "0")
        self.assertEqual(len(set(got.values())), 6, got)
        self.assertEqual(got[("egyptian_historian", "en")], "edge:en-GB-RyanNeural")        # not in Edge's built-in short list: listed via the profile
        self.assertEqual(fake.calls[0], ("ar-EG-ShakirNeural", "-12%", "-6Hz"))              # default prosody reached the engine

    @patch.dict(os.environ, {}, clear=True)
    def test_unavailable_profile_voice_is_reported_as_fallback_never_silently(self):
        rows = [r for r in ROWS_ALL if r["ShortName"] != "ar-SA-HamedNeural"]
        async def lister(): return rows
        fake = Rec(); reg = Registry([EdgeProvider(list_voices=lister, stream=fake, sleep=lambda s: None, extra_names=voice_profiles.all_voice_names)])
        r = post_utf8(client(reg), {"text": "أهلاً", "language": "ar", "character": "egyptian_historian"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.headers["x-tts-fallback"], "1"); self.assertEqual(r.headers["x-tts-requested-voice"], "edge:ar-SA-HamedNeural")

    @patch.dict(os.environ, {"EDGE_KEY": "secret-xyz"}, clear=False)
    def test_characters_endpoint_lists_all_three_and_no_secret(self):
        fake, reg = make(); body = client(reg).get("/characters").json()
        self.assertEqual([r["id"] for r in body], ["egyptian_craftsman", "egyptian_craftswoman", "egyptian_historian"])
        self.assertNotIn("secret-xyz", str(body))


if __name__ == "__main__":
    unittest.main()
