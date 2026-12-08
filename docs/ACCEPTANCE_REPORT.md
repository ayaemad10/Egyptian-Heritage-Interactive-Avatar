# Acceptance report: three Egyptian characters (v6, built on v5 tts-fix)

Statuses: PASS / PARTIAL / BLOCKED / NOT VERIFIED. **The project is NOT complete**: the three original character models, real Egyptian voices,
real Arabic audio, the microphone and a real LLM could not be provided or tested in this environment. Everything around them is implemented.

| Requirement | Status | Evidence |
|---|---|---|
| Three correct Egyptian identities | PASS | `frontend/src/data/characters.ts` (ids, ar/en names, genders: craftsman M, craftswoman F, **historian M**, ages, specialties, profiles, validated registry); 8 registry tests in `characters.test.ts` incl. rejects duplicate id / missing field / bad path; Pharaoh and Queen not in the registry (their GLBs moved to `public/avatars/legacy-royal/`, unreferenced). |
| Craftsman GLB | BLOCKED | Original models need a 3D artist (spec: `public/avatars/characters/MODEL_SPEC.md`). `model.glb` is picked up automatically when delivered (`resolveModel`, tested). Meanwhile a labelled **stand-in** (`assets/standin.glb`: Rocketbox base + striped galabeya + skullcap) is shown. Its face is the generic Rocketbox face, young, not Egyptian-specific. |
| Craftswoman GLB | BLOCKED | Same. Stand-in: headscarf with embroidered border + dress. |
| Historian GLB | BLOCKED | Same. Stand-in: tarboosh, galabeya, **leather book held in both hands (2-bone IK pose)**. Book/pose exist only in the stand-in. |
| Stand-in models validate | PASS | `npm run inspect:glb`: all three PASS (GLB 2.0, 80-joint rig, 15 Oculus visemes, ARKit shapes, scale, orientation, textures). Structure only; says nothing about looking authentic. |
| Character selection | PASS | Browser test (real Chromium + built app): exactly 3 cards, names EN/AR, RTL, badges, select → stage with one WebGL canvas. Screenshots `tests/browser/shots/`. |
| Three Arabic voices | PARTIAL | Six distinct provider voice ids configured server side (`tts-service/voice_profiles.py`, env overrides); tests prove distinct ids and routing. **Never listened to** (Edge unreachable here). Edge has only two Egyptian Arabic voices, so the historian's Arabic default is `ar-SA-HamedNeural` (different, **not Egyptian**). |
| Three English voices | PARTIAL | Same: `en-US-GuyNeural`, `en-US-AriaNeural`, `en-GB-RyanNeural` defaults, unverified by ear. |
| Character-specific TTS | PARTIAL | Page sends only `character`+`language`; server resolves voice (tests: `test_voice_matrix.py` 8 tests; browser test sees `{character, language, voice_id:null}`). v5 retry/timeout/encoding/cancel logic untouched (40 old tests still pass). Real synthesis not run. |
| Arabic text chat | PASS | Real index (540 chunks) + real FastAPI via browser: Arabic answer, 3 sources, expandable metadata. |
| English text chat | PARTIAL | Language policy implemented (`rag/pipeline.py`, `rag/personas.py`). Without an LLM the server returns an honest English limitation, no sources (tested, browser-tested). With an LLM: translate → Arabic retrieval → English answer; plumbing tested with a **test double** LLM only. Real translation quality NOT VERIFIED. |
| Arabic STT | NOT VERIFIED | Browser Web Speech API (pre-existing `useSpeechRecognition`, editable transcript, error states). Mic language now follows the answer language. No microphone here. |
| English STT | NOT VERIFIED | Same. |
| Arabic lip-sync | BLOCKED | No Arabic audio can be generated offline; English audio does not prove Arabic. The detector model may not fit Arabic phonetics: unknown. |
| English lip-sync | PARTIAL | `tests/lipsync/run_lipsync.py`: real synthesized speech (ffmpeg/flite, 3 voices) through the real viseme detector + coarticulation: 84% mouth activity, 11 distinct visemes, mouth back to rest. Offline analysis, not a real-GPU render of the face. |
| Facial expressions | PARTIAL | Per-character profiles (blink rate, brows, smile) in the engine (`ExpressionProfile`). Measured in a slow software-GL run: smile peak 0.096 craftsman vs 0.163 craftswoman. Whether it looks right: NOT VERIFIED. |
| Hand/head animations | PARTIAL | Head motion implemented and measured (about 0.03 rad). No hand gesture animation exists; only the historian's static book pose in the stand-in. |
| Shared RAG | PASS | `test_api_real.py`: all three characters get identical `sources`/`references`; persona only appended **after** the unchanged grounding prompt. |
| Grounded citations | PASS | Tests: every cited source id comes from retrieved references; off-topic → `found:false`, no sources; source URLs rendered as links only for http(s). |
| English knowledge retrieval | PARTIAL | As "English text chat": mechanism tested, real-LLM behaviour unverified. |
| Conversation persistence | PASS | 10 store tests + browser: title from first question, restore after reload, new/restore/delete, same id across character and language change, corrupt storage ignored. **Local to this browser only; no cloud sync.** |
| Character switching | PASS | Browser: same conversation id, 2→2 messages, no new /chat, one canvas, state idle (audio stopped). Old model disposal is done by the unchanged renderer (not separately measured). |
| Mobile responsiveness | PASS | Headless Chromium at 390/820/1280: no horizontal overflow, composer + mic visible. Not tested on real devices or real mobile GPUs. |
| Security | PARTIAL | Checked: no keys in the page, CORS rejects foreign origins, `/reindex` closed without token, input limits, safe links, corrupt storage. Not a full audit; no rate limiting. |
| Regression tests | PASS | See below. |

## Test runs (all executed here)
| Command | Result |
|---|---|
| `npm run typecheck` | pass |
| `npm test` (frontend) | 41/41 (was 20) |
| `npm run build` | pass (`build:app` does not exist in this repo) |
| `python -m compileall -q backend-zakera tts-service` | pass |
| `pytest` in `tts-service` | 48 passed (was 40) |
| `pytest tests` | 14 passed, 1 skipped (see below) |
| `tests/browser/run_browser.py` (+ `--mobile`) | all checks PASS (real RAG + TTS test-tone provider + built app + Chromium/WebGL) |
| `tests/lipsync/run_lipsync.py` | PASS |

Changed existing tests, with reason (none weakened): `test_characters.py` expects the new `source` key in `resolve()`; `tests/test_handlers.py` was **already failing at v5** (stale fastapi stub lacks `Request`), so it is skipped when real fastapi is installed and its behaviour is covered by `tests/test_api_real.py`. The old `tests/e2e` (mock-renderer, old UI) was not updated and is superseded by `tests/browser`.

## External requirements to finish
1. Three original GLBs (spec above) + PNG portraits. 2. Listening review of the six voices; a second Egyptian male voice for the historian.
3. A real LLM key + bilingual review of English answers. 4. A real microphone test (Chrome/Edge) in both languages.
5. Real Arabic TTS audio through `docs/MANUAL_TEST_CHECKLIST.md`. 6. Production `ALLOWED_ORIGINS`, `ADMIN_TOKEN`.
