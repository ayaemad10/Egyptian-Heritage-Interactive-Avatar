// one-off: extract the hair/lash alpha texture (material m005_opacity) of the base male model so textures_v6.py can recolour it for the craftsman
import { io } from './lib.mjs'; import fs from 'fs';
const d = await io.read('../../frontend/public/avatars/male.glb');
const m = d.getRoot().listMaterials().find((x) => x.getName() === 'm005_opacity');
const t = m.getBaseColorTexture(); fs.writeFileSync('work/orig/m005_opacity.' + (t.getMimeType() === 'image/png' ? 'png' : 'webp'), t.getImage());
console.log('saved', t.getMimeType(), t.getImage().length);
