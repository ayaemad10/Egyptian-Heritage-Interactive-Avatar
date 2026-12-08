"""TTS service.  POST /tts  GET /voices  GET /health      Run: uvicorn app:app --port 8001"""
import logging
import os
import re
import unicodedata
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.exception_handlers import http_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, Field
from starlette.exceptions import HTTPException as StarletteHTTPException

import voice_profiles
from registry import AllVoicesFailed, NoVoice, Registry, TTSError

log = logging.getLogger("tts")
logging.basicConfig(level=logging.INFO)

MAX_CHARS = int(os.getenv("TTS_MAX_CHARS", "2000"))


def parse_origins(raw: str) -> list[str]:
    """Explicit origins only; a wildcard is ignored (restrict CORS before any public deployment)."""
    out = [o.strip().rstrip("/") for o in raw.split(",") if o.strip() and "*" not in o]
    return out or ["http://localhost:5173", "http://127.0.0.1:5173"]


ALLOWED_ORIGINS = parse_origins(os.getenv("TTS_ALLOWED_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"))
EXPOSED = ["X-TTS-Voice", "X-TTS-Provider", "X-TTS-Locale", "X-TTS-Requested-Voice", "X-TTS-Fallback", "X-TTS-Failed-Attempts"]
app = FastAPI(title="Zakera TTS service", version="0.2")
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_origin_regex=r'^https?://(localhost|127\.0\.0\.1|\[::1\])(:\d+)?$',
    allow_methods=["GET", "POST"], allow_headers=["Content-Type"], expose_headers=EXPOSED,
)
registry = Registry()


class TTSRequest(BaseModel):
    text: str = Field(..., min_length=1)
    language: Literal["ar", "en", "auto"] = "auto"      # "auto": guessed from the script
    voice_id: str | None = None
    gender: Literal["female", "male"] | None = None     # used to pick the closest live voice if voice_id is unavailable
    character: Literal["egyptian_craftsman", "egyptian_craftswoman", "egyptian_historian"] | None = None   # server-side voice profile (voice_profiles.py); an explicit voice_id still wins


# ---- text handling ----------------------------------------------------------------------------------------------------
# Characters that are illegal in the XML/SSML the voice service builds, plus invisible bidi controls. Arabic letters,
# diacritics (harakat), tatweel, punctuation and ZWNJ/ZWJ are KEPT.
_DROP = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\ufeff\u200e\u200f\u202a-\u202e\u2066-\u2069\ufffe\uffff]")


def normalize_text(text: str) -> str:
    t = unicodedata.normalize("NFC", text)
    t = _DROP.sub("", t)
    return re.sub(r"\s+", " ", t).strip()


def speakable(text: str) -> bool:
    return any(ch.isalnum() for ch in text)


def looks_corrupted(text: str) -> bool:
    """Arabic that went through a non-UTF-8 console (e.g. Windows PowerShell) arrives as '????'. Such text makes the voice
    service fail with 'No audio was received', so reject it with a clear message instead."""
    if "\ufffd" in text:
        return True
    q = text.count("?")
    return q >= 3 and q >= 0.5 * len(re.sub(r"\s", "", text))


def guess_language(text: str) -> str:
    arabic = len(re.findall(r"[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF]", text))
    latin = len(re.findall(r"[A-Za-z]", text))
    return "ar" if arabic >= latin else "en"           # mixed text follows the dominant script (Zakera is Arabic first)


def _err(status: int, code: str, message: str, **extra) -> HTTPException:
    return HTTPException(status, {"code": code, "message": message, **extra})


@app.exception_handler(RequestValidationError)
async def validation_handler(request: Request, exc: RequestValidationError):
    errors = exc.errors()
    if any(str(e.get("type", "")).startswith("json_") for e in errors):
        return JSONResponse(status_code=400, content={"detail": {"code": "invalid_json_or_encoding",
                            "message": "the request body must be valid JSON encoded as UTF-8 (Content-Type: application/json; charset=utf-8)"}})
    return JSONResponse(status_code=422, content={"detail": {"code": "invalid_request", "message": "invalid request fields",
                        "fields": [".".join(str(x) for x in e.get("loc", [])[1:]) for e in errors]}})


@app.exception_handler(StarletteHTTPException)
async def http_handler(request: Request, exc: StarletteHTTPException):
    if exc.status_code == 400 and isinstance(exc.detail, str):          # body bytes that are not decodable JSON/UTF-8
        return JSONResponse(status_code=400, content={"detail": {"code": "invalid_json_or_encoding",
                            "message": "the request body must be valid JSON encoded as UTF-8 (Content-Type: application/json; charset=utf-8)"}})
    return await http_exception_handler(request, exc)


@app.get("/health")
def health():
    return registry.health()


@app.get("/characters")
def characters():
    """Configured character voices. `configured` means an env variable is set: NOT that the voice was tested or sounds right."""
    return voice_profiles.describe()


@app.get("/voices")
def voices():
    return [registry.voice_info(v) for v in registry.voices()]


@app.post("/tts")
def tts(req: TTSRequest):
    text = normalize_text(req.text)
    if not text:
        raise _err(400, "empty_text", "text is empty")
    if looks_corrupted(text):
        raise _err(400, "encoding_error", "the text looks corrupted ('?' characters): it was probably not sent as UTF-8. "
                   "Send JSON with Content-Type: application/json; charset=utf-8 (on Windows PowerShell build Arabic strings from Unicode escapes).")
    if not speakable(text):
        raise _err(422, "no_speakable_text", "the text contains no letters or digits to speak")
    if len(text) > MAX_CHARS:
        raise _err(413, "text_too_long", f"max {MAX_CHARS} characters")
    lang = req.language if req.language in ("ar", "en") else guess_language(text)
    voice_id, gender, rate, pitch = req.voice_id, req.gender, None, None
    if req.character:
        prof = voice_profiles.resolve(req.character, lang)
        voice_id, gender = voice_id or prof["voice_id"], gender or prof["gender"]
        rate, pitch = prof["rate"], prof["pitch"]
    try:
        r = registry.synthesize_ex(text, lang, voice_id, gender, rate, pitch)
    except NoVoice as e:
        raise _err(503, "no_voice", str(e))
    except AllVoicesFailed as e:
        log.error("synthesis failed lang=%s chars=%d attempts=%s", lang, len(text), [(a["voice"], a["category"]) for a in e.attempts])
        raise _err(504 if e.category == "timeout" else 502, "synthesis_failed", str(e), category=e.category, attempts=e.attempts)
    except TTSError as e:
        raise _err(502, "synthesis_failed", str(e), category=e.category)
    if not r.audio:                                      # defensive: registry already validates
        raise _err(502, "empty_audio", "the engine returned no audio", category="empty_audio")
    headers = {"X-TTS-Voice": r.voice.id, "X-TTS-Provider": r.voice.provider, "X-TTS-Locale": r.voice.locale,
               "X-TTS-Fallback": "1" if r.fallback else "0", "X-TTS-Failed-Attempts": str(len(r.attempts))}
    if r.requested_voice_id:
        headers["X-TTS-Requested-Voice"] = r.requested_voice_id
    return Response(r.audio, media_type=r.content_type, headers=headers)
