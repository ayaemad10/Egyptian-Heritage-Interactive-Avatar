// TEST DOUBLE for vendor/talking-avatar/renderer.ts (three.js is not installed in the build sandbox).
// It keeps the real renderer's public contract and records what the REAL TalkingAvatar library asks it to draw.
export type MorphTargetMap = Record<string, string | string[]>;
export type Mode = "speaking" | "listening" | "thinking";

interface MockState { created: number; disposed: number; loads: { url: string; bytes: number }[]; frames: { t: number; top: string; sum: number; mode: string }[] }
const w = window as unknown as { __mock: MockState };
w.__mock ??= { created: 0, disposed: 0, loads: [], frames: [] };

export class AvatarRenderer {
  private raf = 0;
  private canvas = document.createElement("canvas");
  private dead = false;
  constructor(container: HTMLElement, getFrame: () => { visemes: Record<string, number>; mode: Mode }) {
    w.__mock.created += 1;
    container.appendChild(this.canvas);
    const tick = () => {
      if (this.dead) return;
      const f = getFrame();
      let top = ""; let max = 0.05; let sum = 0;
      for (const [k, v] of Object.entries(f.visemes)) { sum += v; if (v > max) { max = v; top = k; } }
      w.__mock.frames.push({ t: performance.now(), top, sum, mode: f.mode });
      this.raf = requestAnimationFrame(tick);
    };
    this.raf = requestAnimationFrame(tick);
  }
  setExpressionProfile(_p: unknown): void { /* the mock draws nothing */ }
  async load(url: string, _map?: MorphTargetMap): Promise<void> {
    const res = await fetch(url);
    const buf = await res.arrayBuffer();
    const magic = String.fromCharCode(...new Uint8Array(buf, 0, 4));
    if (!res.ok || magic !== "glTF") throw new Error(`mock renderer: ${url} is not a GLB`);
    w.__mock.loads.push({ url, bytes: buf.byteLength });
  }
  dispose(): void {
    this.dead = true;
    cancelAnimationFrame(this.raf);
    this.canvas.remove();
    w.__mock.disposed += 1;
  }
}
