// Builds the Egyptian queen / king GLBs from the Rocketbox female / male avatars.
// Everything added here is real geometry (cap, lappets, collar, uraeus, armlets, beard); the original skinned
// mesh, skeleton and all 67 morph targets are left untouched except for the two texture atlases.
import { io, mul, apply } from './lib.mjs';
import { EXTMeshoptCompression } from '@gltf-transform/extensions';
import { MeshoptEncoder } from 'meshoptimizer';
import fs from 'fs';

await MeshoptEncoder.ready;
io.registerDependencies({ 'meshopt.encoder': MeshoptEncoder });

const HERE = new URL('./', import.meta.url).pathname;
const SRC = HERE + '../../frontend/public/avatars';
const BUILD = HERE + 'work';
const only = process.argv[2];

// ------------------------------------------------------------------ small math
const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
const add = (a, b) => [a[0] + b[0], a[1] + b[1], a[2] + b[2]];
const scl = (a, s) => [a[0] * s, a[1] * s, a[2] * s];
const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const len = (a) => Math.hypot(a[0], a[1], a[2]);
const norm = (a) => { const l = len(a) || 1; return [a[0] / l, a[1] / l, a[2] / l]; };
const clamp = (x, a, b) => Math.max(a, Math.min(b, x));
const lerp = (a, b, t) => a + (b - a) * t;
const smooth = (a, b, x) => { const t = clamp((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t); };

function invert(m) {
  const inv = new Array(16);
  inv[0] = m[5] * m[10] * m[15] - m[5] * m[11] * m[14] - m[9] * m[6] * m[15] + m[9] * m[7] * m[14] + m[13] * m[6] * m[11] - m[13] * m[7] * m[10];
  inv[4] = -m[4] * m[10] * m[15] + m[4] * m[11] * m[14] + m[8] * m[6] * m[15] - m[8] * m[7] * m[14] - m[12] * m[6] * m[11] + m[12] * m[7] * m[10];
  inv[8] = m[4] * m[9] * m[15] - m[4] * m[11] * m[13] - m[8] * m[5] * m[15] + m[8] * m[7] * m[13] + m[12] * m[5] * m[11] - m[12] * m[7] * m[9];
  inv[12] = -m[4] * m[9] * m[14] + m[4] * m[10] * m[13] + m[8] * m[5] * m[14] - m[8] * m[6] * m[13] - m[12] * m[5] * m[10] + m[12] * m[6] * m[9];
  inv[1] = -m[1] * m[10] * m[15] + m[1] * m[11] * m[14] + m[9] * m[2] * m[15] - m[9] * m[3] * m[14] - m[13] * m[2] * m[11] + m[13] * m[3] * m[10];
  inv[5] = m[0] * m[10] * m[15] - m[0] * m[11] * m[14] - m[8] * m[2] * m[15] + m[8] * m[3] * m[14] + m[12] * m[2] * m[11] - m[12] * m[3] * m[10];
  inv[9] = -m[0] * m[9] * m[15] + m[0] * m[11] * m[13] + m[8] * m[1] * m[15] - m[8] * m[3] * m[13] - m[12] * m[1] * m[11] + m[12] * m[3] * m[9];
  inv[13] = m[0] * m[9] * m[14] - m[0] * m[10] * m[13] - m[8] * m[1] * m[14] + m[8] * m[2] * m[13] + m[12] * m[1] * m[10] - m[12] * m[2] * m[9];
  inv[2] = m[1] * m[6] * m[15] - m[1] * m[7] * m[14] - m[5] * m[2] * m[15] + m[5] * m[3] * m[14] + m[13] * m[2] * m[7] - m[13] * m[3] * m[6];
  inv[6] = -m[0] * m[6] * m[15] + m[0] * m[7] * m[14] + m[4] * m[2] * m[15] - m[4] * m[3] * m[14] - m[12] * m[2] * m[7] + m[12] * m[3] * m[6];
  inv[10] = m[0] * m[5] * m[15] - m[0] * m[7] * m[13] - m[4] * m[1] * m[15] + m[4] * m[3] * m[13] + m[12] * m[1] * m[7] - m[12] * m[3] * m[5];
  inv[14] = -m[0] * m[5] * m[14] + m[0] * m[6] * m[13] + m[4] * m[1] * m[14] - m[4] * m[2] * m[13] - m[12] * m[1] * m[6] + m[12] * m[2] * m[5];
  inv[3] = -m[1] * m[6] * m[11] + m[1] * m[7] * m[10] + m[5] * m[2] * m[11] - m[5] * m[3] * m[10] - m[9] * m[2] * m[7] + m[9] * m[3] * m[6];
  inv[7] = m[0] * m[6] * m[11] - m[0] * m[7] * m[10] - m[4] * m[2] * m[11] + m[4] * m[3] * m[10] + m[8] * m[2] * m[7] - m[8] * m[3] * m[6];
  inv[11] = -m[0] * m[5] * m[11] + m[0] * m[7] * m[9] + m[4] * m[1] * m[11] - m[4] * m[3] * m[9] - m[8] * m[1] * m[7] + m[8] * m[3] * m[5];
  inv[15] = m[0] * m[5] * m[10] - m[0] * m[6] * m[9] - m[4] * m[1] * m[9] + m[4] * m[2] * m[8] + m[8] * m[1] * m[6] - m[8] * m[2] * m[5];
  let det = m[0] * inv[0] + m[1] * inv[4] + m[2] * inv[8] + m[3] * inv[12];
  det = 1 / det;
  return inv.map((v) => v * det);
}
const linear = (m, d) => [m[0] * d[0] + m[4] * d[1] + m[8] * d[2], m[1] * d[0] + m[5] * d[1] + m[9] * d[2], m[2] * d[0] + m[6] * d[1] + m[10] * d[2]];

// ------------------------------------------------------------------ parametric surface helper
/** A grid surface. fn(u, v) -> {p:[x,y,z], uv:[u,v]}; u wraps when wrapU (seam vertices duplicated for UVs). */
function grid(nu, nv, fn, wrapU = false) {
  const pos = [], uv = [], idx = [];
  const cols = nu + 1;
  for (let j = 0; j <= nv; j++) {
    for (let i = 0; i <= nu; i++) {
      const r = fn(i / nu, j / nv, i, j);
      pos.push(...r.p); uv.push(...r.uv);
    }
  }
  for (let j = 0; j < nv; j++) {
    for (let i = 0; i < nu; i++) {
      const a = j * cols + i, b = a + 1, c = a + cols, d = c + 1;
      idx.push(a, c, b, b, c, d);
    }
  }
  return { pos, uv, idx, wrapU, cols, rows: nv + 1 };
}
function merge(parts) {
  const out = { pos: [], uv: [], idx: [] };
  for (const p of parts) {
    const base = out.pos.length / 3;
    out.pos.push(...p.pos); out.uv.push(...p.uv);
    for (const i of p.idx) out.idx.push(i + base);
  }
  return out;
}
function normalsOf(s) {
  const n = new Float32Array(s.pos.length);
  for (let t = 0; t < s.idx.length; t += 3) {
    const [a, b, c] = [s.idx[t], s.idx[t + 1], s.idx[t + 2]];
    const pa = s.pos.slice(a * 3, a * 3 + 3), pb = s.pos.slice(b * 3, b * 3 + 3), pc = s.pos.slice(c * 3, c * 3 + 3);
    const fn = cross(sub(pb, pa), sub(pc, pa));
    for (const k of [a, b, c]) { n[k * 3] += fn[0]; n[k * 3 + 1] += fn[1]; n[k * 3 + 2] += fn[2]; }
  }
  if (s.wrapU) { // weld the seam columns' normals
    for (let j = 0; j < s.rows; j++) {
      const a = (j * s.cols) * 3, b = (j * s.cols + s.cols - 1) * 3;
      for (let k = 0; k < 3; k++) { const v = n[a + k] + n[b + k]; n[a + k] = v; n[b + k] = v; }
    }
  }
  for (let i = 0; i < n.length; i += 3) { const l = Math.hypot(n[i], n[i + 1], n[i + 2]) || 1; n[i] /= l; n[i + 1] /= l; n[i + 2] /= l; }
  return n;
}
function ellipsoid(c, r, nu = 24, nv = 16, uvScale = [1, 1]) {
  const s = grid(nu, nv, (u, v) => {
    const th = u * Math.PI * 2, ph = v * Math.PI;
    return { p: [c[0] + r[0] * Math.sin(ph) * Math.sin(th), c[1] + r[1] * Math.cos(ph), c[2] + r[2] * Math.sin(ph) * Math.cos(th)], uv: [u * uvScale[0], v * uvScale[1]] };
  }, true);
  return s;
}
/** Tube along a polyline of centres with per-point radii (rx across, rz along-normal) and a stable frame. */
function tube(path, radiusAt, up0, nu = 14, closed = false, uvRepeat = 1) {
  const n = path.length;
  const tang = path.map((p, i) => norm(sub(path[Math.min(n - 1, i + 1)], path[Math.max(0, i - 1)])));
  let ref = up0;
  const s = grid(nu, n - 1, (u, v, i, j) => {
    const T = tang[j];
    let N = norm(sub(ref, scl(T, dot(ref, T)))); if (!isFinite(N[0])) N = [0, 1, 0];
    const B = norm(cross(T, N));
    const [rx, rz] = radiusAt(j / (n - 1), j);
    const th = u * Math.PI * 2;
    const p = add(path[j], add(scl(B, Math.cos(th) * rx), scl(N, Math.sin(th) * rz)));
    return { p, uv: [u, (j / (n - 1)) * uvRepeat] };
  }, true);
  return s;
}
function bezier(pts, t) {
  let p = pts.map((q) => q.slice());
  while (p.length > 1) { const q = []; for (let i = 0; i < p.length - 1; i++) q.push(add(scl(p[i], 1 - t), scl(p[i + 1], t))); p = q; }
  return p[0];
}


const CHARS = {
    egyptian_craftsman:   { src: 'male',   head: 'm005_head', body: 'm005_body', capMargin: 0.006, edgeAboveEye: 0.048, wear: 'turban', silverHair: true, stache: true, groom: true, stacheY: -0.0405, cutHair: true, ageFace: true, hairShrink: 0.12, placket: true, apron: true, edge: (a, p) => lerp(p.yFront, p.yEar + 0.08, smooth(50, 120, a)), frame: { height: 0.5, width: 0.44, faceY: 0.42 } },
  egyptian_craftswoman: { src: 'female', head: 'f020_head', body: 'f020_body', capMargin: 0.012, edgeAboveEye: 0.055, wear: 'scarf', embroidery: true,
                          edge: (a, p) => { const s = smooth(35, 80, a), b = smooth(95, 150, a); return lerp(lerp(p.yFront, p.eyeY - 0.09, s), 1.385, b); }, frame: { height: 0.52, width: 0.46, faceY: 0.42 } },
  egyptian_historian:   { src: 'male',   head: 'm005_head', body: 'm005_body', capMargin: 0.006, edgeAboveEye: 0.038, wear: 'none', glasses: true, blazer: true, book: 'open', frame: { height: 0.6, width: 0.46, faceY: 0.37 } },
};
for (const [tag, C] of Object.entries(CHARS)) {
  if (only && only !== tag) continue;
  const doc = await io.read(`${SRC}/${C.src}.glb`);
  const root = doc.getRoot();
  const skin = root.listSkins()[0];
  const joints = skin.listJoints();
  const jn = joints.map((j) => j.getName());
  const J = (name) => joints[jn.indexOf(name)];
  const ibmA = skin.getInverseBindMatrices();
  const ibm0 = []; ibmA.getElement(0, ibm0);
  const G = mul(joints[0].getWorldMatrix(), ibm0);       // mesh space -> metres (Y up, +Z front)
  const meshNode = root.listNodes().find((n) => n.getMesh());
  const mesh = meshNode.getMesh();
  const targetNames = mesh.getExtras().targetNames;
  const jpos = (name) => { const w = J(name).getWorldMatrix(); return [w[12], w[13], w[14]]; };

  // ---- world-space vertex cloud with dominant joint
  const V = []; const TRI = [];
  let vbase = 0;
  for (const p of mesh.listPrimitives()) {
    const P = p.getAttribute('POSITION'), JJ = p.getAttribute('JOINTS_0'), W = p.getAttribute('WEIGHTS_0'), IDX = p.getIndices();
    for (let i = 0; i < P.getCount(); i++) {
      const j = JJ.getElement(i, []), w = W.getElement(i, []);
      let b = 0; for (let c = 1; c < 4; c++) if (w[c] > w[b]) b = c;
      V.push({ p: apply(G, P.getElement(i, [])), dom: jn[j[b]] });
    }
    for (let t = 0; t < IDX.getCount(); t += 3) TRI.push([vbase + IDX.getScalar(t), vbase + IDX.getScalar(t + 1), vbase + IDX.getScalar(t + 2)]);
    vbase += P.getCount();
  }

  // ---- landmarks
  const eyeY = jpos('Bip01_LEye')[1], eyeZ = jpos('Bip01_LEye')[2];
  const cz = eyeZ - 0.055;                                     // skull centre (only used as the polar origin)
  const headTop = Math.max(...V.filter((v) => v.p[1] > 1.55).map((v) => v.p[1]));
  const yFront = eyeY + C.edgeAboveEye;
  const yEar = eyeY - 0.046;
  const yNape = 1.445;
  console.log(`\n=== ${tag}: eyeY ${eyeY.toFixed(3)} eyeZ ${eyeZ.toFixed(3)} headTop ${headTop.toFixed(3)} frontEdge ${yFront.toFixed(3)}`);

  // ---- polar radius table of the head (skin + hair), used to fit the cap
  const NPHI = 72, Y0 = 1.40, DY = 0.01, NY = 36;
  const T = Array.from({ length: NY }, () => new Float32Array(NPHI).fill(0));
  const cloud = V.filter((v) => v.p[1] >= 1.40 && v.p[1] <= 1.75 && v.dom !== 'Bip01_Spine2' && v.dom !== 'Bip01_Spine1' && !/Clavicle|Arm/.test(v.dom));
  for (const v of cloud) {
    const x = v.p[0], z = v.p[2] - cz; const phi = Math.atan2(x, z); const r = Math.hypot(x, z);
    const iy = Math.round((v.p[1] - Y0) / DY); if (iy < 0 || iy >= NY) continue;
    const ip = ((Math.round(((phi + Math.PI) / (2 * Math.PI)) * NPHI) % NPHI) + NPHI) % NPHI;
    for (let d = -1; d <= 1; d++) { const k = (ip + d + NPHI) % NPHI; T[iy][k] = Math.max(T[iy][k], r); }
  }
  // fill gaps vertically/horizontally, then smooth but never below the raw max
  const raw = T.map((r) => Float32Array.from(r));
  for (let pass = 0; pass < 6; pass++) for (let iy = 0; iy < NY; iy++) for (let ip = 0; ip < NPHI; ip++) {
    if (T[iy][ip] === 0) {
      const nb = [T[iy][(ip + 1) % NPHI], T[iy][(ip + NPHI - 1) % NPHI], iy > 0 ? T[iy - 1][ip] : 0, iy < NY - 1 ? T[iy + 1][ip] : 0].filter((x) => x > 0);
      if (nb.length) T[iy][ip] = nb.reduce((a, b) => a + b, 0) / nb.length;
    }
  }
  for (let pass = 0; pass < 3; pass++) {
    const S = T.map((r) => Float32Array.from(r));
    for (let iy = 0; iy < NY; iy++) for (let ip = 0; ip < NPHI; ip++) {
      let s = 0, c = 0;
      for (let dy = -1; dy <= 1; dy++) for (let dp = -1; dp <= 1; dp++) { const y = iy + dy; if (y < 0 || y >= NY) continue; const v = S[y][(ip + dp + NPHI) % NPHI]; if (v > 0) { s += v; c++; } }
      if (c) T[iy][ip] = Math.max(s / c, raw[iy][ip]);
    }
  }
  const Rtab = (phi, y) => {
    const fy = clamp((y - Y0) / DY, 0, NY - 1.001), iy = Math.floor(fy), ty = fy - iy;
    const fp = ((phi + Math.PI) / (2 * Math.PI)) * NPHI, ip = Math.floor(fp), tp = fp - ip;
    const g = (a, b) => T[a][((b % NPHI) + NPHI) % NPHI];
    return lerp(lerp(g(iy, ip), g(iy, ip + 1), tp), lerp(g(iy + 1, ip), g(iy + 1, ip + 1), tp), ty);
  };
  const headHW = (y) => { let m = 0; for (const v of cloud) if (Math.abs(v.p[1] - y) < 0.012 && Math.abs(v.p[2] - cz) < 0.06) m = Math.max(m, Math.abs(v.p[0])); return m; };

  // ---- cap edge profile (|phi|): forehead band -> in front of the ear -> nape
  const edgeY = (phi) => {
    const a = Math.abs(phi) * 180 / Math.PI;
    const toEar = smooth(48, 84, a);
    const toNape = smooth(95, 140, a);
    return C.edge ? C.edge(Math.abs(phi) * 180 / Math.PI, { yFront, yEar, yNape, eyeY }) : lerp(lerp(yFront, yEar, toEar), yNape, toNape);
  };
  const NCOL = 120, NROW = 22;
  const yTop = headTop + (C.crown ?? 0.014);
  const capPoint = (phi, t) => {
    const ye = edgeY(phi);
    const y = lerp(ye, yTop, t);
    const sp = Math.sin(phi);
    let m = C.snug ? C.capMargin : C.capMargin + 0.011 * sp * sp * (1 - smooth(0, 0.5, t)) + 0.004 * smooth(0.0, 1.0, t) * (1 - sp * sp);   // snug: a skull cap hugs the head, no flare
    let r = Rtab(phi, Math.min(y, headTop - 0.004)) + m;
    const k = clamp((y - (headTop - 0.012)) / ((C.crown ?? 0.014) + 0.012), 0, 1); r *= Math.sqrt(Math.max(0, 1 - k * k));   // dome closes at the top of the cap, whatever its height
    return [r * Math.sin(phi), y, cz + r * Math.cos(phi)];
  };
  const cap = grid(NCOL, NROW, (u, v) => {
    const phi = u * Math.PI * 2 - Math.PI;
    return { p: capPoint(phi, v), uv: [u, v] };
  }, true);


  // ------------------------------------------------------------------ stand-in parts
  const buf = root.listBuffers()[0];
  const mkTex = (file) => doc.createTexture(file).setImage(fs.readFileSync(`${BUILD}/${file}.webp`)).setMimeType('image/webp');
  const mkTexPng = (file) => doc.createTexture(file).setImage(fs.readFileSync(`${BUILD}/${file}.png`)).setMimeType('image/png');
  const mat = (name, o) => { const m = doc.createMaterial(name).setDoubleSided(true).setMetallicFactor(o.metal ?? 0).setRoughnessFactor(o.rough ?? 0.8); if (o.color) m.setBaseColorFactor(o.color); if (o.tex) m.setBaseColorTexture(o.tex); return m; };
  const addPart = (name, jointName, s, material) => {
    const inv = invert(J(jointName).getWorldMatrix()); const local = new Float32Array(s.pos.length);
    for (let i = 0; i < s.pos.length; i += 3) { const q = apply(inv, [s.pos[i], s.pos[i + 1], s.pos[i + 2]]); local[i] = q[0]; local[i + 1] = q[1]; local[i + 2] = q[2]; }
    const nrm = normalsOf({ ...s, pos: Array.from(local) });
    const acc = (arr, type) => doc.createAccessor().setBuffer(buf).setType(type).setArray(arr);
    const prim = doc.createPrimitive().setMaterial(material).setAttribute('POSITION', acc(local, 'VEC3')).setAttribute('NORMAL', acc(nrm, 'VEC3'))
      .setAttribute('TEXCOORD_0', acc(new Float32Array(s.uv), 'VEC2')).setIndices(acc(new Uint32Array(s.idx), 'SCALAR'));
    J(jointName).addChild(doc.createNode(name).setMesh(doc.createMesh(name).addPrimitive(prim)));
  };
  const box = (c, [sx, sy, sz], tiltX = 0) => {            // 6-quad box, tilted about X (top toward -z for positive tilt)
    const rot = (p) => { const y = p[1] * Math.cos(tiltX) - p[2] * Math.sin(tiltX), z = p[1] * Math.sin(tiltX) + p[2] * Math.cos(tiltX); return [p[0], y, z]; };
    const faces = []; const h = [sx / 2, sy / 2, sz / 2];
    for (const [ax, sg] of [[0, 1], [0, -1], [1, 1], [1, -1], [2, 1], [2, -1]]) {
      const u = (ax + 1) % 3, v = (ax + 2) % 3;
      faces.push(grid(1, 1, (a, b) => { const p = [0, 0, 0]; p[ax] = sg * h[ax]; p[u] = (a * 2 - 1) * h[u]; p[v] = (b * 2 - 1) * h[v]; const r = rot(p); return { p: [c[0] + r[0], c[1] + r[1], c[2] + r[2]], uv: [a, b] }; }));
    }
    return merge(faces);
  };
  const frontR = (y) => Rtab(0, y);
  const bodyFront = (y) => {                                  // front of the torso at height y (widens the search window until it finds vertices, so sparse rows never return garbage)
    for (let w = 0.012; w < 0.2; w += 0.012) { let z = -9; for (const v of V) if (Math.abs(v.p[0]) < 0.06 && Math.abs(v.p[1] - y) < w && v.dom !== 'Head') z = Math.max(z, v.p[2]); if (z > -9) return z; }
    return 0;
  };

  if (C.wear === 'turban') {                                 // V6.6: small, SYMMETRIC, centred, skull-fitted cotton turban. Everything depends on |phi| (mirror-symmetric): herringbone pleats and two mirrored pairs of cloth bands crossing at the front
    const yTopT = headTop + 0.012, NC = 180, NR = 40, tm = mat('turban_wound', { tex: mkTex('turban'), rough: 0.94 }), tm2 = mat('turban_wound_b', { tex: mkTex('turban'), color: [0.93, 0.91, 0.87, 1], rough: 0.94 });
    const Rs = (phi, y) => 0.5 * (Rtab(phi, y) + Rtab(-phi, y));                           // symmetrised head radius, so the turban is exactly mirror-symmetric
    const pleat = (phi, v) => { const a = Math.abs(phi); return 0.0030 * Math.sin(2 * Math.PI * (a * 0.9 + v * 3.0)) * (0.4 + 0.6 * smooth(0.02, 0.2, v)) + 0.0014 * Math.sin(2 * Math.PI * (a * 0.6 - v * 2.2) + 0.9) + 0.0008 * Math.cos(a * 6 + v * 14); };
    const surf = (phi, v) => {
      const ye = edgeY(phi), y = lerp(ye, yTopT, v);
      const bulge = 0.006 * Math.pow(Math.sin(Math.PI * Math.min(1, v * 1.15)), 0.8);
      let r = (Rs(phi, Math.min(y, headTop - 0.004)) + 0.004 + bulge + pleat(phi, v)) * (0.985 + 0.015 * smooth(0, 0.1, v));
      const k = clamp((y - (yTopT - 0.035)) / 0.035, 0, 1); r *= Math.sqrt(Math.max(0, 1 - 0.97 * k * k));
      return { y, r };
    };
    addPart('Turban', 'Head', grid(NC, NR, (u, v) => { const phi = u * Math.PI * 2 - Math.PI, { y, r } = surf(phi, v); return { p: [r * Math.sin(phi), y, cz + r * Math.cos(phi)], uv: [u * 3, v * 2] }; }, true), tm);
    for (const sd of [-1, 1]) for (let w = 0; w < 2; w++) {                              // mirrored bands: each starts at the back, winds forward around the side and crosses the forehead centre
      const path = []; for (let i = 0; i <= 120; i++) { const t = i / 120, phi = sd * (Math.PI * 0.92 - t * Math.PI * 0.92 + 0.0), v = clamp(0.09 + 0.26 * w + 0.22 * t, 0.05, 0.85);
        const { y, r } = surf(phi, v); const rr = r + 0.0014; path.push([rr * Math.sin(phi), y, cz + rr * Math.cos(phi)]); }
      addPart(`Turban_Band_${sd}_${w}`, 'Head', tube(path, (t) => { const e = Math.sin(Math.PI * clamp(t, 0.01, 0.99)); return [0.0028 * Math.pow(e, 0.7), 0.0140 * Math.pow(e, 0.45)]; }, [0, 1, 0], 10), w ? tm2 : tm);
    }
    const hem = []; for (let i = 0; i <= 160; i++) { const phi = (i / 160) * Math.PI * 2 - Math.PI; const { y, r } = surf(phi, 0.025); hem.push([(r + 0.0012) * Math.sin(phi), y, cz + (r + 0.0012) * Math.cos(phi)]); }
    addPart('Turban_Hem', 'Head', tube(hem, () => [0.0055, 0.0052], [0, 1, 0], 10), tm);
  } else if (C.wear === 'taqiyah') {                                // low white knitted skullcap (V6.2: small fitted cotton cap, the craftsman's headwear)
    cap.uv = cap.uv.map((q, i) => (i % 2 === 0 ? q * 26 : q * 5));            // fine knit: the texture repeats around and up the cap
    addPart('Taqiyah', 'Head', cap, mat('taqiyah_cotton', { tex: mkTex('taqiyah'), rough: 0.96 }));
    const rim = []; for (let i = 0; i <= 96; i++) { const phi = (i / 96) * Math.PI * 2 - Math.PI; const y = edgeY(phi) + 0.002; const r = Rtab(phi, y + 0.004) + C.capMargin + 0.001; rim.push([r * Math.sin(phi), y, cz + r * Math.cos(phi)]); }
    addPart('Taqiyah_Rim', 'Head', tube(rim, () => [0.0048, 0.0042], [0, 1, 0], 8), mat('taqiyah_rim', { color: [0.9, 0.87, 0.78, 1], rough: 0.95 }));
  } else if (C.wear === 'scarf') {                           // embroidered headscarf conforming to head, covers hair, ears and neck sides
    addPart('Headscarf', 'Head', cap, mat('headscarf_cloth', { tex: mkTex('scarf'), rough: 0.9 }));
  } else if (C.wear === 'tarboosh') {                        // red felt fez with black silk tassel
    const yb = yFront - 0.004, H0 = 0.088, NU = 64;
    const r0 = (phi) => Rtab(phi, yb + 0.01) + 0.008;
    const wall = grid(NU, 10, (u, v) => { const phi = u * Math.PI * 2 - Math.PI, r = r0(phi) * lerp(1, 0.9, v); return { p: [r * Math.sin(phi), yb + H0 * v, cz + r * Math.cos(phi)], uv: [u, v] }; }, true);
    const top = grid(NU, 6, (u, v) => { const phi = u * Math.PI * 2 - Math.PI, r = r0(phi) * 0.9 * (1 - v); return { p: [r * Math.sin(phi), yb + H0 + 0.006 * (1 - (1 - v) ** 2) * 0 + 0.004 * v, cz + r * Math.cos(phi)], uv: [u, v] }; }, true);
    addPart('Tarboosh', 'Head', merge([wall, top]), mat('tarboosh_felt', { color: [0.38, 0.035, 0.035, 1], rough: 0.95 }));
    const tp = []; for (let i = 0; i <= 12; i++) { const t = i / 12; tp.push([0.004 + 0.03 * t, yb + H0 + 0.004 - 0.045 * t * t, cz + 0.02 * t]); }
    addPart('Tassel', 'Head', merge([tube(tp, (t) => [0.0022, 0.0022], [0, 0, 1], 8), ellipsoid([tp[12][0], tp[12][1] - 0.012, tp[12][2]], [0.006, 0.016, 0.006], 12, 8)]), mat('tassel_silk', { color: [0.02, 0.02, 0.03, 1], rough: 0.4 }));
  }


  // ---- galabeya / dress: a real garment shell over the torso (hides the jacket, lapels and tie of the base model)
  {
    const torso = V.filter((v) => /Spine|Neck|Clavicle|Pelvis/.test(v.dom) && v.p[1] > 1.05 && v.p[1] < 1.47);
    const zs = torso.filter((v) => v.p[1] > 1.25 && v.p[1] < 1.35).map((v) => v.p[2]); const zt = (Math.min(...zs) + Math.max(...zs)) / 2;
    const NP = 96, Y0t = 1.05, DYt = 0.01, NYt = 44; const Tt = Array.from({ length: NYt }, () => new Float32Array(NP));
    for (const v of torso) { const phi = Math.atan2(v.p[0], v.p[2] - zt), r = Math.hypot(v.p[0], v.p[2] - zt); const iy = Math.round((v.p[1] - Y0t) / DYt); if (iy < 0 || iy >= NYt) continue; const ip = ((Math.round((phi + Math.PI) / (2 * Math.PI) * NP) % NP) + NP) % NP; for (let d = -1; d <= 1; d++) { const k = (ip + d + NP) % NP; Tt[iy][k] = Math.max(Tt[iy][k], r); } }
    for (let pass = 0; pass < 8; pass++) for (let iy = 0; iy < NYt; iy++) for (let ip = 0; ip < NP; ip++) if (Tt[iy][ip] === 0) { const nb = [Tt[iy][(ip + 1) % NP], Tt[iy][(ip + NP - 1) % NP], iy > 0 ? Tt[iy - 1][ip] : 0, iy < NYt - 1 ? Tt[iy + 1][ip] : 0].filter((x) => x > 0); if (nb.length) Tt[iy][ip] = nb.reduce((a, b) => a + b, 0) / nb.length; }
    const raw2 = Tt.map((r) => Float32Array.from(r));
    for (let pass = 0; pass < 2; pass++) { const S = Tt.map((r) => Float32Array.from(r)); for (let iy = 1; iy < NYt - 1; iy++) for (let ip = 0; ip < NP; ip++) { let s = 0, c = 0; for (let dy = -1; dy <= 1; dy++) for (let dp = -1; dp <= 1; dp++) { const v = S[iy + dy][(ip + dp + NP) % NP]; if (v > 0) { s += v; c++; } } Tt[iy][ip] = Math.max(s / c, raw2[iy][ip]); } }
    const Rt = (phi, y) => { const fy = clamp((y - Y0t) / DYt, 0, NYt - 1.001), iy = Math.floor(fy), ty = fy - iy; const fp = ((phi + Math.PI) / (2 * Math.PI)) * NP, ip = Math.floor(fp), tp = fp - ip; const g = (a, b) => Tt[a][((b % NP) + NP) % NP]; return lerp(lerp(g(iy, ip), g(iy, ip + 1), tp), lerp(g(iy + 1, ip), g(iy + 1, ip + 1), tp), ty); };
    const yTopS = yNape - 0.003, yBotS = 1.10;
    const shell = grid(96, 40, (u, v) => { const phi = u * Math.PI * 2 - Math.PI, y = lerp(yBotS, yTopS, v); const m = 0.013 - 0.004 * smooth(0.8, 1, v); const r = Rt(phi, y) + m; return { p: [r * Math.sin(phi), y, zt + r * Math.cos(phi)], uv: [u * 12, v * 3] }; }, true);
    const cl = doc.createTexture(`${tag}_cloth`).setImage(fs.readFileSync(`${BUILD}/${tag}_cloth.webp`)).setMimeType('image/webp');
    addPart('Garment', 'Bip01_Spine2', shell, doc.createMaterial(`${tag}_garment`).setBaseColorTexture(cl).setDoubleSided(true).setMetallicFactor(0).setRoughnessFactor(0.9));
    const ringPath = []; for (let i = 0; i <= 64; i++) { const phi = i / 64 * Math.PI * 2 - Math.PI; const r = Rt(phi, yTopS) + 0.011; ringPath.push([r * Math.sin(phi), yTopS, zt + r * Math.cos(phi)]); }
    if (!C.blazer) addPart('Garment_Collar', 'Bip01_Spine2', tube(ringPath, () => [0.0075, 0.0075], [0, 1, 0], 10), doc.createMaterial(`${tag}_collar_band`).setBaseColorFactor(tag === 'egyptian_craftswoman' ? [0.5, 0.34, 0.19, 1] : tag === 'egyptian_craftsman' ? [0.7, 0.6, 0.43, 1] : [0.82, 0.8, 0.72, 1]).setMetallicFactor(0).setRoughnessFactor(0.6).setDoubleSided(true));
    if (C.vest) {                                            // V6.2: modest brown wool waistcoat (sadriyya) over the galabeya, open at the front
      const gap = 0.17, NU = 72, NV = 30;
      const vest = grid(NU, NV, (u, v) => {
        const phi = lerp(gap, Math.PI * 2 - gap, u), pn = phi > Math.PI ? phi - 2 * Math.PI : phi;
        const top = lerp(yTopS - 0.095, yTopS - 0.012, smooth(gap, gap + 0.9, Math.abs(pn)));      // V-shaped neckline
        const y = lerp(1.115, top, v), r = Rt(pn, y) + 0.028;
        return { p: [r * Math.sin(pn), y, zt + r * Math.cos(pn)], uv: [u * 6, v * 2] };
      });
      addPart('Vest', 'Bip01_Spine2', vest, doc.createMaterial(`${tag}_vest`).setBaseColorFactor([0.075, 0.04, 0.022, 1]).setDoubleSided(true).setMetallicFactor(0).setRoughnessFactor(0.95));
    }
    if (C.embroidery) {                                      // V6.2: a narrow band of hand-stitched geometric embroidery around the yoke
      const band = grid(96, 6, (u, v) => { const phi = u * Math.PI * 2 - Math.PI, y = lerp(1.326, 1.362, v), r = Rt(phi, y) + 0.024; return { p: [r * Math.sin(phi), y, zt + r * Math.cos(phi)], uv: [u * 10, v] }; }, true);
      addPart('Yoke_Embroidery', 'Bip01_Spine2', band, doc.createMaterial(`${tag}_embroidery`).setBaseColorTexture(mkTex('embroidery')).setDoubleSided(true).setMetallicFactor(0).setRoughnessFactor(0.9));
    }
    if (C.placket) {                                         // V6.3: button placket and a round collar band, the way a village galabeya is cut
      const pk = grid(4, 14, (u, v) => { const y = lerp(1.255, yTopS - 0.004, v), x = (u - 0.5) * 0.04, r = Rt(0, y) + 0.0185; return { p: [x, y, zt + r - 0.4 * x * x], uv: [u, v * 3] }; });
      const cream = doc.createMaterial(`${tag}_placket`).setBaseColorFactor([0.7, 0.6, 0.43, 1]).setDoubleSided(true).setMetallicFactor(0).setRoughnessFactor(0.9);
      addPart('Placket', 'Bip01_Spine2', pk, cream);
      for (const yy of [1.275, 1.305, 1.335]) addPart(`Button_${yy}`, 'Bip01_Spine2', ellipsoid([0, yy, zt + Rt(0, yy) + 0.0215], [0.0048, 0.0048, 0.0032], 14, 10), doc.createMaterial(`${tag}_button_${yy}`).setBaseColorFactor([0.5, 0.36, 0.2, 1]).setMetallicFactor(0).setRoughnessFactor(0.6));
    }
    if (C.blazer) {                                          // V6.3: navy blazer with notch lapels over a clean linen shirt (V opening, collar, placket, buttons)
      const half = (v) => lerp(0.006, 0.056, Math.pow(v, 0.9)), yAt = (v) => lerp(1.135, yTopS - 0.004, v);
      const onShell = (x, y, off) => { const phi = Math.asin(clamp(x / (Rt(0, y) + 0.02), -1, 1)); const r = Rt(phi, y) + off; return [r * Math.sin(phi), y, zt + r * Math.cos(phi)]; };
      const linenM = doc.createMaterial(`${tag}_linen`).setBaseColorTexture(mkTex('linen')).setEmissiveFactor([0.05, 0.05, 0.045]).setDoubleSided(true).setMetallicFactor(0).setRoughnessFactor(0.9);
      addPart('Shirt', 'Bip01_Spine2', grid(16, 24, (u, v) => ({ p: onShell((u - 0.5) * 2 * half(v), yAt(v), 0.0185), uv: [u * 2, v * 4] })), linenM);
      for (const sd of [-1, 1]) {
        addPart(`Lapel_${sd}`, 'Bip01_Spine2', grid(3, 24, (u, v) => { const x0 = sd * half(v), x1 = sd * (half(v) + 0.036 - 0.008 * (1 - v)); return { p: onShell(lerp(x0, x1, u), yAt(v), 0.0215 + 0.0015 * u), uv: [u, v * 4] }; }), doc.createMaterial(`${tag}_lapel`).setBaseColorTexture(cl).setDoubleSided(true).setMetallicFactor(0).setRoughnessFactor(0.85));
        const leaf = grid(14, 3, (u, v) => { const phi = sd * lerp(0.3, 2.65, u), y = yTopS - 0.004 + 0.013 * v - 0.002 * Math.sin(u * Math.PI), r = Rt(phi, yTopS) + 0.0105 + 0.004 * v; return { p: [r * Math.sin(phi), y, zt + r * Math.cos(phi)], uv: [u, v] }; });
        addPart(`Collar_${sd}`, 'Bip01_Spine2', leaf, linenM);
      }
      for (const v of [0.12, 0.34, 0.56]) { const yy = yAt(v); addPart(`Shirt_Button_${v}`, 'Bip01_Spine2', ellipsoid([0, yy, zt + Rt(0, yy) + 0.0215], [0.0042, 0.0042, 0.0028], 12, 8), doc.createMaterial(`${tag}_pearl_${v}`).setBaseColorFactor([0.8, 0.78, 0.7, 1]).setMetallicFactor(0).setRoughnessFactor(0.4));
        addPart(`Jacket_Button_${v}`, 'Bip01_Spine2', ellipsoid([0, yAt(v * 0.25), zt + Rt(0, yAt(v * 0.25)) + 0.0225], [0.0075, 0.0075, 0.004], 12, 8), doc.createMaterial(`${tag}_hbutton_${v}`).setBaseColorFactor([0.02, 0.02, 0.025, 1]).setMetallicFactor(0).setRoughnessFactor(0.4)); }
    }
  }


  const strandMat = (name, file) => { const m = doc.createMaterial(name).setBaseColorTexture(mkTexPng(file)).setAlphaMode('MASK').setAlphaCutoff(0.5).setDoubleSided(true).setMetallicFactor(0).setRoughnessFactor(0.85); return m; };
  if (C.hairFull) {                                          // V6.4: neat grey hair that grows from the scalp: strand shells at the temples/sideburns and around the back, under the turban (ears stay free)
    const hm = strandMat('hair_strands_mat', 'hair_strands');
    for (const sd of [-1, 1]) {
      for (const [name, p0, p1, lowF] of [['Temple', 0.9, 1.25, () => eyeY - 0.025], ['Back', 2.25, Math.PI * 0.99, () => eyeY - 0.075]]) {
        for (let layer = 0; layer < 2; layer++)
          addPart(`Hair_${name}_${sd}_${layer}`, 'Head', grid(40, 14, (u, v) => { const phi = sd * lerp(p0, p1, u), y = lerp(edgeY(phi) + 0.012, lowF(phi), v); const r = Rtab(phi, y) + 0.004 + 0.005 * layer + 0.002 * Math.sin(phi * 11 + y * 80); return { p: [r * Math.sin(phi), y, cz + r * Math.cos(phi)], uv: [u * 1.4 + layer * 0.37, v * 0.9 + layer * 0.1] }; }), hm);
      }
    }
  }
  if (C.beard || C.stache) {                                 // V6.4: beard; V6.6: the craftsman is clean-shaven with only a neat moustache (C.stache)
    // (beard shells only when C.beard) + moustache: two alpha-masked strand shells that follow the jaw line and hang below the chin
    let chinY = 9; for (const v of V) if (v.dom === 'Head' && v.p[2] > cz + 0.02 && Math.abs(v.p[0]) < 0.02) chinY = Math.min(chinY, v.p[1]);
    const mouthY = chinY + 0.05;
    const yTop = (a) => lerp(lerp(mouthY - 0.016, mouthY + 0.014, smooth(0.28, 0.62, a)), eyeY - 0.055, smooth(1.0, 1.4, a));   // rises to meet the moustache at the mouth corners
    const yBot = (a) => lerp(chinY - 0.042, eyeY - 0.09, smooth(0.5, 1.4, a));
    const bm = strandMat('beard_strands_mat', 'beard_strands');
    if (C.beard) for (let layer = 0; layer < 3; layer++)
      addPart(`Beard_${layer}`, 'Head', grid(64, 24, (u, v) => { const phi = lerp(-1.5, 1.5, u), a = Math.abs(phi), y = lerp(yTop(a), yBot(a), v);
        const hang = smooth(0.3, 1, v) * smooth(0.9, 0, a) ; const r = Rtab(phi, Math.max(y, 1.40)) + 0.005 + 0.0045 * layer + 0.015 * smooth(0.3, 1, v) * (1 - smooth(0.7, 1.3, a)) + 0.004 * Math.sin(phi * 13 + v * 7);
        return { p: [r * Math.sin(phi), y, cz + r * Math.cos(phi) + 0.006 * hang], uv: [u * 2.2 + layer * 0.31, v * 1.0 + layer * 0.05] }; }), bm);
  }

  if (C.apron) {                                             // V6.3: worn brown leather workshop apron (bib + neck strap + side straps), as in a real pottery/craft workshop
    const mLeatherA = doc.createMaterial(`${tag}_apron`).setBaseColorTexture(mkTex('leather_plain')).setDoubleSided(true).setMetallicFactor(0).setRoughnessFactor(0.8);
    let apronZ = -9; for (let yy = 1.10; yy <= 1.34; yy += 0.01) apronZ = Math.max(apronZ, bodyFront(yy)); apronZ += 0.052;
    const panel = grid(24, 22, (u, v) => { const x = (u - 0.5) * lerp(0.31, 0.2, smooth(0.35, 1, v)), y = lerp(1.10, 1.335, v);
      return { p: [x, y, apronZ - 1.2 * x * x - 0.004 * Math.sin(u * 40 + v * 9)], uv: [u * 2, v * 2] }; });
    addPart('Apron', 'Bip01_Spine2', panel, mLeatherA);
    for (const sd of [-1, 1]) {
      const zt0 = apronZ - 1.2 * (0.1 * 0.1);
      addPart(`Apron_Strap_${sd}`, 'Bip01_Spine2', tube([[sd * 0.098, 1.33, zt0], [sd * 0.088, 1.385, zt0 - 0.014], [sd * 0.066, 1.43, zt0 - 0.04], [sd * 0.052, 1.455, zt0 - 0.082]], () => [0.0085, 0.003], [0, 0, 1], 8), mLeatherA);
      addPart(`Apron_Buckle_${sd}`, 'Bip01_Spine2', box([sd * 0.098, 1.332, zt0 + 0.002], [0.016, 0.012, 0.004]), mat('apron_buckle', { color: [0.45, 0.4, 0.3, 1], metal: 0.7, rough: 0.5 }));
    }
  }

  if (C.glasses) {                                           // V6: thin dark-framed round glasses attached to the Head bone (no lenses, so blinking and eyes stay visible)
    const eL = jpos('Bip01_LEye'), eR = jpos('Bip01_REye'); const ex = Math.abs(eL[0]);
    const faceZ = (x, y) => { let z = -9; for (const v of V) if (v.dom === 'Head' && Math.abs(Math.abs(v.p[0]) - Math.abs(x)) < 0.006 && Math.abs(v.p[1] - y) < 0.006) z = Math.max(z, v.p[2]); return z; };
    const mFrame = mat('glasses_frame', { color: [0.06, 0.045, 0.04, 1], metal: 0.3, rough: 0.35 });
    const rx = 0.0235, ry = 0.0195, zf = faceZ(ex, eyeY) + 0.015;
    for (const sd of [-1, 1]) {
      const ring = []; for (let i = 0; i <= 40; i++) { const a = (i / 40) * Math.PI * 2; ring.push([sd * ex + rx * Math.cos(a), eyeY + 0.001 + ry * Math.sin(a), zf]); }
      addPart(`Glasses_Rim_${sd}`, 'Head', tube(ring, () => [0.0017, 0.0017], [0, 0, 1], 8), mFrame);
      const hw = headHW(eyeY) - 0.004; const arm = []; for (let i = 0; i <= 10; i++) { const t = i / 10; arm.push([sd * (ex + rx + (hw - ex - rx) * t), eyeY + 0.004 - 0.004 * t, zf - (zf - (cz + 0.015)) * t]); }
      addPart(`Glasses_Arm_${sd}`, 'Head', tube(arm, () => [0.0015, 0.0015], [0, 1, 0], 6), mFrame);
    }
    addPart('Glasses_Bridge', 'Head', tube([[-(ex - rx), eyeY + 0.007, zf], [0, eyeY + 0.011, zf + 0.004], [ex - rx, eyeY + 0.007, zf]], () => [0.0016, 0.0016], [0, 0, 1], 8), mFrame);
  }

  // quaternion helpers (shared by the arm IK and the head pitch)
  const qn = (q) => { const l = Math.hypot(...q); return q.map((x) => x / l); };
  const qmul = (a, b) => [a[3] * b[0] + a[0] * b[3] + a[1] * b[2] - a[2] * b[1], a[3] * b[1] - a[0] * b[2] + a[1] * b[3] + a[2] * b[0], a[3] * b[2] + a[0] * b[1] - a[1] * b[0] + a[2] * b[3], a[3] * b[3] - a[0] * b[0] - a[1] * b[1] - a[2] * b[2]];
  const qinv = (q) => [-q[0], -q[1], -q[2], q[3]];
  const fromTo = (u, v) => { const c = cross(u, v), d = dot(u, v); if (d < -0.9999) return [1, 0, 0, 0]; return qn([c[0], c[1], c[2], 1 + d]); };
  const rotM = (m) => { const c = (i) => norm([m[i * 4], m[i * 4 + 1], m[i * 4 + 2]]); const [x, y, z] = [c(0), c(1), c(2)]; const t = x[0] + y[1] + z[2]; let q;
    if (t > 0) { const s = Math.sqrt(t + 1) * 2; q = [(y[2] - z[1]) / s, (z[0] - x[2]) / s, (x[1] - y[0]) / s, s / 4]; }
    else if (x[0] > y[1] && x[0] > z[2]) { const s = Math.sqrt(1 + x[0] - y[1] - z[2]) * 2; q = [s / 4, (y[0] + x[1]) / s, (z[0] + x[2]) / s, (y[2] - z[1]) / s]; }
    else if (y[1] > z[2]) { const s = Math.sqrt(1 + y[1] - x[0] - z[2]) * 2; q = [(y[0] + x[1]) / s, s / 4, (z[1] + y[2]) / s, (z[0] - x[2]) / s]; }
    else { const s = Math.sqrt(1 + z[2] - x[0] - y[1]) * 2; q = [(z[0] + x[2]) / s, (z[1] + y[2]) / s, s / 4, (x[1] - y[0]) / s]; }
    return qn(q); };
  /** Rotates a bone about the WORLD X axis (positive = nod forward, the face turns down) keeping its position. */
  const pitchBone = (name, ang) => { const n = J(name); const Rw = [Math.sin(ang / 2), 0, 0, Math.cos(ang / 2)]; const W = rotM(n.getWorldMatrix()), WP = rotM(n.getParentNode().getWorldMatrix()); n.setRotation(qn(qmul(qinv(WP), qmul(Rw, W)))); };

  if (C.book) {                                              // V6.5: open hardcover rebuilt from scratch: leather case (boards + rounded spine) BEHIND, two page blocks resting on the boards, gutter, ribbon
    const zc0 = bodyFront(1.28) + 0.145, cy = 1.265, tilt = -0.27, th = 0.36;               // tilt: the whole book leans back ~17 degrees (pages upright); th: each half turns ~7 degrees toward the viewer (shallow V, spine farthest away)
    const HW = 0.128, HH = 0.19, TH = 0.034, BT = 0.007, OV = 0.022;                     // page half width/height, page-block thickness, board thickness, board overhang
    const mLeather = doc.createMaterial('book_leather').setBaseColorTexture(mkTex('leather_plain')).setDoubleSided(true).setMetallicFactor(0).setRoughnessFactor(0.55);
    const mFrame = doc.createMaterial('book_cover_inner').setBaseColorTexture(mkTex('leather_cover')).setDoubleSided(true).setMetallicFactor(0).setRoughnessFactor(0.55);
    const mGold = mat('book_gold', { color: [0.78, 0.58, 0.16, 1], metal: 0.8, rough: 0.35 });
    const mEdge = mat('book_page_edge', { tex: mkTex('page_edges'), rough: 0.95 });
    const mRibbon = mat('book_ribbon', { color: [0.45, 0.03, 0.03, 1], rough: 0.7 });
    const mSpread = mat('book_spread', { tex: mkTex('book_pages'), rough: 0.9 }); mSpread.setEmissiveFactor([0.07, 0.06, 0.04]);
    const rotp = (p, ry) => { const x = p[0] * Math.cos(ry) + p[2] * Math.sin(ry), z = -p[0] * Math.sin(ry) + p[2] * Math.cos(ry); const y2 = p[1] * Math.cos(tilt) - z * Math.sin(tilt), z2 = p[1] * Math.sin(tilt) + z * Math.cos(tilt); return [x, y2, z2]; };
    const place = (p, ry) => { const r = rotp(p, ry); return [r[0], cy + r[1], zc0 - r[2]]; };   // V6.7: local +z (the reading side) points back to the character, so the camera sees the leather
    // book frame: x across (spine at 0), y up the page, z toward the reader/viewer. Boards occupy z in [-TH/2-BT, -TH/2] (BEHIND); page blocks occupy [-TH/2, zTop].
    const zTop = (u) => TH / 2 - 0.018 * Math.pow(1 - u, 2.2);                             // page surface dips into the gutter at the spine
    const orient = (g, c) => { for (let t = 0; t < g.idx.length; t += 3) { const [i0, i1, i2] = [g.idx[t], g.idx[t + 1], g.idx[t + 2]]; const P = (i) => [g.pos[i * 3], g.pos[i * 3 + 1], g.pos[i * 3 + 2]]; const n = cross(sub(P(i1), P(i0)), sub(P(i2), P(i0))); const m = scl(add(add(P(i0), P(i1)), P(i2)), 1 / 3); if (dot(n, sub(m, c)) < 0) { g.idx[t + 1] = i2; g.idx[t + 2] = i1; } } return g; };
    const slab = (x0, x1, y0, y1, z0, z1, ry) => { const c = place([(x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2], ry); const P = (x, y, z) => place([x, y, z], ry); const f = [];
      const quad = (fn) => f.push(grid(1, 1, (a, b) => ({ p: fn(a, b), uv: [a, b] })));
      quad((a, b) => P(lerp(x0, x1, a), lerp(y0, y1, b), z1)); quad((a, b) => P(lerp(x0, x1, a), lerp(y0, y1, b), z0));
      quad((a, b) => P(lerp(x0, x1, a), y1, lerp(z0, z1, b))); quad((a, b) => P(lerp(x0, x1, a), y0, lerp(z0, z1, b)));
      quad((a, b) => P(x1, lerp(y0, y1, a), lerp(z0, z1, b))); quad((a, b) => P(x0, lerp(y0, y1, a), lerp(z0, z1, b)));
      return orient(merge(f), c); };
    for (const sd of [-1, 1]) {                                                         // sd -1: left half (viewer's left), +1: right half
      const ry = -sd * th, name = sd < 0 ? 'L' : 'R';
      const xb0 = sd * 0.004, xb1 = sd * (HW + OV);
      // 1) leather board of the case, behind the pages (thickness BT), overhanging the page block on top, bottom and outer side
      addPart(`Book_Board_${name}`, 'Bip01_Spine2', slab(Math.min(xb0, xb1), Math.max(xb0, xb1), -HH / 2 - OV, HH / 2 + OV, -TH / 2 - BT, -TH / 2, ry), mLeather);
      // 1b) its inner face (the margin visible around the pages): tooled leather with a gilt frame; sits just in front of the board, hidden under the page block
      const inner = grid(1, 1, (a, b) => ({ p: place([lerp(xb0, xb1, a), lerp(-HH / 2 - OV, HH / 2 + OV, b), -TH / 2 + 0.0004], ry), uv: [sd < 0 ? 1 - a : a, b] }));
      if (sd > 0) inner.idx = inner.idx.map((v, i, a2) => (i % 3 === 1 ? a2[i + 1] : i % 3 === 2 ? a2[i - 1] : v));
      addPart(`Book_CoverInner_${name}`, 'Bip01_Spine2', inner, mFrame);
      // V6.7: gilt-tooled OUTER face of the cover, the side the user sees
      const outer = grid(1, 1, (a, b) => ({ p: place([lerp(sd * 0.018, xb1, a), lerp(-HH / 2 - OV, HH / 2 + OV, b), -TH / 2 - BT - 0.0005], ry), uv: [sd < 0 ? 1 - a : a, b] }));
      addPart(`Book_CoverOuter_${name}`, 'Bip01_Spine2', outer, mFrame);
      // 2) page block resting on the board: textured top surface (gutter dip) + three stacked-sheet edge walls
      const rise = (u) => (OV + 0.006) * Math.pow(Math.sin(Math.PI * Math.min(1, u * 1.04)), 0.35);   // V6.7: leaves arch just above the cover, so the user can tell the book is open toward him
      const sheet = grid(14, 8, (u, v) => ({ p: place([sd * u * HW, lerp(-HH / 2, HH / 2 + rise(u), v), zTop(u) + 0.0004], ry), uv: [sd < 0 ? 0.5 - u * 0.5 : 0.5 + u * 0.5, 1 - v] }));
      if (sd > 0) sheet.idx = sheet.idx.map((v, i, a2) => (i % 3 === 1 ? a2[i + 1] : i % 3 === 2 ? a2[i - 1] : v));
      addPart(`Book_Spread_${name}`, 'Bip01_Spine2', sheet, mSpread);
      const wallTop = grid(14, 1, (a, b) => ({ p: place([sd * a * HW, HH / 2 + rise(a), lerp(zTop(a), -TH / 2, b)], ry), uv: [a, b] }));
      const wallBot = grid(14, 1, (a, b) => ({ p: place([sd * a * HW, -HH / 2, lerp(zTop(a), -TH / 2, b)], ry), uv: [a, b] }));
      const wallOut = grid(1, 1, (a, b) => ({ p: place([sd * HW, lerp(-HH / 2, HH / 2, a), lerp(TH / 2, -TH / 2, b)], ry), uv: [a, b] }));
      addPart(`Book_Pages_${name}`, 'Bip01_Spine2', merge([orient(wallTop, place([sd * HW / 2, 0, 0], ry)), orient(wallBot, place([sd * HW / 2, 0, 0], ry)), orient(wallOut, place([0, 0, 0], ry))]), mEdge);
    }
    // 3) rounded leather spine behind the gutter joining both boards, with raised gold bands (it is the back-most part of the book)
    const spine = grid(14, 10, (u, v) => { const a = lerp(Math.PI, 0, u), y = (v - 0.5) * (HH + 2 * OV); return { p: place([0.018 * Math.cos(a), y, -TH / 2 - BT - 0.012 * Math.sin(a)], 0), uv: [u, v] }; });
    addPart('Book_Spine', 'Bip01_Spine2', spine, mLeather);
    for (const vv of [-0.4, -0.22, 0.22, 0.4]) { const pts = []; for (let i = 0; i <= 10; i++) { const a = lerp(Math.PI, 0, i / 10); pts.push(place([0.0186 * Math.cos(a), vv * HH, -TH / 2 - BT - 0.0126 * Math.sin(a)], 0)); } addPart(`Book_Band_${vv}`, 'Bip01_Spine2', tube(pts, () => [0.0014, 0.0014], [0, 1, 0], 6), mGold); }
    { const z = -TH / 2 - BT - 0.0136, P = (x, y) => place([x, y, z], 0), r = () => [0.0015, 0.0015];   // V6.7: small gilt ankh on the spine
      addPart('Book_Ankh_Stem', 'Bip01_Spine2', tube([P(0, -0.052), P(0, -0.022)], r, [0, 0, 1], 6), mGold);
      addPart('Book_Ankh_Bar', 'Bip01_Spine2', tube([P(-0.011, -0.023), P(0.011, -0.023)], r, [0, 0, 1], 6), mGold);
      const loop = []; for (let i = 0; i <= 24; i++) { const a = i / 24 * Math.PI * 2; loop.push(P(0.0075 * Math.sin(a), -0.009 - 0.013 * Math.cos(a))); }
      addPart('Book_Ankh_Loop', 'Bip01_Spine2', tube(loop, r, [0, 0, 1], 6), mGold); }
    // 4) silk ribbon bookmark: lies in the gutter from the top and hangs below the bottom edge (a clear 'this side is up' cue)
    { const pts = []; for (let i = 0; i <= 12; i++) { const t = i / 12, y = lerp(HH / 2 - 0.004, -HH / 2 - 0.06, t); pts.push(place([0.0012 * Math.sin(t * 7), y, zTop(0.02) + 0.0018 - 0.003 * Math.max(0, t - 0.9)], 0)); } addPart('Book_Ribbon', 'Bip01_Spine2', tube(pts, () => [0.0028, 0.0010], [0, 0, 1], 4), mRibbon); }
    // IK for each arm (helpers are defined above)
    for (const [side, sd] of [['L', 1], ['R', -1]]) {
      const nU = `Bip01_${side}_UpperArm`, nF = `Bip01_${side}_Forearm`, nH = `Bip01_${side}_Hand`;
      const S = jpos(nU), E = jpos(nF), W = jpos(nH), l1 = len(sub(E, S)), l2 = len(sub(W, E));
      const T = place([sd * (HW + 0.07), -HH * 0.40, -TH / 2 - BT - 0.02], -sd * th);   // wrists at the outer lower sides: the hands hold the book by its edges
      const d = Math.min(len(sub(T, S)), l1 + l2 - 1e-3), dirST = norm(sub(T, S));
      const a = (l1 * l1 - l2 * l2 + d * d) / (2 * d), hh = Math.sqrt(Math.max(0, l1 * l1 - a * a));
      let p = [sd * 0.55, -1, -0.15]; p = norm(sub(p, scl(dirST, dot(p, dirST))));
      const E2 = add(add(S, scl(dirST, a)), scl(p, hh));
      const u0 = norm(sub(E, S)), f0 = norm(sub(W, E)), u1 = norm(sub(E2, S)), f1 = norm(sub(T, E2));
      const R1 = fromTo(u0, u1); const f0r = (() => { const q = R1, v = f0; const t = [0, 0, 0]; const qv = [q[0], q[1], q[2]]; const uv = cross(qv, v), uuv = cross(qv, uv); return add(v, add(scl(uv, 2 * q[3]), scl(uuv, 2))); })();
      const R2 = fromTo(f0r, f1);
      const nodeU = J(nU), nodeF = J(nF);
      const WU = rotM(nodeU.getWorldMatrix()), WF = rotM(nodeF.getWorldMatrix()), WP = rotM(nodeU.getParentNode().getWorldMatrix());
      const WU2 = qmul(R1, WU), WF2 = qmul(qmul(R2, R1), WF);
      nodeU.setRotation(qn(qmul(qinv(WP), WU2)));
      nodeF.setRotation(qn(qmul(qinv(WU2), WF2)));
    }
  }

  if (C.lookDown) { pitchBone('Bip01_Neck', C.lookDown * 0.35); pitchBone('Head', C.lookDown * 0.65); }   // V6.3: he reads: the whole head tilts toward the book, eyes and glasses go with it; the renderer's idle motion is applied on top of this rest pose


  const groomRoots = [];
  if (C.ageFace) {                                           // V6.5: older bone structure (hollow cheeks/temples/eye sockets, brow ridge) and hair that hugs the skull instead of standing out in a big wavy mass. Millimetres/centimetres on the mesh; morph targets are deltas so they keep working
    const iG = invert(G); const gau = (dx, dy, sg) => Math.exp(-(dx * dx + dy * dy) / (2 * sg * sg));
    let gid = 0; const hairFlag = [];
    for (const prim of mesh.listPrimitives()) {
      const P = prim.getAttribute('POSITION'), UV = prim.getAttribute('TEXCOORD_0'), isHead = prim.getMaterial()?.getName() === 'm005_head';
      for (let i = 0; i < P.getCount(); i++, gid++) {
        const v = V[gid]; if (v.dom !== 'Head') continue;
        const [x, y, z] = v.p, ax = Math.abs(x), sx = Math.sign(x) || 1; let nx = x, nz = z, dz = 0, dx = 0, moved = false;
        if (isHead && UV && C.hairShrink) {                    // hair surfaces of the head mesh (by UV zone): pull toward the head axis
          const [u, w] = UV.getElement(i, []), px = u * 1024, py = w * 1024;
          const hair = (((px < 335 || px > 690) && py > 565) || py > 880) && !((px - 245) ** 2 + (py - 650) ** 2 < 58 ** 2) && !((px - 785) ** 2 + (py - 650) ** 2 < 58 ** 2);
          hairFlag[gid] = hair;
          if (hair && y > 1.43) { const k = C.hairShrink * smooth(1.43, 1.52, y); nx = x * (1 - k); nz = cz + (z - cz) * (1 - k * 0.8); moved = true; }
        }
        if (z >= cz + 0.015) {
          dz -= 0.0080 * gau(ax - 0.046, y - (eyeY - 0.055), 0.021); dx -= sx * 0.0032 * gau(ax - 0.046, y - (eyeY - 0.055), 0.021);   // hollow cheeks
          dz -= 0.0048 * gau(ax - 0.066, y - (eyeY + 0.012), 0.02);   // temples
          dz -= 0.0036 * gau(ax - 0.031, y - eyeY, 0.014);            // eye sockets
          dz += 0.0048 * gau(ax - 0.031, y - (eyeY + 0.028), 0.012);  // brow ridge
          dz -= 0.0040 * gau(ax - 0.028, y - (eyeY - 0.075), 0.016);  // nasolabial hollow
          if (dz !== 0 || dx !== 0) moved = true;
        }
        if (!moved) continue;
        P.setElement(i, apply(iG, [nx + dx, y, nz + dz]));
      }
    }
    if (C.cutHair) {                                           // V6.6: no messy hair around the ears and neck. The hair of this model is only a texture on the skull surface (deleting triangles leaves the head hollow), so the UV triangles below the cut line are exported and textures_v6.py repaints them as clean skin
      let g0 = 0; const yCut = eyeY - 0.04, tris = [];
      const clean = (g) => { const [x, y, z] = V[g].p; return hairFlag[g] && (y < yCut || (Math.abs(x) > 0.056 && y > eyeY - 0.075 && y < eyeY + 0.016 && z > cz - 0.05 && z < cz + 0.012)); };   // below the cut line, or in the zone around the ear
      for (const prim of mesh.listPrimitives()) {
        const n = prim.getAttribute('POSITION').getCount(), idx = prim.getIndices(), UV = prim.getAttribute('TEXCOORD_0');
        if (idx && UV && prim.getMaterial()?.getName() === 'm005_head') {
          const arr = idx.getArray();
          for (let t = 0; t < arr.length; t += 3) { const q3 = [arr[t], arr[t + 1], arr[t + 2]]; if (q3.every((q) => clean(g0 + q))) tris.push(q3.flatMap((q) => UV.getElement(q, []))); }
        }
        g0 += n;
      }
      fs.writeFileSync(`${BUILD}/${tag}_hairskin_tris.json`, JSON.stringify(tris));
      for (let g = 0; g < V.length; g++) { if (!hairFlag[g] || clean(g)) continue; const [x, y, z] = V[g].p; groomRoots[g] = y > eyeY - 0.04 && y < edgeY(Math.atan2(x, z - cz)) + 0.006 && (z < cz + 0.035 || Math.abs(x) > 0.062); }
      console.log(`cutHair: ${tris.length} triangles to repaint as skin`);
    }
  }

  if (C.groom) {                                             // V6.7: ONE continuous moustache and real strand geometry for the grey hair, all from one silver palette
    let seed = 67; const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
    const lin = (c) => c.map((x) => Math.pow(x, 2.2));
    const greys = [[0.50, 0.49, 0.47], [0.62, 0.61, 0.585], [0.72, 0.71, 0.685], [0.82, 0.81, 0.785]].map((c, i) => mat(`silver_hair_${i}`, { color: [...lin(c), 1], rough: 0.62 }));
    const bins = () => greys.map(() => ({ pos: [], uv: [], idx: [] }));
    const strand = (b, pts, nrm, w) => {                     // tapered ribbon lying along pts
      const base = b.pos.length / 3, n = pts.length;
      pts.forEach((p, i) => { const T = norm(sub(pts[Math.min(n - 1, i + 1)], pts[Math.max(0, i - 1)])), S = norm(cross(T, nrm)), h = w * (1 - 0.85 * i / (n - 1)) / 2;
        b.pos.push(...add(p, scl(S, h)), ...sub(p, scl(S, h))); b.uv.push(0, i / (n - 1), 1, i / (n - 1)); });
      for (let i = 0; i < n - 1; i++) { const a = base + i * 2; b.idx.push(a, a + 1, a + 2, a + 1, a + 3, a + 2); }
    };
    // final head mesh positions
    const Q = []; for (const prim of mesh.listPrimitives()) { const P = prim.getAttribute('POSITION'); for (let i = 0; i < P.getCount(); i++) Q.push(apply(G, P.getElement(i, []))); }
    const front = TRI.filter((t) => t.every((i) => V[i].dom === 'Head') && Q[t[0]][2] > cz && Q[t[0]][1] > eyeY - 0.12 && Q[t[0]][1] < eyeY - 0.02 && Math.abs(Q[t[0]][0]) < 0.07);
    const surfZ = (x, y) => { let best = -9; for (const t of front) { const [a, b, c] = t.map((i) => Q[i]); const d = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1]); if (Math.abs(d) < 1e-12) continue;
        const l1 = ((b[1] - c[1]) * (x - c[0]) + (c[0] - b[0]) * (y - c[1])) / d, l2 = ((c[1] - a[1]) * (x - c[0]) + (a[0] - c[0]) * (y - c[1])) / d, l3 = 1 - l1 - l2;
        if (l1 >= -1e-4 && l2 >= -1e-4 && l3 >= -1e-4) best = Math.max(best, l1 * a[2] + l2 * b[2] + l3 * c[2]); } return best > -9 ? best : cz + 0.08; };
    // moustache outline: x in [-HW, HW]; one unbroken shape, full under the nose, tapering to soft downturned tips
    const HW = 0.041, k = (x) => clamp(Math.abs(x) / HW, 0, 1);
    const top = (x) => eyeY + C.stacheY - 0.0105 * Math.pow(k(x), 1.7);
    const bot = (x) => eyeY + C.stacheY - 0.0170 - 0.0036 * Math.pow(k(x), 1.5) + 0.0095 * Math.pow(k(x), 4);   // top and bottom edges meet at the tips: rounded, tapered ends
    const thick = (x, v) => 0.0016 + 0.0046 * Math.pow(Math.sin(Math.PI * clamp(0.08 + 0.84 * v, 0, 1)), 0.8) * (1 - 0.75 * k(x) * k(x));
    const at = (x, y, extra = 0) => { const v = clamp((top(x) - y) / Math.max(1e-4, top(x) - bot(x)), 0, 1); return [x, y, surfZ(x, y) + thick(x, v) + extra]; };
    addPart('Moustache', 'Head', grid(48, 10, (u, v) => { const x = lerp(-HW, HW, u) * 0.96; const y = lerp(top(x) - 0.0008, bot(x) + 0.0012, v); return { p: at(x, y, -0.0006), uv: [u, v] }; }),
      mat('moustache_base', { color: [...lin([0.58, 0.57, 0.545]), 1], rough: 0.8 }));
    const mb = bins();
    for (let n = 0; n < 2100; n++) {
      let x = (rnd() * 2 - 1) * HW; let y = lerp(top(x), bot(x) + 0.004, Math.pow(rnd(), 1.1));
      const L = 0.006 + 0.007 * rnd(), pts = [], flow = Math.tanh(x / 0.011), g = (rnd() - 0.5) * 0.3;
      for (let i = 0; i < 5; i++) { const t = i / 4, xx = clamp(x + L * (0.85 * flow + g) * t, -HW * 1.04, HW * 1.04); const yy = clamp( y - L * (0.62 - 0.25 * k(x)) * t * (0.6 + 0.4 * t), bot(xx) - 0.0006, top(xx) + 0.0004); pts.push(at(xx, yy, 0.0002 + 0.0007 * rnd() * t)); }
      strand(mb[Math.floor(rnd() * 4)], pts, [0, 0, 1], 0.00055);
    }
    mb.forEach((b, i) => addPart(`Moustache_Strands_${i}`, 'Head', b, greys[i]));
    // hair: strands rooted on the hair triangles of the scalp below the turban, combed back and down
    const hb = bins(); const hairT = [];
    for (const t of TRI) { if (!t.every((i) => groomRoots[i])) continue; const [a, b, c] = t.map((i) => Q[i]); const cr = cross(sub(b, a), sub(c, a)); const A = len(cr) / 2; if (A > 0) hairT.push({ a, b, c, n: norm(cr), A }); }
    const total = hairT.reduce((s2, t) => s2 + t.A, 0); let count = 0;
    for (const t of hairT) {
      const want = t.A / total * 5200;
      for (let m = 0; m < Math.floor(want) + (rnd() < want % 1 ? 1 : 0); m++) {
        let r1 = rnd(), r2 = rnd(); if (r1 + r2 > 1) { r1 = 1 - r1; r2 = 1 - r2; }
        const p0 = add(t.a, add(scl(sub(t.b, t.a), r1), scl(sub(t.c, t.a), r2)));
        const out = norm([p0[0], 0, p0[2] - cz]); let nrm = dot(t.n, out) < 0 ? scl(t.n, -1) : t.n;
        let d = [0, -0.75, -0.65]; d = norm(sub(d, scl(nrm, dot(d, nrm))));
        const L = 0.008 + 0.010 * rnd(), j2 = (rnd() - 0.5) * 0.35;
        const pts = [0, 1, 2, 3].map((i) => { const q = i / 3; return add(add(p0, scl(nrm, 0.0007 + 0.0022 * q * (0.4 + rnd() * 0.3))), add(scl(d, L * q), [j2 * L * q * q, 0, 0])); });
        strand(hb[Math.floor(rnd() * 4)], pts, nrm, 0.0005); count++;
      }
    }
    hb.forEach((b, i) => { if (b.idx.length) addPart(`Hair_Strands_${i}`, 'Head', b, greys[i]); });
    console.log(`groom: ${hairT.length} scalp triangles, ${count} hair strands, 1 moustache`);
  }

  // ------------------------------------------------------------------ textures, framing, write
  for (const m of root.listMaterials()) {
    const f = m.getName() === C.head ? `${tag}_head` : m.getName() === C.body ? `${tag}_body` : null;
    if (f) m.getBaseColorTexture().setImage(fs.readFileSync(`${BUILD}/${f}.webp`));
    if (C.silverHair && m.getName() === 'm005_opacity') m.getBaseColorTexture().setImage(fs.readFileSync(`${BUILD}/${tag}_opacity.webp`));   // V6.4: hair cards recoloured to natural silver
  }
  root.listScenes()[0].setExtras({ ...(root.listScenes()[0].getExtras() || {}), egyptFrame: C.frame, standIn: { forCharacter: tag, note: 'Derived from Microsoft Rocketbox (MIT). Face geometry is the generic Rocketbox base: NOT an original character design.' } });
  for (const e of root.listExtensionsUsed()) if (e.extensionName === 'EXT_meshopt_compression') e.dispose();
  doc.createExtension(EXTMeshoptCompression).setRequired(true).setEncoderOptions({ method: EXTMeshoptCompression.EncoderMethod.QUANTIZE });
  const outDir = `${HERE}../../frontend/public/avatars/characters/${tag}/assets`; fs.mkdirSync(outDir, { recursive: true });
  await io.write(`${outDir}/standin.glb`, doc);
  console.log('wrote', tag, (fs.statSync(`${outDir}/standin.glb`).size / 1024).toFixed(0) + ' KB');
}
