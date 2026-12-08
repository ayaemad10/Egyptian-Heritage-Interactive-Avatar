# V6.2: character identity and design correction

Evidence: `tests/models/` (renders of the actual GLBs, three.js in headless Chromium via `tools/render`) and `tests/e2e/shots/` (selector cards). Every visual status below comes from looking at those renders. Not a substitute for a human art review.

## Names (display only; ids, voice profiles and API untouched)
| id | Arabic | English | Subtitle ar / en |
|---|---|---|---|
| `egyptian_craftsman` | عم عبد الرحمن | Uncle Abdelrahman | الحرفي المصري الأصيل / The Traditional Egyptian Craftsman |
| `egyptian_craftswoman` | الحاجة فاطمة | Hajja Fatma | الحرفية المصرية / The Egyptian Craftswoman |
| `egyptian_historian` | يوسف | Youssef | الباحث الجامعي في التراث المصري / Egyptian Heritage Researcher |
Single source: `frontend/src/data/characters.ts` (`name`, new `title`). Cards, avatar label, message "presented by", diagnostics all read it. Unit test pins names, subtitles, ids and voice-profile keys (`CRAFTSMAN_AR`, ...).

## Requirement status
| Requirement | Status | Notes |
|---|---|---|
| New names/subtitles consistent, AR + EN | **PASS** | e2e checks card text in both languages (35/35 e2e pass) |
| Cards: consistent size, clear selected state, RTL, responsive | **PASS** | `v6_cards_en.png`, `v6_cards_ar_selected_A.png`; equal heights and portrait sizes asserted; 1-column below 860 px. Portraits are renders of the real models |
| Voice mapping, selection, history, TTS routing unchanged | **PASS** (routing, synthetic audio) | same e2e as before still passes. Real voices still unverified (see V6_REPORT.md) |
| عم عبد الرحمن: no chef hat / fisherman look, small fitted taqiyah | **PASS (rendered)** | `craftsman_headwear_*_closeup.png`: low knitted dome cap hugging the skull with a finished rim. The earlier large turban was removed |
| عم عبد الرحمن: earthy galabeya (natural cotton stripes) + brown wool waistcoat, grey moustache, grey hair, wrinkles | **PASS (rendered)** | brown vest over beige striped galabeya |
| عم عبد الرحمن: authentic Egyptian elderly face | **PARTIAL** | geometry is the generic stand-in head (aged/greyed by texture only). Needs an artist model |
| الحاجة فاطمة: identity preserved, stronger rural identity | **PARTIAL** | face texture and mesh untouched; scarf recoloured to natural cotton (her original woven border kept), dress to muted olive, gold collar replaced by a plain cord, a narrow geometric embroidery band added. Her GLB therefore differs from the earlier one by design. The yoke band is a flat strip, not true stitching |
| يوسف: young academic, no red suit, glasses, navy jacket | **PASS (rendered)** | |
| يوسف: book open, correct orientation, upright text, spine centred, back cover not the main surface, two-handed grip, face unobstructed | **PASS (rendered)** | `youssef_open_book_closeup_front/three_quarter.png`. The book is tilted back about 46 degrees: pages face up toward his eyes and are also visible to the viewer. Both hands hold the lower edge |
| يوسف: stable during speaking | **PARTIAL** | the book is attached to the spine bone, so jaw/blink/viseme animation cannot move it (verified: mouth-open renders). Not verified with the real three.js animation loop in a browser |
| Natural gestures, head turn toward the book | **BLOCKED / not implemented** | the renderer only animates blink, head sway/nod, brows, smile. His eyes look forward, not down at the book |
| Same quality level, no cartoon/placeholder mix | **PARTIAL** | all three are the same Rocketbox-based stand-ins with procedural props (the UI still labels them "Temporary stand-in model"). Hands/anatomy come from Rocketbox |
| Build / typecheck | **BLOCKED** | no network; stubbed `tsc` shows no errors in project code (only test files lacking @types/node and stub artefacts); real `npm run build` not run |
| Regression | **PASS** | 42/42 node tests; 35/35 Chromium e2e (chat first, selector, gapless chunks, stop/switch/replay, failure path, RTL/LTR) |

## Files
Modified: `frontend/src/data/characters.ts` (+test), `components/character/CharacterSwitcher.tsx` (cards), `styles.css`, the three `standin.glb`, three `thumbnail.png` (re-rendered), `tools/build_standins/build.mjs` + `textures_v6.py` + `work/*.webp` (taqiyah, vest, embroidery, book pose, recolours; originals in `work/orig/`), `tools/render/harness.js`, `tests/e2e/run_v6.py`.
Added: `tests/models/*` (front, three-quarter, face closed / mouth open per character, headwear and open-book close-ups), `tests/e2e/shots/v6_cards_*.png`, `docs/V6_2_REPORT.md`.
Regenerate models: `cd tools/build_standins && python3 textures_v6.py && node build.mjs <id>`.
