"""TEST ONLY. Serves a real 3-second speech recording (the 'parity' fixture shipped with talking-avatar, 16 kHz) as the
output of /tts, so the lip-sync pipeline sees genuine speech. It is English-model test material, NOT Arabic speech, and
it ignores the requested text. It must never be registered in production."""
import io
import wave
from pathlib import Path

import numpy as np

from providers.base import TTSProvider, Voice

SRC = Path("/home/claude/orig/talking-avatar-master/test/fixtures/parity-audio.f32")


def fixture_wav() -> bytes:
    import os
    if os.getenv("PROBE_WAV"):  # lip-sync probe: serve any WAV you supply (e.g. Arabic TTS output)
        return Path(os.environ["PROBE_WAV"]).read_bytes()
    a = np.frombuffer(SRC.read_bytes(), dtype="<f4")
    pcm = (np.clip(a, -1, 1) * 32767).astype("<i2").tobytes()
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000); w.writeframes(pcm)
    return buf.getvalue()


class FixtureProvider(TTSProvider):
    id = "fixture"

    def available(self): return True, "test fixture"
    def voices(self): return [Voice("fixture:ar", "FIXTURE (English speech, test only)", "ar", self.id), Voice("fixture:en", "FIXTURE (English speech, test only)", "en", self.id)]
    def synthesize(self, text, voice): return fixture_wav()
