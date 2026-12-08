# Arabic TTS Repair Report

**Project:** Egyptian Avatar Assistant V4  
**Date:** 2026-11-27  
**Scope:** Surgical audit and repair of the existing Arabic TTS, audio playback, and avatar speech pipeline. No rebuild or UI redesign was performed.

## Executive summary

The text-response pipeline was working. The reported “No Arabic voice is available on this device” message was caused by the runtime environment, not by the RAG response path or the avatar integration:

1. `edge-tts` was declared in `tts-service/requirements.txt` but was not installed in the active TTS environment.
2. Piper was not installed and no Piper Arabic model files were present.
3. eSpeak NG was not installed.
4. The browser environment had no Arabic `speechSynthesis` voice, so the last-resort browser path also reported no voice.

After installing the existing TTS service dependencies into `tts-service/.venv`, the live service exposed 34 voices, including the preferred Egyptian voices `ar-EG-SalmaNeural` and `ar-EG-ShakirNeural`, and generated real Arabic MP3 audio over HTTP. A small frontend repair was also applied so a TTS-service outage is no longer misreported as a missing browser Arabic voice.

No replacement frontend, backend, avatar, RAG index, or speech service was created.

## Root cause

The frontend’s `LocalTtsProvider` correctly calls `GET /voices` before attempting `POST /tts`. Before the repair, the service registry had no available Arabic provider because the default `edge` provider could not import `edge_tts`, and the optional local providers were also unavailable. Consequently, the frontend correctly skipped the dedicated audio path and attempted browser speech synthesis. The current browser had no Arabic system voice, resulting in the misleading-looking final notice.

The dedicated server-side TTS path was already implemented correctly and was selected once its dependency was installed. The frontend’s previous error handling hid one operational failure mode: a failed `/voices` request was converted to an empty list, which triggered browser SpeechSynthesis and ultimately the device-level “No Arabic voice” message. That behavior is now classified explicitly as `unavailable`.

## Repair performed

The repair was an environment/dependency repair using the existing architecture:

- Created `tts-service/.venv` and installed `tts-service/requirements.txt`.
- Created `backend-zakera/.venv` and installed `backend-zakera/requirements.txt` so the live RAG API and regression tests could run.
- Backed up the modified frontend files under `.repair-backup-20261127/` before editing.
- Updated `LocalTtsProvider` to distinguish `ready`, `unavailable`, and `no_voice` states.
- Updated the assistant flow and localized strings to report dedicated-service outages and missing server providers accurately, while retaining the existing browser fallback only as a fallback.
- Started the existing services on their documented ports:
  - Zakera RAG: `http://127.0.0.1:8000`
  - TTS: `http://127.0.0.1:8001`
- Confirmed that the existing `edge` provider selected Egyptian Arabic voices and returned actual MP3 bytes.

The project’s architecture, avatar, RAG implementation, APIs, and UI layout were preserved. Only targeted frontend error-classification changes were made; the existing server-audio, playback, cancellation, and lip-sync wiring was retained.

## Exact files modified

- `frontend/src/services/tts.ts` — tracks whether `/voices` is ready, unavailable, or has no Arabic voice; prevents service outages being collapsed into an empty voice list.
- `frontend/src/hooks/useAssistant.ts` — reports the dedicated service state accurately before considering browser fallback.
- `frontend/src/data/strings.ts` — adds localized messages for unavailable TTS service and no Arabic server provider.
- `docs/ARABIC_TTS_REPAIR_REPORT.md` — this report.

Runtime-only files created outside source control:

- `backend-zakera/.venv/`
- `tts-service/.venv/`
- Local verification audio files named `verify_ar_*.mp3` and `verify_out/*`.

The shipped RAG index and avatar/model assets were not modified.

## TTS engine, URL, and ports

- **Engine:** `edge-tts` 7.3.1, server-side Microsoft Edge neural voice client.
- **Preferred Egyptian female voice:** `edge:ar-EG-SalmaNeural`.
- **Preferred Egyptian male voice:** `edge:ar-EG-ShakirNeural`.
- **TTS URL:** `http://127.0.0.1:8001`.
- **Routes:** `GET /health`, `GET /voices`, `POST /tts`.
- **Returned media:** `audio/mpeg`.
- **Knowledge/RAG URL:** `http://127.0.0.1:8000`.
- **RAG route:** `POST /chat`.

The TTS server requires outbound internet access to the Edge voice service. The end user’s device does not need an installed Arabic browser voice when the TTS service is available.

## Required environment variables

Defaults work for local development:

```text
VITE_ZAKERA_URL=http://127.0.0.1:8000
VITE_TTS_URL=http://127.0.0.1:8001
TTS_PROVIDERS=edge,piper,espeak
TTS_ALLOWED_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
ZAKERA_ALLOWED_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
```

Optional variables are documented in the existing `.env.example` files. `ADMIN_TOKEN` is only required for the protected `/reindex` route. No API key is placed in frontend code.

## Windows PowerShell startup commands

From the project root:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\setup-windows.ps1
powershell -ExecutionPolicy Bypass -File .\scripts\start-dev.ps1
```

The setup script creates the two virtual environments and installs the existing requirements. The start script opens:

- Zakera on port 8000
- TTS on port 8001
- Vite frontend on port 5173

For manual startup:

```powershell
cd backend-zakera
.\.venv\Scripts\python.exe -m uvicorn app:app --host 127.0.0.1 --port 8000

cd ..\tts-service
.\.venv\Scripts\python.exe -m uvicorn app:app --host 127.0.0.1 --port 8001

cd ..\frontend
npm install
npm run dev -- --host 127.0.0.1
```

## Verification results

### Live service checks

- Zakera `/health`: **200**, index ready, 540 chunks, TF-IDF embeddings.
- TTS `/health`: **200**, status `ok`, languages `ar` and `en`.
- TTS `/voices`: **200**, 34 live voices; Egyptian voices listed first.
- Live stack verifier: **10/10 checks passed**.
- Frontend `typecheck`: **PASS**.
- Frontend production build: **PASS**.
- Frontend speech-text tests: **9/9 passed**.
- TTS unit tests: **11/11 passed**.
- Backend/TTS handler tests: **14/14 passed**.
- Real browser UI test: **passed** for all four requested phrases; no playback/CORS errors were logged.

### Four requested Arabic examples

Each request generated real, nonempty MP3 audio from `edge:ar-EG-SalmaNeural`; `ffprobe` parsed all files successfully.

| Test | HTTP audio | Size | Duration |
|---|---:|---:|---:|
| `مرحباً، أنا المساعدة الذكية.` | 200 | 22,176 bytes | 3.696 s |
| `إزيك؟ أنا المساعدة الفرعونية.` | 200 | 25,344 bytes | 4.224 s |
| `عرفيني بنفسك.` | 200 | 14,544 bytes | 2.424 s |
| `اشرحي لي الذكاء الاصطناعي.` | 200 | 19,008 bytes | 3.168 s |

The four live `/chat` requests also returned HTTP 200 Arabic answers. With the shipped 540-chunk Arabic craft index, these general test prompts were classified as `found: false` and returned the project’s documented Arabic “not documented” answer; those returned answers remained valid Arabic input to the TTS pipeline.

The four phrases were also submitted through the running frontend at `http://127.0.0.1:5173`. For each phrase, the UI entered `Preparing the voice…`, then `Speaking`; the rendered avatar canvas showed mouth movement during playback. After the final phrase, the browser state was `idle` / `Ready for a question`. The browser console contained no TTS decode, CORS, or playback errors.

## Audio playback and avatar lip-sync status

The existing frontend flow is:

```text
Zakera /chat
  -> cleanForSpeech / splitIntoChunks
  -> TTS /voices and /tts
  -> exact MP3 Blob
  -> TalkingAvatar.speak()
  -> Web Audio decode and playback
  -> viseme analysis and mouth morph targets
```

The existing browser regression harness verified, with fixture audio and a mocked renderer, that the exact returned audio bytes reach `TalkingAvatar.speak()`, only one clip plays at a time, the mouth event stream moves during playback, and the mouth returns to rest when playback ends. In this repair, the production `edge-tts` audio was generated and media-validated, and the real browser rendered the avatar canvas while entering `Speaking` for all four phrases. The browser tool does not provide a reliable human-hearing measurement, so audible intelligibility should still be confirmed with speakers using `docs/MANUAL_TEST_CHECKLIST.md`.

## Remaining limitations

- `edge-tts` is an unofficial client of a Microsoft service; review its terms before commercial deployment or integrate an official Azure Speech provider.
- The TTS server needs outbound access to the Edge voice service.
- Arabic lip-sync uses the existing English-trained viseme model, so Arabic phonemes may map approximately to the nearest available mouth class.
- The shipped knowledge index is Arabic-only and craft-focused; general prompts may correctly return the documented “not found” response even though that response is spoken.
- Piper and eSpeak remain optional fallbacks and are reported explicitly as unavailable when not installed.
