import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import voice_profiles
from test_stabilize import MP3, Fake, ROWS, client, list_ok, post_utf8
from providers.edge import EdgeProvider
from registry import Registry

ENV = {
    "CRAFTSMAN_AR_VOICE": "edge:ar-EG-ShakirNeural", "CRAFTSMAN_AR_RATE": "-12%", "CRAFTSMAN_AR_PITCH": "-6Hz",
    "CRAFTSWOMAN_AR_VOICE": "ar-EG-SalmaNeural", "HISTORIAN_AR_VOICE": "edge:ar-SA-HamedNeural", "HISTORIAN_AR_RATE": "-5%",
    "CRAFTSMAN_EN_VOICE": "edge:en-US-GuyNeural", "CRAFTSWOMAN_EN_VOICE": "edge:en-US-AriaNeural",
}


class Recording(Fake):
    async def __call__(self, text, name, rate=None, pitch=None):
        self.prosody = getattr(self, "prosody", []) + [(name, rate, pitch)]
        return await super().__call__(text, name)


def make():
    fake = Recording()
    return fake, Registry([EdgeProvider(list_voices=list_ok, stream=fake, sleep=lambda s: None)])


class Characters(unittest.TestCase):
    def test_three_unique_ids_and_correct_genders(self):
        ids = list(voice_profiles.CHARACTERS)
        self.assertEqual(ids, ["egyptian_craftsman", "egyptian_craftswoman", "egyptian_historian"])
        g = {k: v["gender"] for k, v in voice_profiles.CHARACTERS.items()}
        self.assertEqual(g, {"egyptian_craftsman": "male", "egyptian_craftswoman": "female", "egyptian_historian": "male"})   # historian is MALE

    @patch.dict(os.environ, ENV, clear=False)
    def test_resolve_reads_server_side_config_and_validates_prosody(self):
        self.assertEqual(voice_profiles.resolve("egyptian_craftsman", "ar"),
                         {"voice_id": "edge:ar-EG-ShakirNeural", "gender": "male", "rate": "-12%", "pitch": "-6Hz", "source": "env"})
        self.assertEqual(voice_profiles.resolve("egyptian_craftswoman", "ar")["voice_id"], "edge:ar-EG-SalmaNeural")      # bare name accepted
        with patch.dict(os.environ, {"HISTORIAN_AR_RATE": "fast; rm -rf /"}):
            self.assertIsNone(voice_profiles.resolve("egyptian_historian", "ar")["rate"])                                  # junk never forwarded

    @patch.dict(os.environ, ENV, clear=False)
    def test_tts_routes_each_character_to_its_own_voice(self):
        fake, reg = make(); c = client(reg)
        got = {}
        for ch in voice_profiles.CHARACTERS:
            r = post_utf8(c, {"text": "أهلاً بيك يا فندم", "language": "ar", "character": ch})
            self.assertEqual(r.status_code, 200, r.text); got[ch] = r.headers["x-tts-voice"]
        self.assertEqual(got, {"egyptian_craftsman": "edge:ar-EG-ShakirNeural", "egyptian_craftswoman": "edge:ar-EG-SalmaNeural",
                               "egyptian_historian": "edge:ar-SA-HamedNeural"})
        self.assertEqual(fake.prosody[0], ("ar-EG-ShakirNeural", "-12%", "-6Hz"))        # prosody reached the engine

    @patch.dict(os.environ, ENV, clear=False)
    def test_english_uses_the_english_profile_of_the_same_character(self):
        fake, reg = make(); c = client(reg)
        r = post_utf8(c, {"text": "Welcome, let me show you how it is made.", "language": "en", "character": "egyptian_craftsman"})
        self.assertEqual(r.headers["x-tts-voice"], "edge:en-US-GuyNeural")

    @patch.dict(os.environ, {}, clear=True)
    def test_unconfigured_character_falls_back_to_language_and_gender_not_to_a_wrong_language(self):
        fake, reg = make(); c = client(reg)
        r = post_utf8(c, {"text": "أهلاً", "language": "ar", "character": "egyptian_craftswoman"})
        self.assertEqual(r.headers["x-tts-voice"], "edge:ar-EG-SalmaNeural")
        self.assertEqual(c.get("/characters").json()[1]["ar"]["configured"], False)

    @patch.dict(os.environ, ENV, clear=False)
    def test_explicit_voice_id_wins_and_unknown_character_is_rejected(self):
        fake, reg = make(); c = client(reg)
        r = post_utf8(c, {"text": "أهلاً", "language": "ar", "character": "egyptian_craftsman", "voice_id": "edge:ar-SA-ZariyahNeural"})
        self.assertEqual(r.headers["x-tts-voice"], "edge:ar-SA-ZariyahNeural")
        self.assertEqual(post_utf8(c, {"text": "x", "character": "nobody"}).status_code, 422)

    @patch.dict(os.environ, {**ENV, "ELEVENLABS_API_KEY": "sk-secret"}, clear=False)
    def test_characters_endpoint_exposes_config_flags_and_no_secrets(self):
        fake, reg = make(); c = client(reg); body = c.get("/characters").text
        self.assertNotIn("sk-secret", body); self.assertIn('"configured":true', body.replace(" ", ""))


if __name__ == "__main__":
    unittest.main()
