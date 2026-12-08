# V6.3: design refinement of the craftsman (Hassan) and the professor (Dr. Adam)

Scope: GLB models, their materials/clothing and the textures only. Chat, RAG, TTS, voices, API, conversation code and the card/arch/background layout were NOT touched (the card layout and golden arch from your screenshots do not exist in this project's code, so there was nothing to preserve or change there). Evidence: `tests/models/` (renders of the actual GLBs made with three.js in headless Chromium, `tools/render`).

**Names.** The registry still shows "Uncle Abdelrahman / عم عبد الرحمن" and "Youssef / يوسف" (the V6.2 brief). Your new brief and screenshots say "Hassan" and "Dr. Adam". I did not rename anything without being asked: it is a two-line change in `frontend/src/data/characters.ts` (`name` and `title`), ids and voices are unaffected. "Hassan"/"Dr. Adam" in this report mean `egyptian_craftsman` / `egyptian_historian`.

## Hassan (`egyptian_craftsman`)
| Request | Status | What was done / limit |
|---|---|---|
| Visibly older face, realistic wrinkles | PARTIAL | five forehead lines, crow's feet, eye bags, cheek/jowl folds, age spots painted into the face atlas. The head GEOMETRY is the generic Rocketbox male head; a mesh cannot be aged by texture alone, and he still reads as ~55-65, not 70+ |
| Turban kept, better shape and fabric | PASS (rendered) | rebuilt as a soft wrapped bundle: irregular folds, three wide flat cloth layers wound diagonally, tucked-in lower edge, warm cream cotton texture. Not a hat shape. Less volume and less cloth detail than your reference portrait |
| Fuller grey hair under the turban | PARTIAL | silver hair rolls at the temples and around the back, plus a silver recolour of the existing hair. Strand detail is limited |
| Full neat grey beard + grey moustache | PARTIAL | painted into the face texture (so it moves with the jaw/lip morphs: verified mouth-open render). It is flat, not 3D hair, and reads a little like a grey mask in close-up |
| Authentic rural clothing | PASS (rendered) | worn slate-indigo linen galabeya with a cream button placket and round collar band, brown leather workshop apron with straps and buckles. Not a plaid shirt (I chose the galabeya) |
| Genuine craftsman, not generic | PARTIAL | face identity is still a generic stand-in |

## Dr. Adam (`egyptian_historian`)
| Request | Status | What was done / limit |
|---|---|---|
| Preserve face, hair, glasses, identity | PASS | head mesh, hair texture and the round glasses untouched. Note: your screenshot shows curly hair and square glasses; THIS project's model has straight dark hair and round glasses. I preserved what is in the project |
| Navy academic blazer over clean linen shirt | PASS (rendered) | navy twill blazer with notch lapels and buttons, V opening with a linen shirt, collar leaves and pearl buttons. A cardigan was not used |
| Proper open hardcover, brown leather back cover BEHIND cream pages, visible spine, thickness | PASS (rendered) | leather boards behind the pages with 2 cm overhang and real thickness, 3 cm page block with stacked-sheet edges, page surface dipping into the gutter, rounded leather spine with gold bands. See `adam_open_book_closeup_*.png`, `adam_reading_side.png` |
| Both hands naturally holding it | PARTIAL | both wrists are IK-placed at the book's lower outer sides and hold it by the edges (visible in the renders), but the fingers are the base model's un-curled hand pose: no finger wrapping, thumbs not on the pages |
| Looks down at the book as if reading | PASS (rendered) | neck and head pitched ~24 degrees in the rest pose, eyes/glasses follow. The renderer's idle sway/nod is applied on top of this rest pose (code read, not run live) |
| Looks like a professor | PARTIAL | clothing, glasses, book pose read as academic; the face is still the generic stand-in |

## Technical checks
- Rig and morphs kept: `tools/build_standins/verify_glb.mjs` confirms all 67 morph targets (Oculus visemes, `jawOpen`, `eyeBlinkLeft/Right`) are identical to the base model and every base joint is present, for all three characters. Mouth-open and blink renders on both edited models: `*_face_mouth_open.png`, `*_face_blink.png`.
- Hajja Fatma's GLB is byte-identical to V6.2 (not part of this request).
- Unit tests 42/42. Chromium end-to-end regression (`tests/e2e/run_v6.py`): see the result line at the end of this file.
- Not done: the real three.js animation loop with the new models in a browser (only static renders and the mocked-renderer e2e), real-speech lip-sync, `npm run build`. All models are still procedural stand-ins on Rocketbox, not artist-made assets; `model.glb` drop-in still works.
- Regenerate: `cd tools/build_standins && python3 textures_v6.py && node build.mjs egyptian_craftsman && node build.mjs egyptian_historian && node verify_glb.mjs`.

## Files
Modified: `tools/build_standins/build.mjs`, `textures_v6.py`, `work/*.webp` (egyptian_craftsman_head/body/cloth, egyptian_historian_cloth, turban, new hair_grey, page_edges, leather_plain, linen), the two `standin.glb`, three `thumbnail.png`.
Added: `tools/build_standins/verify_glb.mjs`, `docs/V6_3_REPORT.md`, new renders in `tests/models/`.

**E2E result (this round):** 35/35 PASS in Chromium; 42/42 node unit tests.
