# V6.8: side hair under the turban (Uncle Abdelrahman / Hassan reference)
- Added `SideHair_*` nodes (under-layer + short strands) on the Head bone: temples, above and behind both ears, back of head.
- Removed the old ragged side hair-card triangles (`m005_opacity` indices only).
- Model comparison: all 107 original nodes present; only change to existing data is that index list. 67 morph targets and joints kept.
- `npm run build` OK, unit tests 42/42. Real speech not tested; thumbnail not regenerated.
- Limits: small mottled patches of the old texture remain at the ear roots in side/rear views.
- If the craftsman is rebuilt with `build.mjs`, run `node add_side_hair.mjs` afterwards.
