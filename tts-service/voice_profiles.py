"""Character -> voice matrix, configured on the SERVER only (environment variables + the defaults below).
No API keys or provider voice ids are shipped to the browser: the page sends only `character` + `language` to POST /tts.

  CRAFTSMAN_AR_VOICE=edge:ar-EG-ShakirNeural   CRAFTSMAN_AR_RATE=-12%   CRAFTSMAN_AR_PITCH=-6Hz
  CRAFTSMAN_EN_VOICE=...                        (same for CRAFTSWOMAN_* and HISTORIAN_*; languages AR / EN)

Resolution order per (character, language): environment variable -> DEFAULTS below -> (registry) language/gender fallback.
DEFAULTS give every one of the six profiles its OWN provider voice id, but they are only DEFAULTS: nobody has listened to them
in this repository (no network when this was written). In particular Edge offers just two Egyptian Arabic voices
(ar-EG-ShakirNeural, ar-EG-SalmaNeural), so the young researcher's (id egyptian_historian) Arabic default is a Saudi voice (ar-SA-HamedNeural): a DIFFERENT voice,
but NOT an Egyptian accent. Set HISTORIAN_AR_VOICE to a provider voice with a genuine second Egyptian male voice when you have one.
Rate/pitch are optional prosody settings (edge only); invalid strings are ignored, never forwarded."""
from __future__ import annotations

import os
import re

CHARACTERS = {
    "egyptian_craftsman":   {"env": "CRAFTSMAN",   "gender": "male"},
    "egyptian_craftswoman": {"env": "CRAFTSWOMAN", "gender": "female"},
    "egyptian_historian":   {"env": "HISTORIAN",   "gender": "male"},      # id kept for compatibility; this is now the young (23-30) university researcher, MALE
}

# (voice id, rate, pitch, accent note)  -- all unverified by ear, see the module docstring
DEFAULTS: dict[tuple[str, str], dict] = {
    ("egyptian_craftsman", "ar"):   {"voice": "edge:ar-EG-ShakirNeural", "rate": "-12%", "pitch": "-6Hz", "accent": "ar-EG"},
    ("egyptian_craftsman", "en"):   {"voice": "edge:en-US-GuyNeural", "rate": "-8%", "pitch": "-4Hz", "accent": "en-US"},
    ("egyptian_craftswoman", "ar"): {"voice": "edge:ar-EG-SalmaNeural", "rate": "-6%", "pitch": None, "accent": "ar-EG"},
    ("egyptian_craftswoman", "en"): {"voice": "edge:en-US-AriaNeural", "rate": "-6%", "pitch": None, "accent": "en-US"},
    ("egyptian_historian", "ar"):   {"voice": "edge:ar-SA-HamedNeural", "rate": "+4%", "pitch": None, "accent": "ar-SA (not Egyptian)"},
    ("egyptian_historian", "en"):   {"voice": "edge:en-GB-RyanNeural", "rate": "+4%", "pitch": None, "accent": "en-GB"},
}
_RATE = re.compile(r"^[+-]\d{1,3}%$")
_PITCH = re.compile(r"^[+-]\d{1,3}Hz$")
LANGS = ("ar", "en")


def _norm(voice: str | None) -> str | None:
    voice = (voice or "").strip() or None
    if voice and ":" not in voice:                                  # allow the bare provider name, e.g. ar-EG-ShakirNeural
        voice = f"edge:{voice}"
    return voice


def resolve(character: str, language: str) -> dict:
    """{'voice_id', 'gender', 'rate', 'pitch', 'source'} for a character and language. source = 'env' | 'default' | 'none'."""
    meta = CHARACTERS[character]
    pre = f"{meta['env']}_{language.upper()}"
    default = DEFAULTS.get((character, language), {})
    env_voice = _norm(os.getenv(f"{pre}_VOICE"))
    voice = env_voice or _norm(default.get("voice"))
    rate_env, pitch_env = (os.getenv(f"{pre}_RATE") or "").strip(), (os.getenv(f"{pre}_PITCH") or "").strip()
    rate = rate_env if _RATE.match(rate_env) else (default.get("rate") if not env_voice or not rate_env else None)
    pitch = pitch_env if _PITCH.match(pitch_env) else (default.get("pitch") if not env_voice or not pitch_env else None)
    if env_voice and env_voice != _norm(default.get("voice")) and not _RATE.match(rate_env):
        rate = None                                                  # a different voice must not inherit the default voice's prosody
    if env_voice and env_voice != _norm(default.get("voice")) and not _PITCH.match(pitch_env):
        pitch = None
    return {"voice_id": voice, "gender": meta["gender"], "rate": rate, "pitch": pitch,
            "source": "env" if env_voice else ("default" if voice else "none")}


def all_voice_names() -> set[str]:
    """Provider voice names (without the 'edge:' prefix) the profiles may ask for, so the Edge provider lists them even when
    they are not in its built-in short list."""
    out = set()
    for cid in CHARACTERS:
        for lang in LANGS:
            v = resolve(cid, lang)["voice_id"]
            if v and v.startswith("edge:"):
                out.add(v.split(":", 1)[1])
    return out


def describe() -> list[dict]:
    """For GET /characters: what is CONFIGURED. `configured` = set by an environment variable; `source` says where the voice
    came from. Says nothing about whether the voice works or sounds right (see /voices 'synthesis')."""
    out = []
    for cid, meta in CHARACTERS.items():
        row = {"id": cid, "gender": meta["gender"]}
        for lang in LANGS:
            r = resolve(cid, lang)
            row[lang] = {"voice_id": r["voice_id"], "configured": r["source"] == "env", "source": r["source"],
                         "rate": r["rate"], "pitch": r["pitch"], "accent": DEFAULTS.get((cid, lang), {}).get("accent")}
        out.append(row)
    return out
