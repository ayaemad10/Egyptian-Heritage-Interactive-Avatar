// Verifies that the edited GLBs kept the rig and the lip-sync/blink morph targets of the original base model.
import { io } from './lib.mjs';
const base = await io.read('../../frontend/public/avatars/male.glb');
const mt = (doc) => { const m = doc.getRoot().listMeshes().find((m) => m.getExtras()?.targetNames); return m.getExtras().targetNames; };
const bt = mt(base), bj = base.getRoot().listSkins()[0].listJoints().map((j) => j.getName());
const need = ['viseme_aa', 'viseme_PP', 'viseme_O', 'jawOpen', 'eyeBlinkLeft', 'eyeBlinkRight'];
console.log('base morph targets:', bt.length, '| required present in base:', need.every((n) => bt.includes(n)));
for (const c of ['egyptian_craftsman', 'egyptian_craftswoman', 'egyptian_historian']) {
  const d = await io.read(`../../frontend/public/avatars/characters/${c}/assets/standin.glb`);
  const t = mt(d), j = d.getRoot().listSkins()[0].listJoints().map((x) => x.getName());
  const head = d.getRoot().listNodes().find((n) => n.getName() === 'Head');
  console.log(c.padEnd(22), 'targets identical:', JSON.stringify(t) === JSON.stringify(bt), '| required:', need.every((n) => t.includes(n)), '| base joints all kept:', bj.every((n) => j.includes(n)), '| Head bone rot', head.getRotation().map((x) => +x.toFixed(3)).join(','));
}
