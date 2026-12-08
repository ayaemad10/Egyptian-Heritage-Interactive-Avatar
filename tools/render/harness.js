import * as THREE from "three";
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";
import { MeshoptDecoder } from "three/examples/jsm/libs/meshopt_decoder.module.js";

// Offline portrait renderer used to VERIFY the character models (stand-in GLBs) and to make the selector thumbnails.
// ?url=<glb>&view=face|bust|body&yaw=<deg>&morph=<name:weight,...>
const q = new URLSearchParams(location.search);
const renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true, alpha: false });
renderer.setSize(q.get("w") ? +q.get("w") : 640, q.get("h") ? +q.get("h") : 640);
renderer.outputColorSpace = THREE.SRGBColorSpace;
document.body.style.margin = "0"; document.body.appendChild(renderer.domElement);
const scene = new THREE.Scene(); scene.background = new THREE.Color(q.get("bg") || "#16264a");
scene.add(new THREE.HemisphereLight(0xffffff, 0x445566, 1.6));
const key = new THREE.DirectionalLight(0xfff2dd, 2.2); key.position.set(1.2, 2.2, 3); scene.add(key);
const fill = new THREE.DirectionalLight(0xaaccff, 0.8); fill.position.set(-2, 1, 2); scene.add(fill);
const loader = new GLTFLoader(); loader.setMeshoptDecoder(MeshoptDecoder);
loader.load(q.get("url"), (g) => {
  const root = g.scene; scene.add(root);
  const frame = (g.scene.userData && g.scene.userData.egyptFrame) || g.parser.json.scenes?.[0]?.extras?.egyptFrame || { height: 0.55, width: 0.46, faceY: 0.4 };
  const view = q.get("view") || "bust";
  const yaw = (+q.get("yaw") || 0) * Math.PI / 180;
  root.rotation.y = yaw;
  for (const pair of (q.get("morph") || "").split(",").filter(Boolean)) {
    const [n, w] = pair.split(":");
    root.traverse((o) => { if (o.morphTargetDictionary && n in o.morphTargetDictionary) o.morphTargetInfluences[o.morphTargetDictionary[n]] = +w; });
  }
  root.updateMatrixWorld(true);
  const cam = new THREE.PerspectiveCamera(view === "body" ? 30 : 24, 1, 0.05, 20);
  const eyeY = 1.58;
  const H = view === "book" ? 0.36 : view === "portrait" ? 0.5 : view === "face" ? 0.34 : view === "bust" ? 0.62 : 1.9;
  const cy = view === "book" ? 1.3 : view === "portrait" ? 1.575 : view === "face" ? 1.58 : view === "bust" ? 1.38 : 1.0;
  const dist = (H / 2) / Math.tan(cam.fov * Math.PI / 360) * 1.05;
  if (view === "book") { const pz = 0.22; root.rotation.y = 0; cam.position.set(pz * 0 + dist * Math.sin(yaw), cy, pz + dist * Math.cos(yaw)); cam.lookAt(0, cy, pz); }
  else { cam.position.set(0, cy, dist); cam.lookAt(0, cy, 0); }
  renderer.render(scene, cam);
  document.title = "done";
}, undefined, (e) => { document.title = "error:" + (e.message || e); });
