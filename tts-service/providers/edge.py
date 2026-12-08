"""Server-side neural TTS through the `edge-tts` package (Microsoft Edge online voices). Output: MP3.

Nothing here assumes a voice exists. voices() asks the live service which voices it really offers (cached briefly) and
only advertises those; if the service cannot be reached the provider reports itself unavailable with the reason.
Needs internet access from the SERVER (not from the user's device). The user's device needs no Arabic voice at all.
NOTE: edge-tts is an unofficial client of a Microsoft service; check its terms before commercial use, or add another
provider (Azure Speech has the same ar-EG voices under an official, paid API) by implementing providers/base.py."""
from __future__ import annotations

import asyncio
import logging
import os
import time

from .base import EmptyAudio, NetworkFailure, SynthTimeout, TTSError, TTSProvider, Voice, validate_audio

log = logging.getLogger("tts.edge")

PREFERRED_AR = ["ar-EG-SalmaNeural", "ar-EG-ShakirNeural"]      # Egyptian first
PREFERRED_EN = ["en-US-AriaNeural", "en-US-GuyNeural"]


class EdgeProvider(TTSProvider):
    id = "edge"
    content_type = "audio/mpeg"
    supports_prosody = True

    def __init__(self, list_voices=None, stream=None, ok_ttl: float = 600, fail_ttl: float = 20, timeout: float | None = None,
                 attempts: int | None = None, backoff: float = 0.4, sleep=time.sleep, extra_names=None):
        self._list = list_voices      # injectable for tests: async () -> [{"ShortName","Locale","Gender"}]
        self._stream = stream         # injectable for tests: async (text, short_name) -> bytes
        self.ok_ttl, self.fail_ttl = ok_ttl, fail_ttl
        self.timeout = timeout if timeout is not None else float(os.getenv("TTS_EDGE_TIMEOUT", "20"))   # seconds PER ATTEMPT
        self.attempts = max(1, min(3, attempts if attempts is not None else int(os.getenv("TTS_EDGE_ATTEMPTS", "3"))))  # hard cap: never retry forever
        self.backoff, self._sleep = backoff, sleep
        self._cache: tuple[float, list[dict], str] | None = None   # (time, rows, error)
        self._extra = extra_names     # callable -> set of voice names (character profiles) to list beyond PREFERRED_EN

    # ---- live voice list -------------------------------------------------------------------------------------------
    def _load(self) -> tuple[list[dict], str]:
        now = time.time()
        if self._cache:
            at, rows, err = self._cache
            if now - at < (self.ok_ttl if rows else self.fail_ttl):
                return rows, err
        try:
            lister = self._list
            if lister is None:
                import edge_tts  # noqa: PLC0415
                lister = edge_tts.list_voices
            rows = asyncio.run(asyncio.wait_for(lister(), 10))
            self._cache = (now, list(rows), "")
        except ImportError:
            self._cache = (now, [], "the 'edge-tts' package is not installed (pip install edge-tts)")
        except Exception as e:  # network down, DNS, timeout...
            self._cache = (now, [], f"cannot reach the voice service: {type(e).__name__}")
        return self._cache[1], self._cache[2]

    def available(self):
        rows, err = self._load()
        return (True, f"{len(self.voices())} live voices") if rows else (False, err or "no voices returned")

    def voices(self) -> list[Voice]:
        rows, _ = self._load()
        out: list[Voice] = []
        extra = set(self._extra()) if self._extra else set()
        for r in rows:
            name, loc = r.get("ShortName", ""), r.get("Locale", "")
            lang = loc.split("-")[0].lower()
            if lang == "ar" or name in PREFERRED_EN or name in extra:
                out.append(Voice(f"edge:{name}", name, lang, self.id, loc.replace("-", "_"), (r.get("Gender") or "").lower()))
        order = {n: i for i, n in enumerate(PREFERRED_AR + PREFERRED_EN)}
        out.sort(key=lambda v: (v.language != "ar", order.get(v.name, 99), v.name))   # ar-EG Salma/Shakir first
        return out

    # ---- synthesis -------------------------------------------------------------------------------------------------
    @staticmethod
    def classify(e: BaseException) -> TTSError:
        """Map whatever edge-tts / aiohttp / asyncio raised to one of our categories (no user text is ever put in the message)."""
        if isinstance(e, TTSError):
            return e
        name, mod = type(e).__name__, type(e).__module__
        if isinstance(e, (asyncio.TimeoutError, TimeoutError)):          # before OSError: TimeoutError is an OSError
            return SynthTimeout("timed out waiting for the voice service")
        if name == "NoAudioReceived":
            return EmptyAudio("the voice service returned no audio")
        if isinstance(e, OSError) or mod.startswith(("aiohttp", "websockets")) or name in {"WSServerHandshakeError", "UnexpectedResponse", "WebSocketError", "ClientConnectorError"}:
            return NetworkFailure(f"network error talking to the voice service ({name})")
        return TTSError(f"{name}")

    def synthesize(self, text: str, voice: Voice, rate: str | None = None, pitch: str | None = None) -> bytes:
        async def run() -> bytes:
            if self._stream:
                return await (self._stream(text, voice.name, rate=rate, pitch=pitch) if (rate or pitch) else self._stream(text, voice.name))
            import edge_tts  # noqa: PLC0415
            buf = bytearray()
            async for chunk in edge_tts.Communicate(text, voice.name, rate=rate or "+0%", pitch=pitch or "+0Hz").stream():
                if chunk["type"] == "audio":
                    buf += chunk["data"]
            return bytes(buf)

        err: TTSError | None = None
        for n in range(1, self.attempts + 1):
            try:
                data = asyncio.run(asyncio.wait_for(run(), self.timeout))
                validate_audio(data, self.content_type)
                if n > 1:
                    log.info("edge voice=%s succeeded on attempt %d/%d", voice.name, n, self.attempts)
                return data
            except Exception as e:  # noqa: BLE001 - classified below
                err = self.classify(e)
            log.warning("edge synthesis failed voice=%s category=%s attempt=%d/%d chars=%d", voice.name, err.category, n, self.attempts, len(text))
            if not err.transient or n == self.attempts:
                break
            self._sleep(self.backoff * (2 ** (n - 1)))                    # 0.4 s, 0.8 s
        assert err is not None
        raise err
