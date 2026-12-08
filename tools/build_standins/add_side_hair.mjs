// V6.8: fills the bare areas under the turban (temples, above and behind the ears) of Uncle Abdelrahman. HAIR ONLY: appends SideHair_* nodes to the Head bone
// and drops the old ragged side hair-card triangles (they rendered as dark, see-through patches). No vertex, morph target, joint or other material is edited. Run once after build.mjs egyptian_craftsman (re-running replaces them).
import { io, mul, apply } from './lib.mjs';
import { EXTMeshoptCompression } from '@gltf-transform/extensions';
import { MeshoptEncoder } from 'meshoptimizer';
import zlib from 'zlib';
await MeshoptEncoder.ready; io.registerDependencies({ 'meshopt.encoder': MeshoptEncoder });
const FILE = new URL('../../frontend/public/avatars/characters/egyptian_craftsman/assets/standin.glb', import.meta.url).pathname;
const doc = await io.read(FILE), root = doc.getRoot();
for (const n of root.listNodes()) if (n.getName().startsWith('SideHair_')) { n.getMesh()?.dispose(); n.dispose(); }
for (const m of root.listMaterials()) if (m.getName() === 'side_hair_roots') { m.getBaseColorTexture()?.dispose(); m.dispose(); }

const skin = root.listSkins()[0], J = skin.listJoints(), ibm = []; skin.getInverseBindMatrices().getElement(0, ibm); const G = mul(J[0].getWorldMatrix(), ibm);
const mesh = root.listNodes().find((n) => n.getMesh()?.getExtras()?.targetNames).getMesh();
const eyeW = J.find((j) => j.getName() === 'Bip01_LEye').getWorldMatrix(), eyeY = eyeW[13], cz = eyeW[14] - 0.055;
const head = J.find((j) => j.getName() === 'Head');
const tris = [];
for (const p of mesh.listPrimitives().filter((q) => q.getMaterial().getName() === 'm005_head')) {
  const P = p.getAttribute('POSITION'), I = p.getIndices();
  for (let t = 0; t < I.getCount(); t += 3) { const v = [0, 1, 2].map((k) => apply(G, P.getElement(I.getScalar(t + k), []))); if (v.some((q) => q[1] > eyeY - 0.09 && q[1] < eyeY + 0.08)) tris.push(v); }
}
const clamp = (x, a, b) => Math.max(a, Math.min(b, x)), lerp = (a, b, t) => a + (b - a) * t;
const smooth = (a, b, x) => { const t = clamp((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t); };
const curve = (pts, x) => { if (x <= pts[0][0]) return pts[0][1]; for (let i = 1; i < pts.length; i++) if (x <= pts[i][0]) return lerp(pts[i - 1][1], pts[i][1], (x - pts[i - 1][0]) / (pts[i][0] - pts[i - 1][0])); return pts.at(-1)[1]; };

let dropped = 0;
for (const p of mesh.listPrimitives().filter((q) => q.getMaterial().getName() === 'm005_opacity')) {
  const P = p.getAttribute('POSITION'), I = p.getIndices(), keep = [];
  for (let t = 0; t < I.getCount(); t += 3) { const ids = [0, 1, 2].map((k) => I.getScalar(t + k)), v = ids.map((i) => apply(G, P.getElement(i, [])));
    const c = [0, 1, 2].map((k) => (v[0][k] + v[1][k] + v[2][k]) / 3);
    if (Math.abs(c[0]) > 0.052 && c[1] > eyeY - 0.085 && c[1] < eyeY + 0.07 && (c[2] < eyeW[14] - 0.012 || (Math.abs(c[0]) > 0.06 && c[2] < eyeW[14] + 0.012 && c[1] < eyeY + 0.035))) dropped++; else keep.push(...ids); }   // eyelashes sit further forward and nearer the centre
  p.setIndices(doc.createAccessor().setBuffer(root.listBuffers()[0]).setType('SCALAR').setArray(new Uint32Array(keep)));
}
console.log('old side hair-card triangles removed:', dropped);

// head radius table (polar about the skull axis), one per side
const A0 = 44, A1 = 180, NA = 137, D0 = -0.068, D1 = 0.058, ND = 127;
const ray = (phi, y) => { const d = [Math.sin(phi), 0, Math.cos(phi)], o = [0, y, cz]; let best = 0;
  for (const [a, b, c] of tris) { const e1 = [b[0] - a[0], b[1] - a[1], b[2] - a[2]], e2 = [c[0] - a[0], c[1] - a[1], c[2] - a[2]];
    const px = d[1] * e2[2] - d[2] * e2[1], py = d[2] * e2[0] - d[0] * e2[2], pz = d[0] * e2[1] - d[1] * e2[0], det = e1[0] * px + e1[1] * py + e1[2] * pz; if (Math.abs(det) < 1e-12) continue;
    const t = [o[0] - a[0], o[1] - a[1], o[2] - a[2]], u = (t[0] * px + t[1] * py + t[2] * pz) / det; if (u < -1e-5 || u > 1.00001) continue;
    const qx = t[1] * e1[2] - t[2] * e1[1], qy = t[2] * e1[0] - t[0] * e1[2], qz = t[0] * e1[1] - t[1] * e1[0], v = (d[0] * qx + d[1] * qy + d[2] * qz) / det; if (v < -1e-5 || u + v > 1.00001) continue;
    best = Math.max(best, (e2[0] * qx + e2[1] * qy + e2[2] * qz) / det); }
  return best; };
const table = (sd) => { const T = [];
  for (let j = 0; j < ND; j++) { const row = []; for (let i = 0; i < NA; i++) row.push(ray(sd * lerp(A0, A1, i / (NA - 1)) * Math.PI / 180, eyeY + lerp(D0, D1, j / (ND - 1)))); T.push(row); }
  for (let pass = 0; pass < 20; pass++) for (let j = 0; j < ND; j++) for (let i = 0; i < NA; i++) if (!T[j][i]) { const nb = [T[j][i - 1], T[j][i + 1], T[j - 1]?.[i], T[j + 1]?.[i]].filter((x) => x > 0); if (nb.length) T[j][i] = nb.reduce((a, b) => a + b) / nb.length; }
  return (a, dy) => { const fi = clamp((a - A0) / (A1 - A0) * (NA - 1), 0, NA - 1.001), fj = clamp((dy - D0) / (D1 - D0) * (ND - 1), 0, ND - 1.001), i = Math.floor(fi), j = Math.floor(fj);
    return lerp(lerp(T[j][i], T[j][i + 1], fi - i), lerp(T[j + 1][i], T[j + 1][i + 1], fi - i), fj - j); };
};
// where hair grows (a = degrees from the face centre, dy = height above the eyes). Upper edge tucks under the turban; the ear stays free.
const topY = (a) => curve([[50, 0.054], [70, 0.052], [90, 0.046], [110, 0.041], [180, 0.039]], a);
const lowY = (a) => curve([[52, 0.040], [60, 0.018], [68, 0.004], [74, -0.019], [84, -0.020], [90, -0.019], [100, -0.019], [114, -0.026], [124, -0.050], [145, -0.061], [180, -0.066]], a);
const earDist = (R, a, dy) => { const r = R(a, Math.max(dy, 0.02)), z = r * Math.cos(a * Math.PI / 180) + cz; return Math.hypot((z - 0.002) / 0.0165, (dy + 0.040) / 0.027); };
const mask = (R, a, dy) => smooth(50, 62, a + (dy > 0.02 ? 5 : 0)) * smooth(-0.002, 0.006, dy - lowY(a)) * (1 - smooth(topY(a), topY(a) + 0.004, dy)) * ((a > 84 && a < 140) ? smooth(0.9, 1.08, earDist(R, a, dy)) : 1);

let seed = 68; const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
const png = (w, h, rgba) => { const crcT = Array.from({ length: 256 }, (_, n) => { let c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1; return c >>> 0; });
  const chunk = (type, data) => { const body = Buffer.concat([Buffer.from(type), data]); let c = 0xffffffff; for (const b of body) c = crcT[(c ^ b) & 255] ^ (c >>> 8); const out = Buffer.alloc(body.length + 8); out.writeUInt32BE(data.length, 0); body.copy(out, 4); out.writeUInt32BE((c ^ 0xffffffff) >>> 0, body.length + 4); return out; };
  const ih = Buffer.alloc(13); ih.writeUInt32BE(w, 0); ih.writeUInt32BE(h, 4); ih[8] = 8; ih[9] = 6; const raw = Buffer.alloc((w * 4 + 1) * h); for (let y = 0; y < h; y++) rgba.copy(raw, y * (w * 4 + 1) + 1, y * w * 4, (y + 1) * w * 4);
  return Buffer.concat([Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]), chunk('IHDR', ih), chunk('IDAT', zlib.deflateSync(raw)), chunk('IEND', Buffer.alloc(0))]); };

const buf = root.listBuffers()[0], inv = (() => { const m = head.getWorldMatrix(); // rigid transform inverse
  const s2 = m[0] ** 2 + m[1] ** 2 + m[2] ** 2; return (p) => { const d = [p[0] - m[12], p[1] - m[13], p[2] - m[14]]; return [0, 1, 2].map((c) => (m[c * 4] * d[0] + m[c * 4 + 1] * d[1] + m[c * 4 + 2] * d[2]) / s2); }; })();
const add = (name, geo, material) => {
  const pos = new Float32Array(geo.pos.length), nrm = new Float32Array(geo.pos.length);
  for (let i = 0; i < geo.pos.length; i += 3) { const p = [geo.pos[i], geo.pos[i + 1], geo.pos[i + 2]], q = inv(p); pos.set(q, i);
    const n = [p[0], 0.012, p[2] - cz], l = Math.hypot(...n), o = inv([p[0] + n[0] / l * 0.01, p[1] + n[1] / l * 0.01, p[2] + n[2] / l * 0.01]); const d = o.map((v, k) => v - q[k]), dl = Math.hypot(...d); nrm.set(d.map((v) => v / dl), i); }   // normals follow the skull, so the hair is lit like the head
  const acc = (arr, type) => doc.createAccessor().setBuffer(buf).setType(type).setArray(arr);
  const prim = doc.createPrimitive().setMaterial(material).setAttribute('POSITION', acc(pos, 'VEC3')).setAttribute('NORMAL', acc(nrm, 'VEC3')).setAttribute('TEXCOORD_0', acc(new Float32Array(geo.uv), 'VEC2')).setIndices(acc(new Uint32Array(geo.idx), 'SCALAR'));
  head.addChild(doc.createNode(name).setMesh(doc.createMesh(name).addPrimitive(prim)));
};
const greys = [0, 1, 2, 3].map((i) => root.listMaterials().find((m) => m.getName() === `silver_hair_${i}`));

for (const [side, sd] of [['L', 1], ['R', -1]]) {
  const R = table(sd);
  const at = (a, dy, lift) => { const r = R(a, dy) + lift, phi = sd * a * Math.PI / 180; return [r * Math.sin(phi), eyeY + dy, cz + r * Math.cos(phi)]; };
  // 1) rooted under-layer: grey strand texture, ragged alpha edge, so no skin or dark hole shows through
  const W = 640, H = 384, px = Buffer.alloc(W * H * 4), streak = new Float32Array(W * H);
  for (let n = 0; n < 17000; n++) { let x = rnd() * W, y = rnd() * H; const v = rnd() * 2 - 1, L = 6 + rnd() * 12, sl = 0.2 + rnd() * 0.9;
    for (let k = 0; k < L; k++) { const xi = Math.floor(x + k * sl) % W, yi = Math.floor(y + k * 0.75) % H; streak[yi * W + xi] = v; } }
  for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) { const a = lerp(A0, A1, x / (W - 1)), dy = lerp(D1, D0, y / (H - 1)), m = mask(R, a, dy), s = streak[y * W + x];
    const g = clamp(134 + 56 * s + (rnd() - 0.5) * 20, 70, 215), o = (y * W + x) * 4; px[o] = g; px[o + 1] = g * 0.985; px[o + 2] = g * 0.955; px[o + 3] = m + 0.28 * s > 0.62 ? 255 : 0; }
  const tex = doc.createTexture(`side_hair_${side}`).setImage(png(W, H, px)).setMimeType('image/png');
  const base = doc.createMaterial('side_hair_roots').setBaseColorTexture(tex).setAlphaMode('MASK').setAlphaCutoff(0.5).setDoubleSided(true).setMetallicFactor(0).setRoughnessFactor(0.75);
  const shell = { pos: [], uv: [], idx: [] }, NU = 150, NV = 90;
  for (let j = 0; j <= NV; j++) for (let i = 0; i <= NU; i++) { const a = lerp(A0, A1, i / NU), dy = lerp(D1, D0, j / NV); shell.pos.push(...at(a, dy, 0.0006 + 0.0038 * mask(R, a, dy))); shell.uv.push(i / NU, j / NV); }
  for (let j = 0; j < NV; j++) for (let i = 0; i < NU; i++) { const a = j * (NU + 1) + i, b = a + 1, c = a + NU + 1, d = c + 1; if (mask(R, lerp(A0, A1, (i + 0.5) / NU), lerp(D1, D0, (j + 0.5) / NV)) <= 0) continue; if (sd > 0) shell.idx.push(a, c, b, b, c, d); else shell.idx.push(a, b, c, b, d, c); }
  add(`SideHair_Roots_${side}`, shell, base);
  // 2) short groomed strands, combed down and back
  const bins = greys.map(() => ({ pos: [], uv: [], idx: [] })); let count = 0;
  while (count < 7500) {
    const a = lerp(50, 180, rnd()), dy = lerp(D0, D1, rnd()), m = mask(R, a, dy); if (rnd() > m) continue; count++;
    const L = (0.006 + 0.007 * rnd()) * (0.55 + 0.45 * m), back = 0.55 + 0.25 * rnd(), pts = [];
    for (let k = 0; k < 4; k++) { const t = k / 3, r = R(a, dy), aa = a + (L * back * t / r) * 180 / Math.PI, yy = dy - L * 0.75 * t;
      if (aa > 84 && aa < 140 && earDist(R, aa, yy) < 0.95) break; pts.push(at(Math.min(aa, 180), yy, 0.003 + 0.0024 * t * rnd() + 0.0016 * m)); }
    if (pts.length < 2) continue;
    const b = bins[Math.floor(rnd() * 4)], start = b.pos.length / 3;
    pts.forEach((p, k) => { const q = pts[Math.min(pts.length - 1, k + 1)], o = pts[Math.max(0, k - 1)], T = [q[0] - o[0], q[1] - o[1], q[2] - o[2]], N = [p[0], 0, p[2] - cz];
      let S = [T[1] * N[2] - T[2] * N[1], T[2] * N[0] - T[0] * N[2], T[0] * N[1] - T[1] * N[0]]; const l = Math.hypot(...S) || 1, h = 0.00042 * (1 - 0.8 * k / 3) / 2; S = S.map((v) => v / l * h);
      b.pos.push(p[0] + S[0], p[1] + S[1], p[2] + S[2], p[0] - S[0], p[1] - S[1], p[2] - S[2]); b.uv.push(0, k / 3, 1, k / 3); });
    for (let k = 0; k < pts.length - 1; k++) { const i = start + k * 2; b.idx.push(i, i + 1, i + 2, i + 1, i + 3, i + 2); }
  }
  bins.forEach((b, i) => add(`SideHair_Strands_${side}_${i}`, b, greys[i]));
}
for (const e of root.listExtensionsUsed()) if (e.extensionName === 'EXT_meshopt_compression') e.dispose();
doc.createExtension(EXTMeshoptCompression).setRequired(true).setEncoderOptions({ method: EXTMeshoptCompression.EncoderMethod.QUANTIZE });
await io.write(FILE, doc); console.log('side hair added');
