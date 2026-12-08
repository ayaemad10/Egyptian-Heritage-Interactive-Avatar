# Test report (round 2)

Environment of every test below: Linux sandbox, Node 22, Python 3.12, TypeScript 6.0.3, esbuild, React 19, Playwright **Chromium 157 (headless, audio muted)**.
**Still no network**: `npm install`, `pip install fastapi`, three.js, Vite, `@types/react` and any TTS engine/model were unobtainable.
Statuses are strict: PASS = executed here and passed; FAIL = executed and failed or limitation confirmed; NOT TESTED = not executed. Mocked parts are named in every section.

## Verdict against the acceptance criteria

> *A real Arabic question must travel Zakera → Arabic TTS → audio Blob → TalkingAvatar.speak() and produce audible speech with visible synchronized mouth movement in a real browser.*

**NOT achieved / NOT verified.** What was proven: a real Arabic question went through the real Zakera engine, a TTS handler, an HTTP response, the app's code, the exact bytes into the real `TalkingAvatar.speak()` in real Chromium, and the library drove its mouth-weight stream in time with playback (section C). What remains unverified, and why:

1. **Arabic speech synthesis**: no TTS engine or Arabic model could be installed (no network). The audio used in the browser test was a fixture: the 3-second *English* speech recording shipped with the avatar library, served in place of TTS output. The Arabic lip-sync quality is therefore **unmeasured**.
2. **Audible output**: Chromium ran headless with `--mute-audio`; I verified the playback pipeline (source started, gain, ended), not sound.
3. **Visible mouth**: three.js is not installed, so the renderer was replaced by a mock that records the weights the library sends it. No pixel of an avatar mouth was drawn.
4. **Real FastAPI/uvicorn** and **real three.js/Vite build** could not be run.

## A. Unit and logic tests: PASS

| Test | Result |
|---|---|
| TTS core (`tts-service`, 6 tests: WAV validity, registry, missing binaries, Piper voice scan) | **PASS** 6/6 |
| Real route handlers of `backend-zakera/app.py` and `tts-service/app.py` called with fastapi stubbed (14 tests, below) | **PASS** 14/14 |
| `speechText` cleaner (7 tests) and real Zakera answers passed through it | **PASS** 7/7 |
| talking-avatar's own suite incl. frame parity with its PyTorch reference (16 tests; run on a temp copy with `.ts` import extensions because the project's runner `tsx` could not be installed; unmodified `renderer.ts`/model code) | **PASS** 16/16 |
| GLB morph targets, both avatars: 15 Oculus visemes + ARKit mouth shapes present (names only; meshopt geometry not decoded) | **PASS** |
| Originals preserved: `backend-zakera/index/*` SHA-256 identical before/after all tests; GLBs and model byte-identical | **PASS** |

Handler tests (stubbed fastapi, `tests/test_handlers.py`): CORS has no wildcard (both services) and wildcard input is rejected; `/reindex` returns 503 when `ADMIN_TOKEN` is empty, whitespace or unset **whatever header is sent**; 401 for wrong/missing token; accepted with the right token (reindex itself stubbed so the index is never touched); `/health` = ok/540 chunks/no LLM; `/chat` Arabic found with sources; off-topic `found:false` with empty sources; empty question rejected; `/tts` returns `audio/wav` that parses as a valid WAV for `ar` and `en` (**test-tone provider, not speech**); 400/413/503 error paths; `/voices`, `/health`.

## B. Type check and build

| Test | Result | Detail |
|---|---|---|
| `tsc --strict --noUnusedLocals` over the whole frontend `src/` using **stubbed** `react`/`three` typings (real TypeScript 6.0.3; `renderer.ts` replaced by a typed stub; library's unused `react.tsx` excluded). Injected-error sanity check confirmed the check catches errors | **PASS (partial)** | This is not `npm run typecheck`: real `@types/react` and `@types/three` were unavailable, so React/three typing mistakes could still exist |
| esbuild bundles the real `App` + hooks + vendored library | **PASS** | |
| `npm install`, `npm run typecheck`, `npm run build` (real dependencies, Vite) | **NOT TESTED** | no network |

## C. Real-browser end-to-end (Chromium, `tests/e2e/run_e2e.py`): 40 checks

What is **real**: Chromium, Web Audio, the app's React code (React 19 bundle), the vendored talking-avatar library including the viseme neural network, the GLB/model files served over HTTP, the real RAG engine/index, the real TTS handler logic. What is **mocked**: three.js renderer (mouth weights recorded instead of drawn); FastAPI (stdlib shim around the real handlers, so real CORS middleware is not exercised); the speech *recognizer* and `speechSynthesis` (injected fakes where noted); the TTS audio (the English speech fixture, labelled as such). Four consecutive runs: 40/40.

| Test | Expected | Actual | Result |
|---|---|---|---|
| load: both StrictMode mounts balanced, 1 live renderer | created - disposed == 1 | created=2 disposed=1 | **PASS** |
| load: female.glb fetched and is a valid GLB | a GLB >0.8 MB loaded | [{'url': '/avatars/female.glb', 'bytes': 821360}, {'url': '/avatars/female.glb', 'bytes': 821360}] | **PASS** |
| footer shows knowledge online + local voice | Knowledge: online / Voice: local voice | Knowledge: online / Voice: local voice / ↻ / New conversation | **PASS** |
| Arabic Q&A: displayed answer == real Zakera answer | identical text | 2702 chars vs 2702 | **PASS** |
| sources rendered from Zakera response | 1 sources | 1 | **PASS** |
| exactly one audio source started for one answer | starts == 1, maxActive == 1 | starts=1 maxActive=1 | **PASS** |
| bytes decoded by the avatar == bytes returned by /tts | same SHA-256 | decoded=['d846f4ee6d036b8120a9b5118c5f5a381d2e565f3ac0fd98587c13414c08b3b8'] served=d846f4ee6d036b81 | **PASS** |
| audio goes through exactly one master GainNode | 1 gain node | 1 | **PASS** |
| mouth stream moves while the clip plays (English speech fixture; renderer mocked) | >=15 active frames, >=4 distinct visemes | frames_in_window=197 active=135 visemes=['E', 'FF', 'I', 'O', 'PP', 'SS', 'TH', 'aa'] | **PASS** |
| mouth starts near audio start and stops near its end | first active <= 600 ms after start; last active <= 600 ms before end | first_after_start_ms=5 last_before_end_ms=12 | **PASS** |
| mouth returns to rest after the clip | all frames >600 ms after end are silent | 64 frames, active=0 | **PASS** |
| no console/page errors during the flow | none | [] | **PASS** |
| new question while speaking: previous audio stopped, never overlapped | maxActive == 1 and stop() called | maxActive=1 stops=1 | **PASS** |
| mute drives master gain to 0 | gain ~ 0 | 0 | **PASS** |
| unmute restores the volume | gain ~ 0.9 | 0.9 | **PASS** |
| volume slider sets the gain | gain ~ 0.3 | 0.3 | **PASS** |
| avatar switch loads male.glb inside the same renderer/AudioContext | no new renderer or AudioContext | renderers created=2 (was 2) contexts=1 | **PASS** |
| avatar switch stops current speech | no active source | 0 | **PASS** |
| double 'Listen' click never plays two sources at once | maxActive == 1 | 1 | **PASS** |
| Stop button: idle, audio stopped, mouth at rest | state idle, active 0, last frames silent | state=idle active=0 | **PASS** |
| unmount while speaking releases everything | all renderers disposed, all AudioContexts closed | disposed=2/2 contexts=['closed'] | **PASS** |
| no console/page errors (overlap, mute, switch, stop, unmount) | none | [] | **PASS** |
| muted before speaking: gain 0 but mouth still animates | gain ~ 0, active frames > 0 | gain=0 active_frames=21 | **PASS** |
| browser-voice fallback is labelled approximate | note says mouth movement is approximate / not synchronised | Only the first part of the answer was read aloud; the full text is shown. The voice comes from the browser, so | **PASS** |
| fallback: no Web Audio clip is started (no real-audio claim), mouth animated approximately | starts == 0, active frames > 0 | starts=0 active_frames=70 | **PASS** |
| fallback: speaks once, returns to idle | speak() called once, idle | 1 | **PASS** |
| no voice anywhere: text shown, clear notice, idle | answer visible + 'no Arabic voice' note + idle | Only the first part of the answer was read aloud; the full text is shown. No Arabic voice  | **PASS** |
| backend unreachable -> clear error, nothing spoken | error text mentions port 8000; idle | Cannot reach the knowledge server. Make sure it is running on port 8000, then try again. | **PASS** |
| HTTP 503 (index not ready) -> specific message | mentions ingest.py | The knowledge index is not ready. Run ingest.py, then try again. | **PASS** |
| off-topic question: 'not documented' flag, no sources list | flag shown, 0 sources | No documented answer | **PASS** |
| mic start uses ar-EG for Arabic and shows live interim text | recognizer.lang == ar-EG; interim visible | ['ar-EG'] | **PASS** |
| recognised text lands in the editable box and is NOT auto-sent | textarea == transcript; no /chat request | ازاي بيعملوا المشبك الدمياطي؟ | **PASS** |
| edited transcript is what gets sent | user bubble contains the edit | ازاي بيعملوا المشبك الدمياطي؟ وايه خاماته؟ | **PASS** |
| mic start uses en-US for English | recognizer.lang == en-US | ['en-US'] | **PASS** |
| permission denied -> specific message, typing still works | denied message | Microphone permission was denied. Allow it in the browser settings or type your question. | **PASS** |
| browser without speech recognition -> clear message | unsupported message | This browser has no speech recognition. Use Chrome or Edge, or type your question. | **PASS** |
| English UI is LTR | html dir=ltr | ltr | **PASS** |
| Arabic UI is RTL | html dir=rtl, lang=ar | rtl | **PASS** |
| desktop: no horizontal overflow | scrollWidth <= clientWidth | True | **PASS** |
| mobile 390px: no horizontal overflow | scrollWidth <= clientWidth | True | **PASS** |

## D. Defects found and fixed this round

1. `vendor/talking-avatar/index.ts` was **empty** (my own earlier no-op rewrite truncated it) and would have broken the build. Restored from the upload. Found by the type check.
2. A clip that ends without trailing silence left the **mouth frozen** on its last shape. The app now resets the avatar when playback ends. Found by the browser test.
3. The UI said **"speaking" while the library was still analysing the clip** (before any sound). `speak()` got an `onStart` callback; "speaking" now begins when playback begins.
4. An exception while applying a browser voice would leave the UI **stuck on "preparing"**. Now caught.
5. `/reindex` was open when `ADMIN_TOKEN` was unset, and CORS allowed every origin (see PATCH_NOTES, changed with your approval).
6. Late `speak()` guard: an empty clip can no longer start audio after being superseded.

## E. FAIL (confirmed limitation)

| Test | Result | Detail / fix |
|---|---|---|
| English questions against the knowledge base («What is pottery in Egypt?», «Tell me about the craft of tanning») | **FAIL** | `found:false`. The shipped 540-chunk index is Arabic-only TF-IDF, so English retrieval is unsupported. **The index was not rebuilt or modified** (SHA-256 unchanged). Fix, with your approval and the original `Egypt_Craft_Documentation.xlsx`: multilingual embeddings + re-ingest, or a translation step |

## F. Tools I wrote and self-tested (they test the scripts, not your services)

| Tool | Result |
|---|---|
| `scripts/verify_stack.py` (real HTTP checks of `/health`, `/chat`, `/voices`, `/tts`, CORS, `/reindex`, saves WAVs for listening). Self-test against the shim: 10/10. It found one bug in itself, now fixed. Note it **cannot** tell speech from a tone | **PASS** (script only) |
| `tests/e2e/probe_wav.py` (lip-sync probe). English baseline with the library's fixture: mouth active in 77% of frames, 6.7 shape changes/s, shapes aa 33% / E 15% / PP 12% / I 11% / SS 9% / O 7% / TH 7% / FF 7% | **PASS** (English baseline only) |

## G. NOT TESTED (needs your machine)

| Item | Why |
|---|---|
| Real `npm install` / `typecheck` / `vite build` | no network |
| Real FastAPI + uvicorn: `/health`, `/chat`, `/voices`, `/tts` over real HTTP, real `CORSMiddleware`, real 422 handling | fastapi not installable. Run `python scripts/verify_stack.py` |
| `/tts` output **played and heard**, Arabic and English from a real engine | no engine/model, no speakers |
| **Arabic lip-sync quality** (any claim). English-trained model; unmeasured. Run `probe_wav.py` on an Arabic clip, then docs/MANUAL_TEST_CHECKLIST.md #5 | no Arabic audio could be produced |
| Visible mouth movement on the actual 3D avatar, avatar morph application, lighting/rendering | three.js absent, no real GLB render |
| Real microphone: permission prompt, real `ar-EG` / `en-US` recognition. (UI behaviour with a **fake** recognizer passed in section C) | no microphone |
| Real browser `speechSynthesis` voices (section C used a fake) | none installed |
| Audible volume/mute (gain values verified, sound not heard) | muted headless browser |
| Windows 11: `scripts/*.ps1`, Piper/eSpeak install | no Windows |
| Firefox, Safari, mobile devices | not available |
| Long-running leak check | not run (only unmount-cleanup verified) |
