"""Stand-in textures: galabeya / dress cloth, hair colour, skin tone. Face geometry is still the Rocketbox base (NOT an original design)."""
import json, math, sys
import numpy as np
from pathlib import Path
from PIL import Image, ImageFilter
sys.path.insert(0, '/home/claude/build')
import textures as T     # reuse the helpers (skin gain, masks) written for the royal build
HERE = Path(__file__).parent; TEX = Path('/home/claude/tools/tex')
rng = np.random.default_rng(11)
VAR = {
 'egyptian_craftsman':   dict(base='male',   head='m005_head', body='m005_body', skin=(150, 102, 68), cloth=(96, 106, 124), stripe=(150, 158, 172), hair='white'),
 'egyptian_craftswoman': dict(base='female', head='f020_head', body='f020_body', skin=(158, 108, 74), cloth=(58, 30, 52),  stripe=(140, 70, 96),  hair='dark'),
 'egyptian_historian':   dict(base='male',   head='m005_head', body='m005_body', skin=(146, 100, 66), cloth=(226, 214, 186), stripe=(196, 182, 150), hair='grey'),
}
def head(cid, v):
    a = T.load(v['head']); h, w, _ = a.shape; L = T.lum(a); R, G, B = a[..., 0], a[..., 1], a[..., 2]
    zone = T.skin_zone(h, w); red = (R - G) / np.maximum(R, 1e-3)
    hue = (R > G) & (G > B * 0.95) & (red > 0.04) & (red < 0.32)
    ws = T.smoothstep(0.30, 0.44, L) * zone * (red < 0.60)
    lip = T.smoothstep(0.36, 0.46, red) * (L > 0.25) * zone
    ref = a[(ws > 0.9) & hue].mean(axis=0); gain = (np.array(v['skin'], np.float32) / 255) / ref
    out = a * (1 - ws[..., None]) + (a * gain) * ws[..., None]
    out = out * (1 - lip[..., None]) + (a * gain * np.array([0.8, 0.74, 0.76], np.float32)) * lip[..., None]
    dark = zone * (1 - T.smoothstep(0.15, 0.27, L)) * (1 - lip)
    if v['hair'] == 'dark': hairc = a * 0.45
    else:
        k = 3.6 if v["hair"] == "white" else 2.8             # lift dark hair/brow pixels to white / grey, keep their strand detail
        g = np.clip(L * k, 0, 0.92)[..., None]; hairc = np.concatenate([g, g, g * 1.02], axis=2)
    out = out * (1 - dark[..., None]) + hairc * dark[..., None]
    hp = np.zeros((h, w), np.float32); hp[:350, 470:] = 1; hp *= (L > 0.015)        # separate hair-card patches of the atlas
    if v['hair'] != 'dark': out = out * (1 - hp[..., None]) + hairc * hp[..., None]
    yy, xx = np.mgrid[0:h, 0:w]; d = np.hypot(yy - 69, xx - 269)
    ir = (1 - T.smoothstep(20, 24, d)) * T.smoothstep(0.07, 0.14, L) * (1 - T.smoothstep(0.62, 0.8, L))
    out = out * (1 - ir[..., None]) + np.clip(np.array([70, 40, 20], np.float32) / 255 * np.clip(L / 0.30, 0.45, 1.4)[..., None], 0, 1) * ir[..., None]
    T.save_webp(out, str(HERE / f'work/{cid}_head.webp'))
def body(cid, v):
    prep = json.load(open(HERE / f'work/{v["base"]}_prep.json')); a = T.load(v['body']); h, w, _ = a.shape; L = T.lum(a)
    polys = {'linen': [], 'skin': [], 'keep': []}
    for r in prep['prims']:
        for t in r['tris']: polys[t[0]].append(t[1:])
    m = {k: T.poly_mask(w, p, dilate=2 if k != 'keep' else 0) for k, p in polys.items()}
    skinm = m['skin']; cloth = np.clip(m['linen'] - skinm, 0, 1)
    cc = np.array(v['cloth'], np.float32) / 255; sc = np.array(v['stripe'], np.float32) / 255
    cols = np.arange(w)[None, :]; stripes = (np.sin(cols * 2 * math.pi / 22.0) > 0.78).astype(np.float32)
    if cid == 'egyptian_craftsman': base = cc[None, None, :] * (1 - stripes[..., None]) + sc[None, None, :] * stripes[..., None] * 0.9    # striped cotton galabeya
    else: base = cc[None, None, :] * (1 + 0 * stripes[..., None])
    weave = 1 + rng.normal(0, 0.02, (h, 1, 1)) + rng.normal(0, 0.014, (1, w, 1)) + rng.normal(0, 0.012, (h, w, 1))
    shade = (0.9 + 0.1 * np.clip(T.blur_mask(L, 2.0) / 0.22, 0, 1.4))[..., None]
    cloth_fill = base * weave * shade
    tgt = np.array(v['skin'], np.float32) / 255 * 0.92
    skin_fill = tgt[None, None, :] * (1 + rng.normal(0, 0.012, (h, w, 1)))
    R, G, B = a[..., 0], a[..., 1], a[..., 2]; red = (R - G) / np.maximum(R, 1e-3)
    sh = ((R > G) & (G > B * 0.95) & (red > 0.04) & (red < 0.34) & (L > 0.28)).astype(np.float32)
    ref = a[sh > 0.5].mean(axis=0) if (sh > 0.5).any() else np.array([0.9, 0.72, 0.6], np.float32)
    out = a * (1 - sh[..., None]) + (a * (tgt / 0.92 / ref)) * sh[..., None]
    out = out * (1 - cloth[..., None]) + cloth_fill * cloth[..., None]
    out = out * (1 - skinm[..., None]) + skin_fill * skinm[..., None]
    keep = m['keep'][..., None]; kept = np.where(sh[..., None] > 0.5, a * (tgt / 0.92 / ref), cloth_fill); out = out * (1 - keep) + kept * keep
    T.save_webp(out, str(HERE / f'work/{cid}_body.webp'))
for cid, v in VAR.items(): head(cid, v); body(cid, v); print('textures', cid)

# galabeya stripe tile for the garment shell
from PIL import Image as _I
for cid, v in VAR.items():
    cc = np.array(v['cloth'], np.float32); sc = np.array(v['stripe'], np.float32)
    tile = np.tile(cc, (64, 64, 1)); 
    if cid == 'egyptian_craftsman': tile[:, 28:36] = sc
    tile = tile * (1 + rng.normal(0, 0.03, (64, 64, 1)))
    _I.fromarray(np.clip(tile, 0, 255).astype(np.uint8)).save(HERE / f'work/{cid}_cloth.webp', 'WEBP', quality=92)
