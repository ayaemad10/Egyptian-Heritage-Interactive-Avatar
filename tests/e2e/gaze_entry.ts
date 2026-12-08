// REAL renderer (three.js + the project's AvatarRenderer, not the mock) driving the real Youssef GLB with his registry expression profile.
import { AvatarRenderer } from "../../frontend/src/vendor/talking-avatar/renderer.ts";
import { getCharacter } from "../../frontend/src/data/characters.ts";
type Mode = "speaking" | "listening" | "thinking";
const q = new URLSearchParams(location.search);
let mode: Mode = "listening";
const r = new AvatarRenderer(document.getElementById("c")!, () => ({ visemes: {}, mode }));
(window as any).__set = (m: Mode) => { mode = m; };
(window as any).__gaze = () => r.debugGaze();
await r.load(q.get("url")!, {});
r.setExpressionProfile(getCharacter(q.get("id") as any).expression);
(window as any).__ready = true;
