# V6.7: Youssef's book, Uncle Abdelrahman's moustache and hair

## Changes
- Youssef: open book turned so the leather cover faces the user and the pages face him; shallow V, top tilted for reading, gilt cover frame, ankh on the spine, hands repositioned.
- Uncle Abdelrahman: one continuous modelled moustache (replaces the strand card and painted blob), silver strand geometry on the scalp hair, re-toned hair texture and hair cards.
- Thumbnails for these two characters regenerated.

## Checks
- `verify_glb.mjs`: joints and 67 morph targets kept.
- `npm run build` OK; `npm test` 42/42; chat e2e (mock renderer) 35/35.
- Real-renderer gaze test: 8/9 on first run (glance-duration timing), 9/9 on rerun.
- Screenshots in `docs/v6_7_screenshots/` (app shots taken without backend or TTS running).

## Limits
- Moustache follows the head bone, not the lip morphs. Checked with jawOpen only, not every viseme or real speech.
- The head is still the generic stand-in base; hair is improved but not photorealistic.
- Craftsman GLB grew from about 2.6 MB to about 3.9 MB (strand geometry).

## Rebuild
In `tools/build_standins` (needs @gltf-transform/core, @gltf-transform/extensions, meshoptimizer):
`node build.mjs egyptian_craftsman`, then `python3 -c "import textures_v6 as t; t.craftsman_head(); t.craftsman_hair_cards()"`, then build again; `node build.mjs egyptian_historian`.
