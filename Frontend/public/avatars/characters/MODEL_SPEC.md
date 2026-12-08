# Character model specification (the three Egyptian characters)

`model.glb` in each character folder is loaded **automatically** (no code change) as soon as the file exists and starts with the GLB magic.
Until then the app shows `assets/standin.glb` with a visible "temporary stand-in model" warning. A stand-in is **never** an authentic design:
it is the generic Microsoft Rocketbox base (MIT, see `../LICENSE`) with galabeya/dress, headwear and (historian) a book added by `tools/build_standins`.

## Technical (validated by `npm run inspect:glb -- path/to/model.glb`)
- glTF 2.0 binary, one skinned humanoid mesh, metres, Y up, face towards +Z, eyes at about 1.55-1.65 m. Meshopt/quantization and WebP textures are fine.
- Rocketbox-compatible skeleton names (`Head`, `Bip01_Neck`, `Bip01_Spine2`, `Bip01_L/R_UpperArm|Forearm|Hand`, `Bip01_L/R_Eye`).
- All 15 Oculus viseme morph targets (`viseme_sil|PP|FF|TH|DD|kk|CH|SS|nn|RR|aa|E|I|O|U`) and ARKit `jawOpen`, `eyeBlinkLeft/Right`, `browInnerUp`,
  `mouthSmileLeft/Right`, on the face mesh, listed in the mesh `extras.targetNames`. Do not rename them (lip sync is by name).
- PBR materials (baseColor/normal/metallic-roughness), textures <= 2048 px. Optional glTF scene `extras.egyptFrame {height,width,faceY}` sets the framing.
- Head motion uses the bone named `Head`; keep its rest pose upright.

## Egyptian_craftsman (`egyptian_craftsman/model.glb`)
Male, 60-75, real Egyptian (North African) facial structure, aged skin, grey/white hair and moustache, warm expression. Traditional galabeya
(real geometry, cotton weave), taqiyah or turban, artisan details (apron, tool at belt). Friendly/wise/patient.

## Egyptian_craftswoman (`egyptian_craftswoman/model.glb`)
Female, 45-65, natural Egyptian features, warm expression. Traditional dress with hand-embroidered yoke and sleeves (real geometry + embroidery
textures), tarha/headscarf, simple jewellery, optional embroidery frame prop. Caring/practical.

## Egyptian_historian (`egyptian_historian/model.glb`)  -- MALE
Male, 55-70, distinguished educated look, calm expression. Elegant traditional clothing (galabeya with jacket or effendi style, tarboosh optional).
**An old historical book is part of the model** (leather cover, pages, gold details) held with both hands (hands posed on the book, chest height).
The `thumbnail` for each character should be a rendered portrait of the final model (`thumbnail.png` can replace `thumbnail.svg` in `characters.ts`).

## Acceptance
1. `npm run inspect:glb` passes. 2. Looks authentic to an Egyptian reviewer (face, clothing, age): **human review required**.
3. Lip sync / blink / brows look right in a real browser with real Arabic and English audio (docs/MANUAL_TEST_CHECKLIST.md).
