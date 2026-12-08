import io
import math
import struct
import wave


def wav_info(data: bytes) -> dict:
    """Validate a WAV and return its properties. Raises ValueError if it is not a readable PCM WAV."""
    try:
        with wave.open(io.BytesIO(data), "rb") as w:
            return {"channels": w.getnchannels(), "sample_rate": w.getframerate(),
                    "sample_width": w.getsampwidth(), "frames": w.getnframes(),
                    "duration_s": round(w.getnframes() / w.getframerate(), 3) if w.getframerate() else 0}
    except (wave.Error, EOFError) as e:
        raise ValueError(f"not a valid WAV: {e}") from e


def sine_wav(seconds: float = 1.0, freq: float = 220.0, rate: int = 16000) -> bytes:
    n = int(seconds * rate)
    frames = b"".join(struct.pack("<h", int(9000 * math.sin(2 * math.pi * freq * i / rate))) for i in range(n))
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate); w.writeframes(frames)
    return buf.getvalue()
