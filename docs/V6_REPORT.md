# V6 modification report: chat-first UI, three characters, voices, lip sync

Environment: Linux sandbox, **no network** (no `npm install`, no Vite, no real three.js/@types, no FastAPI, no edge-tts, no TTS engine), Node 22, Python 3.12,
Chromium 158 (Playwright, headless, audio muted), TypeScript 6.0.3, esbuild. Statuses are strict: PASS = executed here and passed.

## New interaction flow
1. The app opens straight into the chat (`App.tsx`: no gate, no `characterId === null` state). The saved speaker (`localStorage zakera.character`, validated against the registry) or the default craftsman is selected.
2. The speaker selector (thumbnails + names, `CharacterSwitcher.tsx`) sits **inside the chat**, above the text box. Changing it calls `stop()` (cancels synthesis, queued audio and lip sync) and swaps avatar/voice/expression. The conversation id, which is also the RAG `session_id`, never changes.
3. Send -> existing `POST /chat` (body now carries **no `character`**, so Zakera's answer is identical whichever speaker is chosen) -> the answer is shown -> `speakAnswer` speaks it.
4. `speakAnswer`: clean text -> sentence chunks -> `POST /tts {text, language, character}` (the server resolves the voice from `voice_profiles.py`; the page holds no voice ids) -> `TalkingAvatar.prepare()` decodes the chunk and runs the viseme network on the **real decoded samples** -> `TalkingAvatar.play()` schedules it at the end time of the previous clip on the Web Audio clock; its mouth events are stamped with the same start time. Synthesis + analysis run 2 chunks ahead. Stop / new question / character change bump an epoch: nothing prepared earlier can play afterwards. After the last clip the mouth is reset to neutral.
5. If real audio cannot be produced: the text stays, a red voice-failure note with a **Retry voice** button appears. The browser `speechSynthesis` fallback and the approximate mouth animation are no longer used by the conversation flow.

## Requirement status
| # | Requirement | Status | Evidence / what is missing |
|---|---|---|---|
| 1 | Chat is the first screen, no mandatory gate, selector inside chat, selection persisted | **PASS** | e2e `run_v6.py` (Chromium): textarea/Send/mic visible on load, 0 `.gate`, 3 selector radios with loading thumbnails, reload keeps selection |
| 2 | Flow question -> Zakera -> selected character speaks; history and session kept on switch | **PASS** (pipeline, synthetic audio) | answer text == direct Zakera handler answer (2702 = 2702 chars); one `session_id`; 2 Q + 2 A kept after switching; `/tts` carried the selected character id |
| 3 | Three characters, ids kept | **PASS** | `characters.ts`, 41 node tests pass |
| 4a | Craftswoman unchanged | **PASS** | `standin.glb` MD5 identical to the uploaded zip; her builder/textures were not touched |
| 4b | Craftsman redesign (elderly, turban instead of fisherman cap, galabeya, apron, white moustache, wrinkles) | **PARTIAL** | `tests/models/egyptian_craftsman_*.png`. Turban, apron, white moustache/brows, wrinkle texture are real changes. The **face geometry is still the generic Rocketbox male head** (recoloured/aged by texture only): it is not an authentic Egyptian face and needs an artist's GLB (`model.glb` is loaded automatically when delivered). Human review required |
| 4c | Researcher redesign (young, navy academic jacket, glasses, no red suit, **open book**) | **PARTIAL** | `tests/models/egyptian_historian_*.png`: dark hair, round glasses, navy jacket, OPEN book with two visible text pages, page edges and covers, both hands under it, book below the chin. Same generic face limitation. Not delivered: scripted gestures; only head nod/sway/blink from the expression profile |
| 5 | Distinct voices per character | **PARTIAL / BLOCKED** | Server routing verified through the real `/tts` handler: 6 distinct provider voices (Shakir/Guy, Salma/Aria, Hamed/Ryan). **No real voice was synthesised or listened to** (no network, no engine). Edge has only two Egyptian Arabic voices, so the researcher's Arabic voice is `ar-SA-HamedNeural`: distinct but **not Egyptian**. A third Egyptian male voice needs another provider (set `HISTORIAN_AR_VOICE`). |
| 6 | Gapless, ordered, non-overlapping chunk playback | **PASS** (synthetic audio) | 16 chunks of one real Zakera answer: 15 inter-chunk gaps all 0.0 ms on the audio clock, 0 audible overlaps, each chunk requested once in order, spoken words = displayed words minus the cleaner's dropped citation/label tokens (466/470) |
| 7 | Stop, replay, switch mid-speech, stale audio | **PASS** | Stop: 0 active, no later start, mouth neutral; switching mid-speech stops audio and no new clip starts in the next 2.5 s; replay after a switch requests the new character's voice |
| 8 | Mouth driven by real audio, neutral after speech | **PARTIAL** | The real viseme network ran on the decoded audio: 1580 active frames while playing, 0 active frames 700 ms after the end. **Renderer mocked, audio synthetic (not speech), muted**: lip-sync *quality* for real Arabic speech is **untested**. The network is English-trained (see PROJECT_AUDIT.md) |
| 9 | Honest voice failure | **PASS** | TTS down: text shown, `.note-error` + Retry voice, 0 mouth frames, 0 `speechSynthesis` calls, retry speaks once the service is back |
| 10 | Zakera RAG untouched | **PASS** | no change under `backend-zakera/`; `/chat` contract unchanged (the optional `character` field is simply no longer sent) |
| 11 | RTL / LTR, responsive | **PASS** | `dir=rtl` for Arabic, `ltr` after switching, no horizontal overflow at 390 px |
| 12 | `npm run typecheck`, `npm run build` | **BLOCKED** | no network. Substitute: `tsc --strict` (TS 6.0.3, `noImplicitAny` off) with generated stub typings for react/three and a stub renderer: **no errors in project code** (the only errors come from the stubs; an injected error was caught). Real typings may still reveal React/three typing issues |
| 13 | Unit tests | **PASS** | `npm test` equivalent: 41/41 node tests (registry test updated for the new ages, name, open-book props); `tests/test_handlers.py` 14/14; `tts-service/tests/test_core.py` 6/6. `tts-service` tests needing real FastAPI (`test_characters`, `test_voice_matrix`, `test_stabilize`) were **not run** here |
| 14 | Real Zakera + TTS health checks over real HTTP (uvicorn) | **BLOCKED** | handlers served by the stdlib shim (not uvicorn); `/tts` health not exercised against Edge |
| 15 | Browser test in Chrome/Edge with real Arabic speech | **BLOCKED** | Chromium only, synthetic audio, mock renderer. `docs/MANUAL_TEST_CHECKLIST.md` still applies on a machine with network |

## Not done / remaining blockers
- Original, artist-made GLB models for the three characters (authentic faces). Drop `model.glb` into each character folder (spec in `public/avatars/characters/MODEL_SPEC.md`).
- Real voice verification: run `scripts/tts_selftest.py` on a networked machine and listen to all six profiles; replace the researcher's Arabic voice if an Egyptian male voice from another provider is available.
- Real-speech lip-sync review in Chrome/Edge with the real three.js renderer.
- Scripted "natural gestures" (only blinking, head sway and nod are animated).
- `useModelStatus.ts` is now unused by `App.tsx` (kept).
- Previous `tests/e2e/run_e2e.py` targets the old UI (queen/king/gate) and was not updated; use `run_v6.py`.
