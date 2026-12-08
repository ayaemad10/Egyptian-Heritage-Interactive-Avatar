# Project audit

Everything below was verified by reading the source or by running code in the build sandbox. Items I could not verify are marked.

## 1. zakera_rag-main (Python / FastAPI)

| Topic | Finding (source) |
|---|---|
| Entry point | `app.py`, run with `uvicorn app:app --port 8000` |
| Chat request | `POST /chat`, body `{"question": str (1-1000 chars, required), "session_id": str = "default"}` (`ChatRequest`) |
| Chat response | `{answer, sources[], references[], found}` plus `mode` **only when `found` is true** (`rag/pipeline.py::ask`) |
| `sources[]` item | `{n, id, title, publisher, date, url}`; `n` matches the `[n]` markers in the answer |
| `references[]` item | `{n, craft, governorate, section, record_id, score, source_ids}` |
| Other routes | `GET /health` (`status` is `ok` or `no_index`, plus `chunks`, `llm`, `embeddings`), `GET /crafts`, `POST /reindex`: **as uploaded** it was open when `ADMIN_TOKEN` was unset; **now** it is disabled (503) unless `ADMIN_TOKEN` is set and the `X-Admin-Token` header matches (constant-time compare) |
| Errors | `503` when the index is not loaded; `422` for an empty/over-long question |
| CORS | **As uploaded:** `allow_origins=["*"]`. **Now (round 2, with your approval):** explicit allow-list from `ZAKERA_ALLOWED_ORIGINS`, wildcard rejected |
| Index loading | On startup `RagEngine()` loads `index/index.pkl` (pickle). **Verified:** loads, 540 chunks, embeddings = `tfidf`, LLM = `none` |
| Default mode | No LLM key -> `mode: "extractive"`: the answer is the top 3 retrieved passages, formatted as `أقرب ما وُجد في قاعدة البيانات:` + `[n] craft — section` blocks. No key is needed |
| LLM providers | Gemini, Groq, Ollama, OpenAI-compatible, in `rag/llm.py`; automatic fallback to extractive on any failure |
| Not-found behaviour | Off-topic or unmatched questions return a fixed Arabic `NOT_FOUND` message with `found: false` and empty `sources` (nothing is invented) |
| Sessions | `session_id` keeps the last 4 exchanges in memory; follow-ups such as «وايه خاماتها؟» reuse the previous topic |

**Missing / caveats**

- `data/Egypt_Craft_Documentation.xlsx` is **not in the upload**. The shipped index works without it, but `POST /reindex`, `python ingest.py` and the file watcher cannot rebuild until the spreadsheet is supplied. I did not touch the index.
- `fastembed` is not installed in my sandbox and the shipped index was built with TF-IDF only, so retrieval is lexical and **Arabic-only**. Verified: English questions about crafts return `found: false`.
- No `LICENSE` file for this project was in the zip.
- `index.pkl` is a pickle: only load index files you built yourself or trust.

## 2. talking-avatar-master (TypeScript / three.js)

| Topic | Finding |
|---|---|
| Package | `@interviewflowai/talking-avatar` 0.3.0, MIT, ESM only; peers `three >=0.160`, `react >=18` (optional); dev versions: three 0.186, react 18.3.1, vite 5.4, TypeScript 5.6 |
| Public API | `TalkingAvatar({container, avatarUrl?, morphTargets?, modelUrl?, streamDelayMs?, onError?})`; `ready`, `setAvatar(url)`, `speak(url \| ArrayBuffer \| Blob)`, `stopSpeaking()`, `attachStream()`, `detachStream()`, `setStatus("listening" \| "thinking")`, `dispose()`; React wrapper `TalkingAvatarView` |
| Asset loading | Avatar: `GLTFLoader` + meshopt decoder from the URL given. Model: `fetch(modelUrl)` -> `parseVisemeModel`. **Defaults point to jsDelivr**; this project overrides both to local files |
| Lip sync | Audio is decoded in the browser, resampled to 16 kHz, run through a ~260k-parameter conv net (22 *English* phoneme-class visemes), then coarticulation, then morph targets. `speak()` plays the audio itself, so audio must not be played elsewhere |
| **No volume / mute** | `speak()` and `attachStream()` connect straight to `AudioContext.destination`; there is no gain node. Patched in the vendored copy (see PATCH_NOTES.md) |
| Head movement | The renderer animates only mouth, blinks and brows. No head motion exists; none was added (see README) |
| Cleanup | `dispose()` stops audio, disposes geometries/materials/textures, the PMREM generator and the WebGL renderer, cancels the animation frame, removes the canvas, closes the AudioContext. Read in source; not exercised in a browser here |
| Autoplay | An AudioContext is created lazily and resumed in `speak()`; it must follow a user gesture |

**GLB validation** (parsed from the GLB JSON chunk; both files are meshopt-compressed, so I read morph target *names*, not geometry):

| File | Morph targets | Oculus visemes (all 15) | ARKit `jawOpen, mouthFunnel, mouthPucker, mouthRollLower, mouthClose, mouthPressLeft/Right, eyeBlinkLeft/Right, browInnerUp` |
|---|---|---|---|
| `female.glb` (Rocketbox f020, 821 KB) | 67 | all present | all present |
| `male.glb` (Rocketbox m005, 1021 KB) | 67 | all present | all present |

No remapping is required. Both avatars are business-attire Rocketbox models (MIT).

**Arabic caveat:** the viseme network was trained on English read speech (LibriTTS-R). Arabic sounds without an English counterpart (e.g. ع، ح، ق، ص، ط) are mapped to the nearest English mouth class. Expect plausible but imperfect Arabic lip sync. It has not been evaluated here.

## 3. Compatibility decisions

React 18.3.1, three 0.186, Vite 5.4, TypeScript 5.6 are exactly the library's own dev versions, so no upgrades were made. Python dependencies are the Zakera `requirements.txt` unchanged; the TTS service adds nothing beyond `fastapi` and `uvicorn`.

## 4. Environment limits during the build

The build sandbox had **no network access**: `npm install` and `pip install fastapi` were impossible. Consequences are listed in TEST_REPORT.md as NOT TESTED.
