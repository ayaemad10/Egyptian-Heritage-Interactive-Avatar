"""Provider interface. Add a new engine by subclassing TTSProvider and registering it in registry.py."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, asdict


class TTSError(Exception):
    """Synthesis failed (engine crashed, bad output...). `category` is safe to log and to show; `transient` = worth a retry."""
    category = "error"
    transient = False


class EmptyAudio(TTSError):
    """The service answered but produced no audio (e.g. edge-tts NoAudioReceived). Often transient, also caused by corrupted text."""
    category, transient = "empty_audio", True


class SynthTimeout(TTSError):
    category, transient = "timeout", True


class NetworkFailure(TTSError):
    category, transient = "network", True


class InvalidAudio(TTSError):
    """Bytes came back but they are not a playable WAV/MP3 file."""
    category, transient = "invalid_audio", True


def validate_audio(data: bytes, content_type: str, min_bytes: int = 256) -> None:
    """Raise EmptyAudio / InvalidAudio unless `data` really looks like the file type the provider promised."""
    if not data:
        raise EmptyAudio("no audio bytes")
    if len(data) < min_bytes:
        raise InvalidAudio(f"audio too small ({len(data)} bytes)")
    if content_type == "audio/mpeg":
        if not (data[:3] == b"ID3" or (data[0] == 0xFF and (data[1] & 0xE0) == 0xE0)):
            raise InvalidAudio("not an MP3 stream (no ID3 tag / MPEG frame sync)")
    elif content_type == "audio/wav":
        if data[:4] != b"RIFF" or data[8:12] != b"WAVE":
            raise InvalidAudio("not a RIFF/WAVE file")


@dataclass(frozen=True)
class Voice:
    id: str          # globally unique, "<provider>:<name>"
    name: str
    language: str    # "ar" | "en" (2-letter, lower case)
    provider: str
    locale: str = ""  # e.g. "ar_JO", "en_US" when known
    gender: str = ""  # "female" | "male" | "" when unknown

    def to_dict(self) -> dict:
        return asdict(self)


class TTSProvider(ABC):
    id: str = "base"
    content_type: str = "audio/wav"   # what synthesize() returns
    supports_prosody: bool = False    # True if synthesize() accepts rate= / pitch= keyword arguments

    @abstractmethod
    def available(self) -> tuple[bool, str]:
        """(is_usable, human readable detail). Must be cheap and never raise."""

    @abstractmethod
    def voices(self) -> list[Voice]:
        """Voices that can really be used right now. Empty if the engine is not usable."""

    @abstractmethod
    def synthesize(self, text: str, voice: Voice) -> bytes:
        """Return a complete audio file in `content_type` (WAV PCM16 mono preferred; the edge provider returns MP3)."""
