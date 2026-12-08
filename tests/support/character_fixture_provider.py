"""TEST ONLY. Registers as provider id "edge" and offers exactly the voice ids that tts-service/voice_profiles.py asks for, so the REAL
/tts handler + voice_profiles resolution run unchanged. The audio is SYNTHETIC speech-like sound (harmonics shaped by moving formants,
syllable-rate envelope) whose pitch depends on the voice id, and whose length grows with the text. It is NOT speech and says nothing about
how the real Edge voices sound; it exists to test routing (which voice was requested), queueing, gapless scheduling and cancellation."""
import io, wave
import numpy as np
from providers.base import TTSProvider, Voice

F0 = {"ar-EG-ShakirNeural": 105, "ar-EG-SalmaNeural": 205, "ar-SA-HamedNeural": 135,
      "en-US-GuyNeural": 100, "en-US-AriaNeural": 200, "en-GB-RyanNeural": 130}
VOICES = [Voice("edge:ar-EG-ShakirNeural", "Shakir", "ar", "edge", "ar_EG", "male"), Voice("edge:ar-EG-SalmaNeural", "Salma", "ar", "edge", "ar_EG", "female"),
          Voice("edge:ar-SA-HamedNeural", "Hamed", "ar", "edge", "ar_SA", "male"), Voice("edge:en-US-GuyNeural", "Guy", "en", "edge", "en_US", "male"),
          Voice("edge:en-US-AriaNeural", "Aria", "en", "edge", "en_US", "female"), Voice("edge:en-GB-RyanNeural", "Ryan", "en", "edge", "en_GB", "male")]
SR = 16000

def speechlike(f0: float, seconds: float) -> bytes:
    t = np.arange(int(SR * seconds)) / SR
    syl = 0.5 + 0.5 * np.sin(2 * np.pi * 4.2 * t - 1.2)                           # syllable envelope
    vow = 0.5 + 0.5 * np.sin(2 * np.pi * 1.7 * t)                                  # vowel colour a <-> i
    f1, f2 = 300 + 500 * (1 - vow), 2200 - 1200 * (1 - vow)
    ph = 2 * np.pi * np.cumsum(f0 * (1 + 0.03 * np.sin(2 * np.pi * 0.8 * t))) / SR
    y = np.zeros_like(t)
    for k in range(1, 30):
        f = k * f0
        if f > 4500: break
        amp = np.exp(-0.5 * ((f - f1) / 140) ** 2) + 0.6 * np.exp(-0.5 * ((f - f2) / 260) ** 2) + 0.05 / k
        y += amp * np.sin(k * ph)
    y *= syl ** 1.5 * 0.5 / max(1e-6, np.abs(y).max())
    y[: int(0.05 * SR)] *= np.linspace(0, 1, int(0.05 * SR)); y[-int(0.08 * SR):] *= np.linspace(1, 0, int(0.08 * SR))
    pcm = (np.clip(y, -1, 1) * 32767).astype("<i2").tobytes()
    b = io.BytesIO()
    with wave.open(b, "wb") as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm)
    return b.getvalue()

class CharacterFixtureProvider(TTSProvider):
    id = "edge"; supports_prosody = True
    def available(self): return True, "test fixture (synthetic, not speech)"
    def voices(self): return list(VOICES)
    def synthesize(self, text, voice, rate=None, pitch=None):
        return speechlike(F0[voice.id.split(":", 1)[1]], max(0.6, min(2.0, 0.012 * len(text))))
