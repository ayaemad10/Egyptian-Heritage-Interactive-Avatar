"""TEST ONLY. Returns a sine tone so the HTTP/WAV/playback pipeline can be checked without any speech engine.
It is NOT a voice and never appears unless TTS_ENABLE_TEST_PROVIDER=1."""
from .base import TTSProvider, Voice
from .wav import sine_wav


class TestToneProvider(TTSProvider):
    id = "testtone"
    __test__ = False  # not a unittest class

    def available(self):
        return True, "test-only sine tone, not speech"

    def voices(self):
        return [Voice("testtone:ar", "TEST TONE (not speech)", "ar", self.id), Voice("testtone:en", "TEST TONE (not speech)", "en", self.id)]

    def synthesize(self, text, voice):
        return sine_wav(seconds=min(6.0, max(0.5, len(text) * 0.06)))
