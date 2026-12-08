# V6.4: عم عبد الرحمن (craftsman) head/face redesign, يوسف (researcher) book and reading-gaze behaviour

Scope: GLB models, their materials/textures, and the avatar renderer's expression profile (new optional `gaze`). Chat, RAG, TTS, voices, API, card layout untouched. Evidence images: `tests/models/` (renders of the actual GLBs, three.js in headless Chromium) and `tests/e2e/shots/v64_gaze_*.png` (frames from the REAL project renderer driving the real GLB).

## 1. عم عبد الرحمن (`egyptian_craftsman`)
| Request | Status | What was done / limit |
|---|---|---|
| Smaller, elegant, naturally wrapped cotton turban | PASS (rendered) | rebuilt: fitted crown + one continuous soft rolled strip wound in 2.6 overlapping turns, cream cotton texture, no brim, no loose flaps. See `abdelrahman_head_yaw*.png` |
| Natural, neat grey hair connected to the head | PASS (rendered) | found the real cause: the hair is a separate alpha-card material (`m005_opacity`) that had never been recoloured, so dark-brown cards showed through. Recoloured to natural silver; hair stays the model's own mesh (no floating panels). Front, side and back checked |
| Full well-shaped grey beard + matching moustache | PASS (rendered) | real 3D geometry now: two alpha-masked strand shells following the jaw line and hanging below the chin, plus a separate moustache; same grey palette as hair and brows |
| Beard/moustache move with the jaw | PARTIAL | the shells are attached to the head bone, not skinned to the jaw morphs: on wide-open mouths the chin moves inside the beard. A flat painted underlay still follows the jaw. Mouth-open render: `egyptian_craftsman_face_mouth_open.png` |
| Realistic elderly face 70-75 | PARTIAL | mesh hollowed by a few millimetres (cheeks, temples, eye sockets, brow ridge), deeper wrinkles, bags, shadowed hollows. The head is still the generic Rocketbox base: he reads as a weathered man in his 60s, not an authentic 70-75 Egyptian elder. Needs an artist-made head |
| Preserve existing clothing | PASS | galabeya, placket, leather apron untouched |

## 2. يوسف (`egyptian_historian`)
| Request | Status | What was done / limit |
|---|---|---|
| Keep face, glasses, hair, academic clothing | PASS | untouched (collar leaves slightly smaller) |
| Open hardcover, brown leather back cover BEHIND cream pages, correct spine / page direction / thickness | PASS (rendered) | book moved 2.5 cm away from the chest (no more clipping into jacket/shirt); leather boards behind the pages with overhang, 3 cm page block, gutter, rounded spine. `youssef_open_book_closeup_front/three_quarter/side.png` |
| Both hands hold it naturally, no reversed/floating geometry | PARTIAL | wrists IK-placed at the lower outer sides, hands hold the edges in all three views. Fingers are the base model's straight hand pose (no wrap) |
| Book never covers the mouth | PASS | top of the book is ~13 cm below the chin |

## 3. Reading/speaking gaze (`gaze` in the expression profile, implemented in `renderer.ts`)
Speaking: looks at the user 3.2-6.2 s, glances down at the book 1.4-2.6 s, looks up, repeats. Eyes lead (`eyeLookDown*` morphs, fast ease), the head follows (pitch about the world X axis, slower ease, on top of the existing idle sway), and a blink is triggered when the gaze changes. Thinking: looks down at the book. Listening: looks at the user, rare short glance. The GLB rest pose is neutral (he looks at the camera when idle).
Verified by `tests/e2e/run_gaze.py` with the REAL `AvatarRenderer` and real GLB in headless Chromium (software WebGL, ~17 fps): 9/9 PASS: 7-9 direction changes in 36 s, book glances 1.6-2.5 s, user gaze 3.6-6.5 s, book share 28-31%, eyes lead the head, head returns to the user within ~1.4 s of leaving "thinking", no page errors.
Caveats: the easing is frame-rate dependent and the renderer caps a frame step at 50 ms, so at ~17 fps the eased values peak at ~0.8-0.9 instead of 1.0 (a 60 fps browser reaches ~1.0). Not yet observed together with live TTS in a real browser: the "speaking" mode comes from the app's existing status, unchanged.

## Technical checks
- Rig and all 67 morph targets (Oculus visemes, `jawOpen`, `eyeBlink*`, `eyeLook*`) identical to the base model for all three characters: `node tools/build_standins/verify_glb.mjs`. Mouth-open and blink renders on both edited models.
- Hajja Fatma untouched. Unit tests 42/42. Chromium chat regression `tests/e2e/run_v6.py`: see last line. One assertion was racy (it assumed /tts requests arrive in chunk order although up to 3 are synthesised concurrently); it now checks no duplicates / no extra words; playback order is guaranteed by code, not asserted.
- Not done: `npm run build` / real typecheck (no network), real TTS audio, and models remain procedural Rocketbox stand-ins.

## Files
Modified: `frontend/src/vendor/talking-avatar/renderer.ts` (+`gaze`, `applyGaze`, `debugGaze`), `TalkingAvatar.ts` (`debugGaze` passthrough), `frontend/src/data/characters.ts` (Youssef's gaze profile), `tools/build_standins/build.mjs`, `textures_v6.py`, two `standin.glb`, three `thumbnail.png`, `tests/e2e/run_v6.py`.
Added: `tests/e2e/gaze_entry.ts`, `gaze_build.mjs`, `run_gaze.py`, `tools/build_standins/extract_opacity.mjs`, new `work/*` textures (beard/hair/moustache strands, hair-card recolour), `docs/V6_4_REPORT.md`, renders.

**Chat regression this round:** Chromium e2e 35/35 PASS; live gaze test 9/9 PASS; 42/42 node unit tests.
