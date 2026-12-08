import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from providers.edge import EdgeProvider
from providers.base import TTSError
from registry import Registry, NoVoice

ROWS = [{"ShortName": "ar-EG-ShakirNeural", "Locale": "ar-EG", "Gender": "Male"},
        {"ShortName": "ar-SA-HamedNeural", "Locale": "ar-SA", "Gender": "Male"},
        {"ShortName": "ar-EG-SalmaNeural", "Locale": "ar-EG", "Gender": "Female"},
        {"ShortName": "fr-FR-DeniseNeural", "Locale": "fr-FR", "Gender": "Female"}]
MP3 = b"ID3" + bytes(400)


async def fake_list(): return ROWS
async def dead_list(): raise OSError("dns")
async def fake_stream(text, name): return MP3 + name.encode()
async def empty_stream(text, name): return b""


class Edge(unittest.TestCase):
    def test_only_live_voices_advertised_egyptian_first(self):
        v = EdgeProvider(list_voices=fake_list).voices()
        self.assertEqual([x.name for x in v][:2], ["ar-EG-SalmaNeural", "ar-EG-ShakirNeural"])
        self.assertTrue(all(x.language == "ar" for x in v))           # French row ignored
        self.assertEqual({x.name: x.gender for x in v}["ar-EG-SalmaNeural"], "female")

    def test_unreachable_service_is_unavailable_not_faked(self):
        p = EdgeProvider(list_voices=dead_list)
        self.assertEqual(p.voices(), [])
        ok, detail = p.available()
        self.assertFalse(ok); self.assertIn("cannot reach", detail)

    def test_pick_by_gender_and_fallback_when_id_missing(self):
        r = Registry([EdgeProvider(list_voices=fake_list)])
        self.assertEqual(r.pick("ar", "edge:ar-EG-ShakirNeural").name, "ar-EG-ShakirNeural")
        self.assertEqual(r.pick("ar", "edge:does-not-exist", "male").name, "ar-EG-ShakirNeural")
        self.assertEqual(r.pick("ar", None, "female").name, "ar-EG-SalmaNeural")
        with self.assertRaises(NoVoice): r.pick("en")

    def test_synthesize_returns_mp3_and_content_type(self):
        r = Registry([EdgeProvider(list_voices=fake_list, stream=fake_stream)])
        data, voice = r.synthesize("أهلا", "ar", None, "female")
        self.assertTrue(data.startswith(b"ID3")); self.assertEqual(r.content_type(voice), "audio/mpeg")

    def test_empty_audio_is_an_error(self):
        r = Registry([EdgeProvider(list_voices=fake_list, stream=empty_stream)])
        with self.assertRaises(TTSError): r.synthesize("أهلا", "ar")


if __name__ == "__main__":
    unittest.main()
