import { VisemeDetector } from "../../frontend/src/vendor/talking-avatar/visemeDetector";
import { parseVisemeModel } from "../../frontend/src/vendor/talking-avatar/visemeModel";
import { buildSegments, mouthAt, isSpeakingAt } from "../../frontend/src/vendor/talking-avatar/coarticulation";

/** Same analysis path as TalkingAvatar.speak(): decode -> mono -> VisemeDetector -> segments -> mouthAt(t). No renderer involved. */
(window as any).analyse = async (wavUrl: string, modelUrl: string) => {
  const model = parseVisemeModel(await (await fetch(modelUrl)).arrayBuffer());
  const ctx = new AudioContext();
  const buf = await ctx.decodeAudioData(await (await fetch(wavUrl)).arrayBuffer());
  const mono = new Float32Array(buf.length);
  for (let c = 0; c < buf.numberOfChannels; c++) { const ch = buf.getChannelData(c); for (let i = 0; i < mono.length; i++) mono[i] += ch[i] / buf.numberOfChannels; }
  const events: { id: number; ms: number }[] = [];
  const det = new VisemeDetector(model, buf.sampleRate, 0, (e) => events.push(e));
  const chunk = Math.round(buf.sampleRate * 0.1);
  for (let i = 0; i < mono.length; i += chunk) det.push(mono.subarray(i, i + chunk));
  det.flush();
  const segs = buildSegments(events);
  const dur = buf.duration * 1000, peak: Record<string, number> = {}; let active = 0, n = 0, speaking = 0; const used = new Set<string>();
  for (let t = 0; t < dur + 1200; t += 20) {
    const w = mouthAt(segs, t); const sum = Object.values(w).reduce((a, b) => a + b, 0); n++;
    if (sum > 0.08) active++; if (isSpeakingAt(events, t)) speaking++;
    for (const [k, v] of Object.entries(w)) { peak[k] = Math.max(peak[k] ?? 0, v); if (v > 0.25) used.add(k); }
  }
  const tail = mouthAt(segs, dur + 1200); const tailSum = Object.values(tail).reduce((a, b) => a + b, 0);
  return { durationMs: Math.round(dur), events: events.length, activeFraction: +(active / n).toFixed(2), speakingFraction: +(speaking / n).toFixed(2), distinctVisemes: [...used].sort(), peak: Object.fromEntries(Object.entries(peak).map(([k, v]) => [k, +v.toFixed(2)])), mouthAtRestAfterClip: tailSum < 0.01 };
};
