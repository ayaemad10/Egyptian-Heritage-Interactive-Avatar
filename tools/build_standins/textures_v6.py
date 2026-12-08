"""V6 texture pass for the two redesigned characters. Starts ALWAYS from work/orig/*.webp (the previous stand-in textures), so it can be re-run.
Self-contained (numpy + Pillow only; the old helper module used by textures.py is not part of this repository).
 - egyptian_craftsman: aged face (forehead lines, crow's feet, eye bags, nasolabial folds, liver spots), white moustache and stubble painted into the face atlas.
 - egyptian_historian: dark hair and brows (undoing the old grey), navy academic jacket (undoing the old cream), plain navy cloth tile.
The face atlas is stored upside-down (chin at the top, forehead at the bottom): eyes y~740, nostrils y~662, mouth y~608, centre x~512."""
import numpy as np
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter

HERE = Path(__file__).parent; W = HERE / "work"; O = W / "orig"
rng = np.random.default_rng(6)
load = lambda n: np.asarray(Image.open(O / f"{n}.webp").convert("RGB"), np.float32) / 255
def save(a, n): Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8)).save(W / f"{n}.webp", "WEBP", quality=92)
def blur(m, r): return np.asarray(Image.fromarray((m * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(r)), np.float32) / 255
def layer(draw_fn, r=1.2):
    im = Image.new("L", (1024, 1024), 0); d = ImageDraw.Draw(im); draw_fn(d); return blur(np.asarray(im, np.float32) / 255, r)
def over(img, mask, color, k=1.0): return img * (1 - mask[..., None] * k) + np.array(color, np.float32) * (mask[..., None] * k)

def craftsman_head():
    a = load("egyptian_craftsman_head")
    face = np.zeros((1024, 1024), np.float32); face[440:900, 330:700] = 1; face = blur(face, 18)          # face area of the atlas (hair patches excluded below)
    sat = (a.max(2) - a.min(2)) / np.maximum(a.max(2), 1e-3); skin = (sat > 0.22).astype(np.float32); skin = blur(skin, 2) * face
    def lines(d):
        for k, y in enumerate((796, 818, 840, 862, 884)):                                                 # forehead (five deep lines)
            d.line([(392, y + 4 * k), (455, y - 8), (512, y - 13), (570, y - 8), (632, y + 4 * k)], fill=255, width=4)
        for sx in (-1, 1):
            d.line([(512 + sx * 128, 650), (512 + sx * 116, 610)], fill=255, width=3)                       # short cheek fold
        for sx in (-1, 1):
            cx = 512 + sx * 112
            for k in range(5):                                                                            # crow's feet at the outer eye corners
                d.line([(cx + sx * 52, 742 + (k - 2) * 9), (cx + sx * (88 + 6 * k), 742 + (k - 2) * 22)], fill=255, width=3)
            d.arc([cx - 46, 700, cx + 42, 732], 195, 345, fill=255, width=2)   # soft eye bag
            d.line([(512 + sx * 46, 668), (512 + sx * 72, 640), (512 + sx * 84, 604)], fill=255, width=4)  # nasolabial fold
            d.line([(512 + sx * 36, 574), (512 + sx * 46, 546)], fill=255, width=3)                       # marionette line
    wr = layer(lines, 1.6) * skin
    out = over(a, wr, (0.24, 0.12, 0.07), 0.92)
    # V6.6: clean skin (no hair) around the ears and neck: UV triangles exported by build.mjs (cutHair) are painted with the face's own skin tone
    import json, os
    tp = W / "egyptian_craftsman_hairskin_tris.json"
    skinmask = np.zeros((1024, 1024), np.float32)
    if tp.exists():
        im_m = Image.new("L", (1024, 1024), 0); dm = ImageDraw.Draw(im_m)
        for tri in json.load(open(tp)):
            dm.polygon([(tri[0] * 1024, tri[1] * 1024), (tri[2] * 1024, tri[3] * 1024), (tri[4] * 1024, tri[5] * 1024)], fill=255)
        skinmask = blur(np.asarray(im_m, np.float32) / 255, 1.5)
        cheek = a[650:720, 400:440].reshape(-1, 3); sk = np.median(cheek, axis=0)
        nz = blur(rng.random((1024, 1024)).astype(np.float32), 3.0)[..., None]
        skin_fill = np.clip(sk[None, None, :] * (0.92 + 0.16 * nz), 0, 1)
        out = out * (1 - skinmask[..., None]) + skin_fill * skinmask[..., None]
    # silver-grey hair everywhere (side hair patches and the fringe at the bottom of the face area): keeps the strand detail, removes the brown
    yy, xx = np.mgrid[0:1024, 0:1024]; hz = ((((xx < 335) | (xx > 690)) & (yy > 565)) | (yy > 880) | ((((xx >= 335) & (xx < 405)) | ((xx > 620) & (xx <= 690))) & (yy > 640) & (yy < 880) & (out.mean(2) < 0.32))) & ~((xx - 245) ** 2 + (yy - 650) ** 2 < 58 ** 2) & ~((xx - 785) ** 2 + (yy - 650) ** 2 < 58 ** 2)
    sat_o = (out.max(2) - out.min(2)) / np.maximum(out.max(2), 1e-3); Lo = out.mean(2); hairpix = (sat_o < 0.34) | (Lo < 0.40)
    hzm = blur((hz & hairpix).astype(np.float32), 1.2) * (out.mean(2) > 0.004) * (1 - np.clip(skinmask * 1.5, 0, 1))
    Lh = out.mean(2, keepdims=True); streak = blur(rng.random((256, 1024)).astype(np.float32), 0.6); streak = np.asarray(Image.fromarray((streak * 255).astype(np.uint8)).resize((1024, 1024)), np.float32) / 255   # V6.7: fine strand streaks
    silver = np.clip(Lh * 0.9 + 0.24 + (streak[..., None] - 0.5) * 0.55, 0.2, 0.8) * np.array([1.0, 0.985, 0.955], np.float32)
    out = out * (1 - hzm[..., None]) + silver * hzm[..., None]
    # grey / white eyebrows (the brows sit just below the eyes in the upside-down atlas)
    br = np.zeros((1024, 1024), np.float32); br[752:800, 395:490] = 1; br[752:800, 535:630] = 1; br = blur(br, 9)
    Lb = out.mean(2); darkb = br * (Lb < 0.34); g = (0.34 + 0.6 * Lb)[..., None]
    out = out * (1 - darkb[..., None]) + np.concatenate([g, g * 0.99, g * 0.97], 2) * darkb[..., None]
    # hollows read as shadow: sunken cheeks, eye sockets, temples (the 3D mesh is also hollowed by a few millimetres)
    hol = np.zeros((1024, 1024), np.float32)
    for cx, cy, rx, ry, k in ((418, 680, 38, 46, 0.18), (606, 680, 38, 46, 0.18), (445, 735, 34, 16, 0.16), (579, 735, 34, 16, 0.16), (370, 780, 26, 40, 0.10), (654, 780, 26, 40, 0.10)):
        hol += k * np.exp(-(((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2))
    out = out * (1 - np.clip(hol, 0, 0.3)[..., None] * skin[..., None])
    # age spots
    spots = np.zeros((1024, 1024), np.float32)
    for _ in range(26):
        x, y = rng.integers(400, 630), rng.integers(470, 900); spots[max(0, y - 3):y + 3, max(0, x - 3):x + 3] = rng.uniform(0.3, 0.7)
    out = over(out, blur(spots, 2.2) * skin, (0.36, 0.22, 0.14), 0.45)
    # V6.7: the moustache is modelled geometry; only a soft shadow of roots stays in the skin so nothing reads as a second piece
    m = layer(lambda d: d.polygon([(512, 636), (470, 630), (452, 616), (466, 612), (512, 620), (558, 612), (572, 616), (554, 630)], fill=255), 5.0)
    out = over(out, m, (0.40, 0.30, 0.25), 0.35)
    save(out, "egyptian_craftsman_head")

def historian_head():
    a = load("egyptian_historian_head")
    L = a.mean(2); mx = a.max(2); mn = a.min(2); sat = (mx - mn) / np.maximum(mx, 1e-3)
    hair = ((sat < 0.12) & (L < 0.72) & (L > 0.0)).astype(np.float32)          # the old grey hair / brows (skin, iris, lips are all more saturated)
    hair = blur(hair, 0.6)
    g = np.clip(L / 2.8, 0, 1)[..., None]                                       # undo the old lift (k = 2.8): the original dark strand detail returns
    dark = np.concatenate([g * 1.0, g * 0.9, g * 0.82], 2) * 1.1
    out = a * (1 - hair[..., None]) + dark * hair[..., None]
    save(out, "egyptian_historian_head")

def historian_body():
    a = load("egyptian_historian_body")
    L = a.mean(2); mx = a.max(2); mn = a.min(2); sat = (mx - mn) / np.maximum(mx, 1e-3)
    cloth = ((L > 0.5) & (sat < 0.27)).astype(np.float32); cloth = blur(cloth, 0.7)
    cream = np.array([226, 214, 186], np.float32) / 255; navy = np.array([30, 40, 66], np.float32) / 255
    out = a * (1 - cloth[..., None]) + np.clip(a / cream * navy, 0, 1) * cloth[..., None]
    save(out, "egyptian_historian_body")

def historian_cloth():
    tile = np.tile(np.array([30, 40, 66], np.float32), (64, 64, 1)); tile *= 1 + rng.normal(0, 0.035, (64, 64, 1))
    tile[:, ::8] *= 1.06                                                         # fine twill
    Image.fromarray(np.clip(tile, 0, 255).astype(np.uint8)).save(W / "egyptian_historian_cloth.webp", "WEBP", quality=92)

def turban():
    # worn cream cotton: wide soft folds, gentle shading, almost no weave (a weave read as straw)
    h, w = 256, 256; yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    warp = 0.5 * np.sin(xx / w * 2 * np.pi * 2 + yy / h * 4) + 0.25 * np.sin(yy / h * 2 * np.pi * 3 + 1)
    band = np.sin((xx / w * 2 + yy / h * 1.5 + warp * 0.35) * 2 * np.pi); fold = 0.5 + 0.5 * band
    crease = np.exp(-((np.abs(band) - 0.9) / 0.08) ** 2)
    shade = 0.80 + 0.2 * fold ** 0.9 - 0.10 * crease
    fine = blur(rng.random((h, w)).astype(np.float32), 1.0); fine = 1 + (fine - 0.5) * 0.08
    base = np.array([0.93, 0.88, 0.77], np.float32)
    img = np.clip(base[None, None, :] * (shade * fine)[..., None], 0, 1)
    Image.fromarray((img * 255).astype(np.uint8)).save(W / "turban.webp", "WEBP", quality=92)

def recolor(img, mask, target):
    """Colour transfer that keeps the weave/stripe detail: pixel / median(masked) * target."""
    ref = np.median(img[mask > 0.5], axis=0)
    return np.clip(img / np.maximum(ref, 1e-3) * np.array(target, np.float32), 0, 1)

def craftsman_cloth():
    a = load("egyptian_craftsman_body"); mx = a.max(2); mn = a.min(2); sat = (mx - mn) / np.maximum(mx, 1e-3)
    m = blur(((sat < 0.36) & (a.mean(2) > 0.08)).astype(np.float32), 0.7)
    rc = recolor(a, m, np.array([84, 92, 114], np.float32) / 255)
    mean = rc[m > 0.5].mean(0); rc = mean + (rc - mean) * 0.30                                             # keep a hint of the old stripe as linen slub, no loud stripes
    slub = 1 + rng.normal(0, 0.03, (1024, 1)) * np.ones((1, 1024)) + rng.normal(0, 0.02, (1024, 1024))
    rc = np.clip(rc * slub[..., None], 0, 1)
    out = a * (1 - m[..., None]) + rc * m[..., None]
    save(out, "egyptian_craftsman_body")
    tile = np.tile(np.array([84, 92, 114], np.float32), (64, 64, 1)); tile *= 1 + rng.normal(0, 0.035, (64, 64, 1)); tile[::7] *= 1.05
    Image.fromarray(np.clip(tile, 0, 255).astype(np.uint8)).save(W / "egyptian_craftsman_cloth.webp", "WEBP", quality=92)

def taqiyah():
    # white cotton crochet cap: staggered rows of small open stitches
    h, w = 128, 128; yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    cell = 8.0; row = np.floor(yy / cell); xs = (xx + (row % 2) * cell / 2) % cell; ys = yy % cell
    d = np.hypot(xs - cell / 2, ys - cell / 2); stitch = np.clip(1 - d / 3.6, 0, 1)
    shade = 0.80 + 0.16 * stitch - 0.06 * (d > 3.6) + rng.normal(0, 0.012, (h, w))
    img = np.clip(np.array([0.94, 0.92, 0.85], np.float32)[None, None, :] * shade[..., None], 0, 1)
    Image.fromarray((img * 255).astype(np.uint8)).save(W / "taqiyah.webp", "WEBP", quality=92)

def craftswoman_cloth():
    # controlled recolour of HER existing textures: cotton headscarf (border embroidery kept), earthy olive dress; face texture untouched
    s = np.asarray(Image.open(O / "scarf.webp").convert("RGB"), np.float32) / 255; h = s.shape[0]
    m = np.zeros(s.shape[:2], np.float32); m[: int(h * 0.74)] = 1
    sc = recolor(s, m, np.array([226, 212, 182], np.float32) / 255); out = s.copy(); out[: int(h * 0.74)] = sc[: int(h * 0.74)]
    Image.fromarray((np.clip(out, 0, 1) * 255).astype(np.uint8)).save(W / "scarf.webp", "WEBP", quality=92)
    a = load("egyptian_craftswoman_body"); R, B = a[..., 0], a[..., 2]
    m = blur(((B > 0.65 * R) & (a.mean(2) > 0.04)).astype(np.float32), 0.7)
    out = a * (1 - m[..., None]) + recolor(a, m, np.array([88, 82, 52], np.float32) / 255) * m[..., None]
    save(out, "egyptian_craftswoman_body")
    tile = np.tile(np.array([88, 82, 52], np.float32), (64, 64, 1)) * (1 + rng.normal(0, 0.03, (64, 64, 1)))
    Image.fromarray(np.clip(tile, 0, 255).astype(np.uint8)).save(W / "egyptian_craftswoman_cloth.webp", "WEBP", quality=92)

def embroidery():
    # woven tape: natural linen ground, terracotta / indigo / ochre geometric cross-stitch repeat
    w, h = 128, 32; img = np.zeros((h, w, 3), np.float32); img[:] = np.array([196, 176, 140]) / 255
    ter, ind, och = np.array([160, 66, 44]) / 255, np.array([40, 52, 88]) / 255, np.array([198, 150, 62]) / 255
    img[2:4] = ind; img[h - 4:h - 2] = ind
    for x0 in range(0, w, 16):
        for k in range(6):
            for (dx, dy, c) in ((k, 13 - k, ter), (k, 13 + k, ter), (15 - k, 13 - k, ter), (15 - k, 13 + k, ter)):
                if 0 <= x0 + dx < w and 0 <= dy + 2 < h: img[dy + 2 - 2 + 2, x0 + dx] = c
        img[14:18, x0 + 6:x0 + 10] = och; img[6:8, x0 + 7:x0 + 9] = och; img[24:26, x0 + 7:x0 + 9] = och
    img *= 1 + rng.normal(0, 0.02, (h, w, 1))
    Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8)).resize((512, 128), Image.NEAREST).save(W / "embroidery.webp", "WEBP", quality=92)

def hair_grey():
    h, w = 128, 128; x = np.arange(w)[None, :]; y = np.arange(h)[:, None]
    strands = np.zeros((h, w), np.float32)
    for _ in range(260):
        cx = rng.integers(0, w); L = rng.integers(40, 128); y0 = rng.integers(0, h)
        for k in range(L): strands[(y0 + k) % h, int(cx + 2 * np.sin(k / 9 + cx)) % w] = rng.uniform(0.55, 1.0)
    s = blur(strands, 0.7) * 1.8
    base = np.clip(0.36 + 0.38 * s + rng.normal(0, 0.03, (h, w)), 0.2, 0.85)
    Image.fromarray((np.stack([base, base, base * 1.02], 2).clip(0, 1) * 255).astype(np.uint8)).save(W / "hair_grey.webp", "WEBP", quality=90)

def page_edges():
    h, w = 64, 16; img = np.zeros((h, w, 3), np.float32); base = np.array([0.93, 0.89, 0.77], np.float32)
    for j in range(h): img[j, :] = base * (0.80 + 0.2 * (j % 3 == 0) + rng.normal(0, 0.02))
    Image.fromarray((img.clip(0, 1) * 255).astype(np.uint8)).resize((64, 256), Image.NEAREST).save(W / "page_edges.webp", "WEBP", quality=90)

def leather_plain():
    n = blur(rng.random((256, 256)).astype(np.float32), 1.0); n2 = blur(rng.random((256, 256)).astype(np.float32), 6.0)
    base = np.array([116, 64, 38], np.float32) / 255 * (0.82 + 0.3 * n[..., None] * 0.5 + 0.25 * (n2[..., None] - 0.5))
    Image.fromarray((base.clip(0, 1) * 255).astype(np.uint8)).save(W / "leather_plain.webp", "WEBP", quality=90)

def historian_cloth2():
    # navy wool twill (herringbone) for the blazer
    h = w = 64; yy, xx = np.mgrid[0:h, 0:w]
    zig = ((xx // 4 + (yy // 4) * 0) % 2 == 0) ^ ((yy // 8) % 2 == 0)
    tile = np.array([30, 40, 68], np.float32)[None, None, :] * (0.93 + 0.09 * zig[..., None]) * (1 + rng.normal(0, 0.02, (h, w, 1)))
    Image.fromarray(np.clip(tile, 0, 255).astype(np.uint8)).save(W / "egyptian_historian_cloth.webp", "WEBP", quality=92)

def linen():
    tile = np.tile(np.array([226, 222, 206], np.float32), (64, 64, 1)) * (1 + rng.normal(0, 0.03, (64, 64, 1))); tile[::5] *= 0.97
    Image.fromarray(np.clip(tile, 0, 255).astype(np.uint8)).save(W / "linen.webp", "WEBP", quality=92)

def _strands_png(name, size, n, kind):
    """RGBA hair texture (alpha = strand coverage, alphaMode MASK). Strands are drawn in tapering CLUMPS (6-12 strands converging toward a tip) so the beard flows in natural locks."""
    S = 2; w, h = size[0] * S, size[1] * S
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    def strand(x0, y0, L, sway, curl, col, wd):
        pts = []
        for k in range(18):
            t = k / 17; pts.append((x0 + sway * t * t + curl * np.sin(t * 5.5 + x0 * 0.05), y0 + t * L))
        d.line(pts, fill=col, width=wd)
    for _ in range(n):
        g = rng.uniform(0.32, 0.62); col = (int(255 * g), int(255 * g * 0.985), int(255 * g * 0.96), 255)
        if kind == "stache":
            y0 = rng.uniform(0.05, 0.4) * h; x0 = w / 2 + rng.normal(0, 4 * S); side = 1 if rng.random() < 0.5 else -1
            L = rng.uniform(0.25, 0.5) * w; pts = []
            for k in range(14):
                t = k / 13; pts.append((x0 + side * (0.04 * w + t * L), y0 + 0.30 * h * t * t + 2 * np.sin(t * 6 + x0)))
            d.line(pts, fill=col, width=int(rng.integers(2, 4)))
            continue
        x0 = rng.uniform(0, w); top = rng.uniform(-0.04, 0.10) * h; L = rng.uniform(0.5, 1.0) * h
        sway = rng.uniform(-0.03, 0.03) * w; curl = rng.uniform(1.5, 5.0) * S
        for _ in range(int(rng.integers(6, 12))):               # one clump: strands start spread out and converge toward the clump tip
            off = rng.normal(0, 5 * S); gg = np.clip(g + rng.normal(0, 0.06), 0.3, 0.8); c2 = (int(255 * gg), int(255 * gg * 0.985), int(255 * gg * 0.96), 255)
            pts = []
            for k in range(18):
                t = k / 17; pts.append((x0 + off * (1 - 0.85 * t) + sway * t * t + curl * np.sin(t * 5.5 + x0 * 0.05), top + t * L * rng.uniform(0.9, 1.0)))
            d.line(pts, fill=c2, width=int(rng.integers(1, 3)) * S // 2 + 1)
    im = im.resize(size, Image.LANCZOS)
    a = np.asarray(im).copy()
    yy = np.arange(size[1])[:, None] / size[1]
    if kind == "beard": a[..., 3] = (a[..., 3] * np.clip((yy - 0.0) / 0.10, 0, 1)).astype(np.uint8)
    a[..., 3] = np.where(a[..., 3] > 100, 255, 0).astype(np.uint8)
    Image.fromarray(a).save(W / f"{name}.png")

def hairs():
    _strands_png("beard_strands", (1024, 1024), 520, "beard"); _strands_png("hair_strands", (512, 512), 300, "hair"); _strands_png("stache_strands", (256, 128), 380, "stache")

def craftsman_hair_cards():
    # the hair cards (and lashes) live in the separate alpha material m005_opacity: recolour them to natural silver, keep alpha and strand detail
    a = np.asarray(Image.open(O / "m005_opacity.webp").convert("RGBA"), np.float32) / 255
    L = a[..., :3].mean(2, keepdims=True); s = np.clip(0.30 + 1.7 * L, 0, 0.82)
    rgb = s * np.array([1.0, 0.99, 0.97], np.float32)
    Image.fromarray((np.dstack([np.clip(rgb, 0, 1), a[..., 3:4]]) * 255).astype(np.uint8), "RGBA").save(W / "egyptian_craftsman_opacity.webp", "WEBP", quality=92)

def leather_cover():
    # tooled brown leather with a double gilt frame and corner dots: the visible inner margin of the cover board (u,v = 0..1 over the whole board)
    n = blur(rng.random((256, 256)).astype(np.float32), 1.0); n2 = blur(rng.random((256, 256)).astype(np.float32), 6.0)
    base = np.array([116, 64, 38], np.float32) / 255 * (0.82 + 0.15 * n[..., None] + 0.25 * (n2[..., None] - 0.5))
    img = Image.fromarray((base.clip(0, 1) * 255).astype(np.uint8)); d = ImageDraw.Draw(img); gold = (205, 160, 70)
    d.rectangle([14, 12, 241, 243], outline=gold, width=2); d.rectangle([20, 18, 235, 237], outline=gold, width=1)
    for (x, y) in ((14, 12), (241, 12), (14, 243), (241, 243)): d.ellipse([x - 4, y - 4, x + 4, y + 4], fill=gold)
    img.save(W / "leather_cover.webp", "WEBP", quality=92)

def pages():
    # open-book spread: ivory paper with ruled script-like lines, a header ornament and a page number (drawn, not real text)
    im = Image.new("RGB", (512, 512), (236, 226, 196)); d = ImageDraw.Draw(im)
    for half, x0 in ((0, 24), (1, 280)):
        d.rectangle([x0 - 8, 20, x0 + 208, 492], outline=(214, 198, 160), width=2)
        d.line([(x0 + 30, 62), (x0 + 170, 62)], fill=(150, 104, 40), width=3); d.ellipse([x0 + 90, 50, x0 + 110, 70], outline=(150, 104, 40), width=2)
        for i in range(17):
            y = 92 + i * 22; ln = 150 + int(rng.integers(-18, 8)) if i not in (6, 12) else 90
            d.line([(x0 + 24, y), (x0 + 24 + ln, y)], fill=(70, 52, 38), width=3)
        d.text((x0 + 98, 470), str(12 + half), fill=(110, 90, 60))
    im = im.filter(ImageFilter.GaussianBlur(0.5)); im.save(W / "book_pages.webp", "WEBP", quality=92)

if __name__ == "__main__":
    craftsman_head(); historian_head(); historian_body(); historian_cloth(); pages(); turban(); craftsman_cloth(); taqiyah(); craftswoman_cloth(); embroidery(); hair_grey(); hairs(); craftsman_hair_cards(); page_edges(); historian_cloth2(); leather_plain(); leather_cover(); linen(); print("v6 textures written")
