// Usage: npm run inspect:glb -- path/to/model.glb [more.glb ...]     Exit code 1 when any model fails.
// Validates what the avatar engine and the lip-sync need. It checks STRUCTURE (rig, scale, orientation, morph targets, textures);
// it cannot judge whether a face looks Egyptian or whether the visemes look right: that needs eyes (docs/MANUAL_TEST_CHECKLIST.md).
import { NodeIO } from "@gltf-transform/core";
import { EXTMeshoptCompression, EXTTextureWebP, KHRMeshQuantization, KHRMaterialsSpecular, KHRTextureTransform } from "@gltf-transform/extensions";
import { MeshoptDecoder } from "meshoptimizer";
import fs from "node:fs";

const OCULUS = ["viseme_sil", "viseme_PP", "viseme_FF", "viseme_TH", "viseme_DD", "viseme_kk", "viseme_CH", "viseme_SS", "viseme_nn", "viseme_RR", "viseme_aa", "viseme_E", "viseme_I", "viseme_O", "viseme_U"];
const ARKIT = ["jawOpen", "eyeBlinkLeft", "eyeBlinkRight", "browInnerUp", "mouthSmileLeft", "mouthSmileRight"];
await MeshoptDecoder.ready;
const io = new NodeIO().registerExtensions([EXTMeshoptCompression, EXTTextureWebP, KHRMeshQuantization, KHRMaterialsSpecular, KHRTextureTransform]).registerDependencies({ "meshopt.decoder": MeshoptDecoder });

let failed = 0;
for (const file of process.argv.slice(2)) {
  const checks = []; const ck = (name, ok, detail = "") => checks.push({ name, ok, detail });
  try {
    const head = fs.readFileSync(file).subarray(0, 12);
    ck("GLB container (magic 'glTF', version 2)", head.toString("latin1", 0, 4) === "glTF" && head.readUInt32LE(4) === 2);
    const doc = await io.read(file); const root = doc.getRoot();
    const skin = root.listSkins()[0]; const joints = skin?.listJoints() ?? []; const jn = joints.map((j) => j.getName());
    ck("one skinned humanoid rig", !!skin && joints.length >= 40, `${joints.length} joints`);
    const need = ["Head", "Bip01_Neck", "Bip01_LEye", "Bip01_REye", "Bip01_L_UpperArm", "Bip01_R_UpperArm", "Bip01_L_Hand", "Bip01_R_Hand", "Bip01_Spine2"];
    const missing = need.filter((n) => !jn.includes(n)); ck("required bones present (head, neck, eyes, arms, hands, spine)", !missing.length, missing.join(","));
    const names = new Set(); let faceMeshes = 0;
    for (const m of root.listMeshes()) { const t = m.getExtras()?.targetNames; if (Array.isArray(t) && t.length) { faceMeshes++; t.forEach((x) => names.add(x)); } }
    const mv = OCULUS.filter((n) => !names.has(n)); ck("all 15 Oculus visemes", !mv.length, mv.join(","));
    const ma = ARKIT.filter((n) => !names.has(n)); ck("ARKit shapes used by the engine (jawOpen, eyeBlinkL/R, browInnerUp, smile)", !ma.length, ma.join(","));
    ck("morph targets on the face mesh", faceMeshes >= 1, `${names.size} distinct targets`);
    // scale + orientation from the bind pose: head/eye joints in metres, face towards +Z
    const w = (n) => joints[jn.indexOf(n)]?.getWorldMatrix?.();
    const eye = w("Bip01_LEye"), neck = w("Bip01_Neck"), hand = w("Bip01_L_Hand");
    if (eye && neck) {
      ck("scale: eyes at a human height (1.3-1.9 m)", eye[13] > 1.3 && eye[13] < 1.9, `eye y = ${eye[13].toFixed(2)} m`);
      ck("orientation: upright (Y up) with the head above the neck", eye[13] > neck[13]);
      ck("orientation: facing +Z (eyes in front of the neck)", eye[14] > neck[14] - 0.02, `eye z ${eye[14].toFixed(3)} vs neck z ${neck[14].toFixed(3)}`);
    } else ck("scale/orientation joints readable", false);
    void hand;
    const mats = root.listMaterials(); const tex = root.listTextures();
    ck("PBR materials", mats.length > 0, `${mats.length} materials`);
    ck("textures embedded", tex.length > 0 && tex.every((t) => t.getImage()?.length > 0), `${tex.length} textures`);
    const stand = root.listScenes()[0]?.getExtras()?.standIn;
    ck("provenance declared (standIn note) or original", true, stand ? "STAND-IN (not an original design)" : "no stand-in marker");
  } catch (e) { ck("readable glTF 2.0", false, String(e).slice(0, 160)); }
  const bad = checks.filter((c) => !c.ok); if (bad.length) failed++;
  console.log(`\n${bad.length ? "FAIL" : "PASS"}  ${file}`);
  for (const c of checks) console.log(`  ${c.ok ? "ok  " : "FAIL"} ${c.name}${c.detail ? `  [${c.detail}]` : ""}`);
}
process.exit(failed ? 1 : 0);
