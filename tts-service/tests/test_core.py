import json, os, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from providers.wav import wav_info, sine_wav
from providers.testtone import TestToneProvider
from providers.espeak import EspeakProvider
from providers.piper import PiperProvider
from registry import Registry, NoVoice


class Core(unittest.TestCase):
    def test_sine_wav_is_valid(self):
        info = wav_info(sine_wav(1.0))
        self.assertEqual((info["channels"], info["sample_rate"], info["sample_width"]), (1, 16000, 2))
        self.assertAlmostEqual(info["duration_s"], 1.0, places=2)

    def test_invalid_wav_rejected(self):
        with self.assertRaises(ValueError):
            wav_info(b"not a wav")

    def test_registry_with_testtone_both_languages(self):
        r = Registry([TestToneProvider()])
        for lang in ("ar", "en"):
            wav, voice = r.synthesize("مرحبا" if lang == "ar" else "hello", lang)
            self.assertEqual(voice.language, lang)
            wav_info(wav)

    def test_registry_no_voice_is_explicit_error(self):
        r = Registry([])
        with self.assertRaises(NoVoice):
            r.pick("ar")
        self.assertEqual(r.health()["status"], "no_voices")

    def test_missing_binaries_reported_unavailable(self):
        os.environ["ESPEAK_BIN"] = "definitely-not-installed-espeak"
        os.environ["PIPER_BIN"] = "definitely-not-installed-piper"
        self.assertFalse(EspeakProvider().available()[0])
        self.assertFalse(PiperProvider().available()[0])
        self.assertEqual(EspeakProvider().voices(), [])

    def test_piper_scans_voice_files(self):
        with tempfile.TemporaryDirectory() as d:
            for name, code in (("ar_JO-test", "ar_JO"), ("en_US-test", "en_US"), ("fr_FR-test", "fr_FR")):
                Path(d, name + ".onnx").write_bytes(b"x")
                Path(d, name + ".onnx.json").write_text(json.dumps({"language": {"code": code}}))
            Path(d, "orphan.onnx").write_bytes(b"x")  # no json -> ignored
            p = PiperProvider(); p.models_dir = Path(d)
            found = {(v.name, v.language) for v in p._scan()}
            self.assertEqual(found, {("ar_JO-test", "ar"), ("en_US-test", "en")})


if __name__ == "__main__":
    unittest.main()
