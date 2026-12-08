# Zakera: Egyptian heritage guide (v6: three characters)

**Status: not complete.** Three characters (Egyptian Craftsman, Craftswoman, Historian: male) share one RAG backend, with per-character voice profiles,
bilingual question handling, local conversation history and a character-selection gate. The original 3D models are **not delivered**: the app shows
labelled stand-ins until `public/avatars/characters/<id>/model.glb` exists. See `docs/ACCEPTANCE_REPORT.md` for exactly what is verified and what is not.

```
frontend:  npm ci && npm run dev            (tests: npm run typecheck && npm test && npm run build; models: npm run inspect:glb -- file.glb)
backend:   cd backend-zakera && pip install -r requirements.txt && uvicorn app:app --port 8000
tts:       cd tts-service && pip install -r requirements.txt && uvicorn app:app --port 8001      (voices: .env.example)
tests:     pytest tts-service ; pytest tests ; python tests/browser/run_browser.py ; python tests/lipsync/run_lipsync.py
stand-ins: node tools/build_standins/prep.mjs && python tools/build_standins/textures.py && node tools/build_standins/build.mjs
```
Deployment: set `ALLOWED_ORIGINS`, `ADMIN_TOKEN`, an LLM key (needed for English answers) and the character voice variables on the servers only; the page never holds keys or voice ids.

---

# ذاكرة · Egyptian voice guide

Ask a question about Egyptian crafts and heritage by typing or speaking, read the answer from the **Zakera RAG knowledge base**, hear it spoken, and watch a **3D avatar** lip-sync to the audio.

> **Status (read this first):** complete source, **not yet verified end to end on a real machine.** The build sandbox had no network, so a real `npm install`/`build`, the real FastAPI servers, any Arabic TTS engine, a real microphone, audible sound and a drawn 3D avatar were all **NOT TESTED**. What *was* tested (40 real-Chromium checks with a mocked 3D renderer, 14 handler tests, unit tests, a stub-assisted strict type check) and what was not is listed precisely, section by section, in `TEST_REPORT.md`. **Arabic lip sync has never been measured.** Your first steps: `npm run typecheck`, `npm run build`, `python scripts/verify_stack.py`, then `docs/MANUAL_TEST_CHECKLIST.md`.

## How the parts talk

```
 browser (React, :5173)
   |  1. text, or mic -> Web Speech API -> editable text box
   |  2. POST /chat {question, session_id}        -> backend-zakera (FastAPI, :8000)  -> answer + sources
   |  3. clean the answer for speech (strip [1], bullets, links; cap length)
   |  4. POST /tts {text, language, voice_id}      -> tts-service (FastAPI, :8001)      -> WAV
   |  5. avatar.speak(WAV)  -> viseme model -> mouth morph targets, audio plays through a gain node
   '  fallback if no local voice: browser speechSynthesis + approximate (unsynchronised) mouth
```

The written answer and its sources are always shown exactly as Zakera returned them. If Zakera finds nothing (`found: false`) the fixed "not documented" message is shown with no sources; nothing is invented.

## Install on Windows 11

1. Install **Python 3.10+** and **Node.js 18+** (tests of the text cleaner need Node 22+).
2. In PowerShell, from this folder:
   ```powershell
   powershell -ExecutionPolicy Bypass -File .\scripts\setup-windows.ps1
   ```
   or by hand: create a venv in `backend-zakera` and `tts-service` and `pip install -r requirements.txt`; run `npm install` in `frontend`; copy each `.env.example` to `.env` (`frontend/.env.local`).
3. Start (three windows):
   ```powershell
   powershell -ExecutionPolicy Bypass -File .\scripts\start-dev.ps1
   ```
   or individually:
   ```powershell
   cd backend-zakera; .\.venv\Scripts\python -m uvicorn app:app --port 8000
   cd tts-service;    .\.venv\Scripts\python -m uvicorn app:app --port 8001
   cd frontend;       npm run dev
   ```
4. Open <http://127.0.0.1:5173> in **Chrome or Edge**. No API key is needed; Zakera runs in extractive mode.

Checks: <http://localhost:8000/health> (`"status":"ok"`), <http://localhost:8001/health> (lists providers and languages).

## Using it

- **Type** a question (Arabic or English UI) and press Enter or Send. The knowledge base is Arabic; Egyptian colloquial questions work («ازاي بيعملوا المشبك الدمياطي؟»). English questions currently return "not documented" (see Limitations).
- **Speak:** choose the speech language, press the microphone, speak, press again. The recognised text appears in the box: **edit it, then press Send**. Starting the mic stops any playing answer.
- **Avatar:** pick a guide in the side panel; the model is swapped inside the same 3D scene and any speech is stopped.
- **Volume / mute / stop** are under the avatar. "Listen" replays any answer.

## Speech input: privacy

Recognition uses the browser's Web Speech API. In Chrome and Edge the audio is **sent to Google/Microsoft servers**; it is not processed locally and needs internet. If you need local privacy, type instead. (The UI states this under the input box.)

## Speech output (TTS)

`tts-service` has a provider interface (`providers/base.py`). Providers, tried in `TTS_PROVIDERS` order:

| Provider | What it is | Status here |
|---|---|---|
| `piper` | Local neural TTS. You install the `piper` program and put `<voice>.onnx` + `<voice>.onnx.json` files in `tts-service/models/`. Pick an Arabic voice and check its licence. Requirements, licences and a Windows recipe: **`tts-service/MODELS.md`** | wrapper written, **not tested**, no voice obtained |
| `espeak` | `espeak-ng` program; robotic but supports Arabic and English (GPL-3.0, executed, not bundled) | wrapper written, **not tested** |
| `testtone` | Sine tone for pipeline checks only; enable with `TTS_ENABLE_TEST_PROVIDER=1`. Not speech | unit-tested |

API: `GET /health`, `GET /voices`, `POST /tts {text, language: "ar"|"en"|"auto", voice_id?}` returns `audio/wav`.
If no local voice covers the language, the frontend falls back to the browser's voice (if the OS has an Arabic one), otherwise shows the text with a notice. **With the browser voice the mouth movement is approximate and not synchronised**, because that audio cannot be captured.

**The whole answer is spoken.** The text is cleaned (citation marks, bullets, links removed; no words dropped), split into sentence chunks (<= 220 chars), each chunk is synthesised by `tts-service`, and the chunks are played in order (the next one is requested while the current one plays). The avatar lip-syncs to each chunk's real audio. There is no length cap.

**Egyptian Arabic voices (server side).** The `edge` provider (package `edge-tts`, MP3 output) lists the voices the live service really offers and advertises only those; Egyptian `ar-EG-SalmaNeural` (female) and `ar-EG-ShakirNeural` (male) are preferred. The TTS **server** needs internet access to `speech.platform.bing.com`; the user's device needs no Arabic voice. Check `http://127.0.0.1:8001/voices` and `/health`: if `edge` is listed as unavailable, the reason is shown there. `edge-tts` is an unofficial client; for commercial use check its terms or add Azure Speech as a provider. Browser speech is used only as a last resort when no server voice exists.

## Avatars

`female.glb` and `male.glb` (Microsoft Rocketbox, MIT) are loaded from `frontend/public/avatars/`; the lip-sync model from `frontend/public/model/`. Both GLBs contain all 15 Oculus visemes and the ARKit mouth shapes (see `PROJECT_AUDIT.md`). They are business-attire models and are labelled as such ("Female guide / Male guide"), **not** as a queen or king.

**Arabic lip sync:** the viseme network was trained on English read speech (LibriTTS-R). Arabic sounds with no English counterpart (e.g. ع ح ق ص ط) are mapped to the nearest English mouth class, so expect plausible but imperfect motion. **This has not been tested or measured** (no Arabic audio could be generated here); use the probe and the manual checklist above. With the browser-voice fallback the mouth is only an approximate, unsynchronised animation.

### Next steps for Queen / King / Scholar

New 3D assets are required: Egyptian-styled head/hair/clothing meshes, exported as `.glb` with all 15 `viseme_*` morph targets (names as in `PROJECT_AUDIT.md`) plus `eyeBlinkLeft/Right`, `jawOpen`; if names differ, supply a `morphTargets` map. Add each to `frontend/public/avatars/` and an entry in `frontend/src/data/avatars.ts`. Validate with the morph check described in the audit.

## Troubleshooting

| Symptom | Fix |
|---|---|
| "Cannot reach the knowledge server" | Start `backend-zakera` on port 8000; check `/health` |
| `"status":"no_index"` | `backend-zakera/index/index.pkl` is missing; you need the data spreadsheet and `python ingest.py` |
| Answer shown but silent | Footer "Voice" says *no voice*: install Piper/eSpeak or an Arabic OS voice. Click once on the page before expecting sound (browser autoplay rule) |
| Avatar mouth does not move but sound plays | You are on the browser-voice fallback (approximate) or the GLB failed to load; see the browser console |
| Mic does nothing / error | Use Chrome or Edge, allow the microphone, need internet. Typing always works |
| CORS errors | Set `TTS_ALLOWED_ORIGINS` for the TTS service and `VITE_*_URL` in `frontend/.env.local` |
| Black avatar area / WebGL error | Enable hardware acceleration, update the GPU driver |
| `npm run build` type errors | The code was written without a compiler; fix reported lines, then retry |

## Verifying on your machine

1. `cd frontend; npm install; npm run typecheck; npm run build`: fix anything real `@types/react`/`@types/three` report.
2. Start the services, then `python scripts/verify_stack.py`: real HTTP checks of `/health`, `/chat`, `/voices`, `/tts` (Arabic and English), CORS and `/reindex`. It saves `verify_out/tts_ar.wav` and `tts_en.wav`: **listen to them**; the script proves a valid non-silent WAV, not intelligible Arabic.
3. Measure how the English-trained viseme model behaves on Arabic: `python tests/e2e/probe_wav.py verify_out/tts_ar.wav` (needs Python + Playwright + esbuild; developer tooling, see the file header). It reports how much and how the mouth moves, not whether the shapes are right.
4. Work through `docs/MANUAL_TEST_CHECKLIST.md` in Chrome/Edge (audible speech, visible lip sync, mic, controls) and record PASS/FAIL.

Local test suites: `python -m unittest discover -s tts-service/tests`, `python -m unittest tests.test_handlers` (uses a stand-in for fastapi), `cd frontend && npm test`.

## Security

- **CORS:** both services accept browser calls only from an explicit allow-list (`ZAKERA_ALLOWED_ORIGINS`, `TTS_ALLOWED_ORIGINS`); a wildcard is ignored. **Before deploying publicly, set these to your real site origin(s)** and serve everything over HTTPS (the browser microphone also requires HTTPS on non-localhost origins).
- **`/reindex`** requires the `X-Admin-Token` header. If `ADMIN_TOKEN` is missing or empty the endpoint is **disabled** (503), never open. Generate a long random token (e.g. `python -c "import secrets; print(secrets.token_urlsafe(32))"`) and keep it in `backend-zakera/.env`, never in source. Without the original Excel dataset a reindex cannot run anyway.
- No API keys are needed or stored; `.env` files are git-ignored, only `.env.example` files are committed. `TTS_ENABLE_TEST_PROVIDER` must stay `0` in production.
- `index/index.pkl` is a pickle: only ever load an index you built yourself.
- The background file watcher (`WATCH_DATA`, on by default in the original backend) can reindex if the Excel file changes on disk; set `WATCH_DATA=0` if you do not want that.

## Knowledge base and English

The shipped 540-chunk index is **Arabic-only TF-IDF**; it was **not rebuilt or modified** (checksums verified). English questions therefore return "not documented" (`found: false`): verified, and listed as a FAIL in the test report. English speech input and output work for English text, but the knowledge itself is Arabic. Supporting English retrieval needs the original `Egypt_Craft_Documentation.xlsx`, a multilingual embedding model and your explicit approval to re-ingest.

## Limitations

- Zakera `/reindex` needs `data/Egypt_Craft_Documentation.xlsx`, which was not supplied.
- No head movement, no Egyptian-styled models, no verified Arabic voice (see `PATCH_NOTES.md`).

Licences: this integration inherits MIT for talking-avatar and the Rocketbox avatars; Zakera had no licence file in the upload.
