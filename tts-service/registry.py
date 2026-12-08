"""Provider selection and voice fallback. Framework-free so it can be unit-tested without FastAPI."""
from __future__ import annotations

import logging
import os
import time
from dataclasses import dataclass, field

from providers import TTSError, Voice, validate_audio
from providers.edge import EdgeProvider
from providers.espeak import EspeakProvider
from providers.piper import PiperProvider
from providers.testtone import TestToneProvider

log = logging.getLogger("tts.registry")

KNOWN = {"edge": EdgeProvider, "piper": PiperProvider, "espeak": EspeakProvider, "testtone": TestToneProvider}

# Deterministic preference inside one language: Egyptian first, then the rest of the Arabic world, then by name.
LOCALE_ORDER = ["ar_EG", "ar_SA", "ar_AE", "ar_JO", "ar_KW", "ar_QA", "ar_LB"]
PREFERRED = {"female": "edge:ar-EG-SalmaNeural", "male": "edge:ar-EG-ShakirNeural"}
FAIL_COOLDOWN = float(os.getenv("TTS_FAIL_COOLDOWN", "120"))      # a voice that just failed is tried later than healthy ones
MAX_VOICES = int(os.getenv("TTS_MAX_VOICES", "3"))                # how many different voices one request may try
DEADLINE = float(os.getenv("TTS_DEADLINE", "50"))                 # seconds for the whole request across voices


class NoVoice(Exception):
    pass


class AllVoicesFailed(TTSError):
    """Every candidate voice failed. `attempts` lists what happened (voice, category, message), never the user's text."""

    def __init__(self, attempts: list[dict]):
        self.attempts = attempts
        last = attempts[-1] if attempts else {"category": "error", "message": "no attempt was made"}
        self.category = last["category"]
        super().__init__(f"all {len(attempts)} candidate voice(s) failed; last: {last['category']}")


@dataclass
class SynthResult:
    audio: bytes
    voice: Voice                 # the voice that REALLY produced the audio
    content_type: str
    requested_voice_id: str | None
    fallback: bool               # True when `voice` is not the voice that was asked for
    attempts: list[dict] = field(default_factory=list)   # failures before the success


def build_providers(names: str | None = None):
    names = names if names is not None else os.getenv("TTS_PROVIDERS", "edge,piper,espeak")
    order = [n.strip() for n in names.split(",") if n.strip() in KNOWN]
    if os.getenv("TTS_ENABLE_TEST_PROVIDER", "0") == "1" and "testtone" not in order:
        order.append("testtone")
    import voice_profiles  # noqa: PLC0415 - local import: keeps registry importable without the profile module in unit tests
    return [EdgeProvider(extra_names=voice_profiles.all_voice_names) if n == "edge" else KNOWN[n]() for n in order]


class Registry:
    def __init__(self, providers=None, clock=time.time):
        self.providers = providers if providers is not None else build_providers()
        self._clock = clock
        self._status: dict[str, dict] = {}     # voice id -> {"ok", "at", "error"}: ONLY filled by real synthesis attempts
        self.last: dict | None = None          # last synthesis outcome, for diagnostics

    # ---- discovery -------------------------------------------------------------------------------------------------
    def health(self):
        rows = []
        for p in self.providers:
            ok, detail = p.available()
            rows.append({"id": p.id, "available": ok, "detail": detail,
                         "languages": sorted({v.language for v in p.voices()}) if ok else []})
        langs = sorted({l for r in rows for l in r["languages"]})
        return {"status": "ok" if langs else "no_voices", "languages": langs, "providers": rows, "last_synthesis": self.last}

    def voices(self):
        return [v for p in self.providers for v in p.voices()]

    def voice_info(self, v: Voice) -> dict:
        """Voice as listed by /voices. Listed != working: `synthesis` is 'untested' until a real synthesis ran."""
        st = self._status.get(v.id)
        d = v.to_dict()
        d["synthesis"] = "untested" if st is None else ("ok" if st["ok"] else "failed")
        d["last_error"] = None if st is None or st["ok"] else st["error"]
        d["tested_at"] = None if st is None else st["at"]
        return d

    def _record(self, v: Voice, ok: bool, error: str | None = None):
        self._status[v.id] = {"ok": ok, "at": self._clock(), "error": error}

    def _recently_failed(self, v: Voice) -> bool:
        st = self._status.get(v.id)
        return bool(st and not st["ok"] and self._clock() - st["at"] < FAIL_COOLDOWN)

    # ---- selection -------------------------------------------------------------------------------------------------
    def candidates(self, language: str, voice_id: str | None = None, gender: str | None = None) -> list[Voice]:
        """Ordered list of voices to try. Deterministic. Same language only: Arabic text is NEVER sent to an English voice.
        1. the exact requested voice (if it is listed)  2. same gender  3. the other gender (still the right language)
        Inside a tier: provider order, Egyptian locale first, the preferred Egyptian voice, healthy before recently failed, name."""
        pool = [v for v in self.voices() if v.language == language]
        if not pool:
            return []
        g = (gender or "").lower()
        order = {p.id: i for i, p in enumerate(self.providers)}

        def key(v: Voice):
            tier = 0 if voice_id and v.id == voice_id else (1 if (not g or v.gender == g) else 2)
            loc = LOCALE_ORDER.index(v.locale) if v.locale in LOCALE_ORDER else len(LOCALE_ORDER)
            pref = 0 if PREFERRED.get(v.gender) == v.id else 1
            return (tier, order.get(v.provider, 99), self._recently_failed(v), loc, pref, v.name)

        return sorted(pool, key=key)

    def pick(self, language: str, voice_id: str | None = None, gender: str | None = None) -> Voice:
        c = self.candidates(language, voice_id, gender)
        if not c:
            raise NoVoice(f"no usable voice for language '{language}'")
        return c[0]

    def content_type(self, voice: Voice) -> str:
        return self._provider(voice).content_type

    def _provider(self, voice: Voice):
        return next(p for p in self.providers if p.id == voice.provider)

    # ---- synthesis -------------------------------------------------------------------------------------------------
    def synthesize_ex(self, text: str, language: str, voice_id: str | None = None, gender: str | None = None,
                      rate: str | None = None, pitch: str | None = None) -> SynthResult:
        cands = self.candidates(language, voice_id, gender)
        if not cands:
            raise NoVoice(f"no usable voice for language '{language}'")
        started, attempts = self._clock(), []
        for voice in cands[:MAX_VOICES]:
            if attempts and self._clock() - started > DEADLINE:
                log.warning("tts deadline reached after %d voice(s)", len(attempts))
                break
            provider = self._provider(voice)
            try:
                audio = provider.synthesize(text, voice, rate=rate, pitch=pitch) if (provider.supports_prosody and (rate or pitch)) else provider.synthesize(text, voice)
                validate_audio(audio, provider.content_type)         # never hand out empty / garbage audio
            except TTSError as e:
                self._record(voice, False, e.category)
                attempts.append({"voice": voice.id, "provider": voice.provider, "category": e.category, "message": str(e)[:160]})
                log.warning("voice %s failed (%s); trying next candidate", voice.id, e.category)
                continue
            except Exception as e:  # a provider bug must not kill the fallback chain
                self._record(voice, False, "error")
                attempts.append({"voice": voice.id, "provider": voice.provider, "category": "error", "message": type(e).__name__})
                log.exception("voice %s crashed", voice.id)
                continue
            self._record(voice, True)
            res = SynthResult(audio, voice, provider.content_type, voice_id, bool(voice_id) and voice.id != voice_id, attempts)
            self.last = {"ok": True, "voice": voice.id, "provider": voice.provider, "requested": voice_id, "fallback": res.fallback,
                         "bytes": len(audio), "at": self._clock(), "error": None}
            return res
        self.last = {"ok": False, "voice": None, "requested": voice_id, "at": self._clock(),
                     "error": attempts[-1]["category"] if attempts else "error", "attempts": attempts}
        raise AllVoicesFailed(attempts)

    def synthesize(self, text: str, language: str, voice_id: str | None = None, gender: str | None = None):
        """Backward-compatible: (audio, voice_that_produced_it)."""
        r = self.synthesize_ex(text, language, voice_id, gender)
        return r.audio, r.voice


__all__ = ["Registry", "NoVoice", "TTSError", "AllVoicesFailed", "SynthResult", "build_providers"]
