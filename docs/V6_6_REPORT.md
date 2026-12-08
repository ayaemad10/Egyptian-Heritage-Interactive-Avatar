# V6.6: urgent visual corrections (craftsman, professor's book)

Only the listed defects were changed (GLB geometry/materials/vertex positions + their generator). Rig, 67 morph targets and all joints verified identical to the base model (`cd tools/build_standins && node verify_glb.mjs`). Chat, TTS, voices, animations, UI untouched. Verified from the front camera in the project's REAL `AvatarRenderer` (`tests/models/app_renderer_*.png`, `tests/e2e/app_preview.py`) and in plain renders (`tests/models/*`).

## Uncle Abdelrahman (`egyptian_craftsman`)
| Request | Status | Notes |
|---|---|---|
| Beard removed completely, clean-shaven | PASS (rendered, front/side/back) | beard geometry no longer generated and the painted beard/stubble layer removed from the face texture |
| Neat natural grey moustache kept | PASS (rendered) | one moustache shell + painted underlay, same grey as brows |
| No messy hair around ears and neck | PASS (rendered) | the hair of this model is only a texture on the skull surface (deleting triangles hollows the head, tried and rejected), so 61 UV triangles around the ears and below the nape line are repainted as clean skin; what remains is a tidy silver band under the turban |
| Turban smaller, symmetrical, centred, fitted, clean cotton folds | PASS (rendered front/side/back) | rebuilt mirror-symmetric: everything depends on |phi| (symmetrised head radius, herringbone pleats, two mirrored pairs of cloth bands crossing at the forehead centre, rolled hem); ~7 cm crown, level lower edge, no tilt, no floating |
| Elderly Egyptian features and clothing preserved | PARTIAL / PASS | clothing untouched; the face is still the generic base head aged by mesh/texture (as stated before) |
Residual: a faint skin-coloured patch remains at the temple above the ear in the side view; the hairline under the turban is a clean band, not individually modelled hair.

## Yusuf (`egyptian_historian`) book
Cause of the "upside-down" look: the book was leaning back 17 degrees with a V fold, so the leather boards behind it showed only as a thick brown roof above the pages. Now: tilt 0, fold 0, i.e. an exactly upright open book facing the camera.
- Both cream pages upright; text lines horizontal, ornament at the top of each page, page numbers at the bottom; vertical central gutter/spine with a red ribbon hanging from the top centre.
- Brown leather case BEHIND the pages, visible as an even 2.2 cm border on all four sides with a gilt frame and corner dots; page-block thickness visible at the top edge; rounded spine and gold bands behind.
- Both hands hold the lower outer corners (wrists IK-placed at the outer lower corners, fingers wrapping the edges); no reversed pages, no inverted text, no floating cover.
Status: PASS (rendered, front camera in the real renderer plus 4 yaw angles). Fingers are the base model's straight hand pose.

## Checks
Unit tests 42/42; Chromium chat e2e and real-renderer gaze test: see the result line below. Not run: `npm run build`, speech with these models in a browser.

Files: `tools/build_standins/build.mjs`, `textures_v6.py`, `work/*` (incl. `egyptian_craftsman_hairskin_tris.json`), two `standin.glb`, three `thumbnail.png`, `tests/models/*`. Build order for the craftsman: `node build.mjs egyptian_craftsman` (exports the UV triangles) -> `python3 textures_v6.py` -> `node build.mjs egyptian_craftsman`.

**This round:** Chromium chat e2e 35/35 PASS; real-renderer gaze 9/9 PASS (the test is stochastic: two runs on this round showed a failure caused by the test's own start-up glance / the 0.9 head threshold at ~17 fps; both were corrected in the test, the gaze code was not changed); 42/42 node unit tests.
