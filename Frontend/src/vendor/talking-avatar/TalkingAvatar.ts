import { buildSegments, isSpeakingAt, mouthAt, type Segment } from "./coarticulation";
import { AvatarRenderer, type ExpressionProfile, type Mode, type MorphTargetMap } from "./renderer";
import { VisemeDetector, type VisemeEvent } from "./visemeDetector";
import { parseVisemeModel, type VisemeModel } from "./visemeModel";

// PATCHED (Zakera integration): assets are served locally from frontend/public instead of jsDelivr.
const BASE = (import.meta as unknown as { env?: { BASE_URL?: string } }).env?.BASE_URL ?? "/";

/** Locally hosted lip-sync model (frontend/public/model/viseme-model.bin). */
export const DEFAULT_MODEL_URL = `${BASE}model/viseme-model.bin`;

/**
 * The built-in 3D avatars (Microsoft Rocketbox, MIT), this package version's copies on jsDelivr. Pass one as
 * `avatarUrl`; the female one is the default. Self-host them like the model (`@interviewflowai/talking-avatar/avatars/*`).
 */
export const AVATARS = {
  female: `${BASE}avatars/female.glb`,
  male: `${BASE}avatars/male.glb`,
};

export interface TalkingAvatarOptions {
  /** Element the avatar fills. It needs a size (the canvas follows it). */
  container: HTMLElement;
  /**
   * A .glb avatar with Oculus viseme morph targets (viseme_aa, viseme_PP, …), or see `morphTargets`.
   * Default: AVATARS.female; AVATARS.male is the other built-in one.
   */
  avatarUrl?: string;
  /**
   * For avatars whose morph targets have other names: the avatar's name(s) for each standard name the SDK drives,
   * e.g. `{ viseme_PP: ["MouthClosed"], eyeBlinkLeft: "Blink_L" }`. Avatars named h_expressions.*_h are mapped
   * automatically.
   */
  morphTargets?: MorphTargetMap;
  /** Where to load the lip-sync model (viseme-model.bin) from. Default: DEFAULT_MODEL_URL. */
  modelUrl?: string;
  /**
   * How long an attached stream is delayed before it plays, in ms. The model hears each sound this long before
   * the listener does, so the mouth can move into it in time. Lower = less latency, rougher lip sync. Default 150.
   */
  streamDelayMs?: number;
  /** Errors from background work (avatar loading, audio analysis). Default: console.error. */
  onError?: (error: Error) => void;
}

const DEFAULT_STREAM_DELAY_MS = 150;
const SPEAK_START_MS = 50; // scheduling margin before a clip starts
const HISTORY_MS = 5000; // viseme events kept behind the playhead (coarticulation looks back up to ~250 ms)
const STREAM_GAP_S = 0.02; // a jump this big in captured audio time restarts the stream's viseme timeline
const ANALYSIS_CHUNK_S = 1; // speak(): analyse this much audio between yields to keep the page responsive

/** What the avatar does while it isn't speaking (speaking is detected from its audio). */
export type AvatarStatus = "listening" | "thinking";

// Hands the stream's audio from the audio thread to the model, in 1024-sample blocks stamped with context time.
const CAPTURE_PROCESSOR = "talking-avatar-capture";
const CAPTURE_WORKLET = `
class Capture extends AudioWorkletProcessor {
  constructor() { super(); this.block = new Float32Array(1024); this.filled = 0; this.time = 0; }
  send() {
    this.port.postMessage({ time: this.time, samples: this.block.slice(0, this.filled) });
    this.filled = 0;
  }
  process(inputs) {
    const input = inputs[0] && inputs[0][0];
    if (!input) return true;
    if (this.filled + input.length > this.block.length) this.send();
    if (this.filled === 0) this.time = currentTime;
    this.block.set(input, this.filled);
    this.filled += input.length;
    if (this.filled === this.block.length) this.send();
    return true;
  }
}
registerProcessor("${CAPTURE_PROCESSOR}", Capture);
`;

const models = new Map<string, Promise<VisemeModel>>();
function loadModel(url: string): Promise<VisemeModel> {
  let model = models.get(url);
  if (!model) {
    model = fetch(url).then((res) => {
      if (!res.ok) throw new Error(`talking-avatar: viseme model ${url}: HTTP ${res.status}`);
      return res.arrayBuffer();
    }).then(parseVisemeModel);
    model.catch(() => models.delete(url)); // let a later call retry
    models.set(url, model);
  }
  return model;
}

/** PATCHED: a decoded clip plus the mouth events computed from its real samples (see prepare()). */
export interface PreparedClip { buffer: AudioBuffer; events: VisemeEvent[]; epoch: number }

type AttachedStream = {
  source: MediaStreamAudioSourceNode;
  delay: DelayNode;
  capture: AudioWorkletNode;
  element: HTMLAudioElement;
  detector: VisemeDetector | null;
  expectedTime: number;
};

/**
 * A 3D avatar whose mouth follows any audio. Give it a container and an avatar URL, then either
 * `attachStream(mediaStream)` (live audio, e.g. WebRTC) or `speak(audio)` (a clip). The avatar plays the audio
 * itself; don't also play it elsewhere. Call those from a user gesture (or after one) so the browser allows sound.
 */
export class TalkingAvatar {
  /** Resolves when the first avatar is on screen; rejects if it fails to load. */
  readonly ready: Promise<void>;
  private readonly renderer: AvatarRenderer;
  private readonly modelUrl: string;
  private readonly streamDelayS: number;
  private readonly onError: (error: Error) => void;
  private context: AudioContext | null = null;
  private master: GainNode | null = null; // PATCHED: all output goes through this gain node (volume / mute)
  private volume = 1;
  private muted = false;
  private contextReady: Promise<AudioContext> | null = null;
  private events: VisemeEvent[] = []; // in "heard" audio-context time, ms
  private segments: Segment[] | null = null;
  private stream: AttachedStream | null = null;
  private speech: AudioBufferSourceNode | null = null;
  private sources = new Set<AudioBufferSourceNode>(); // PATCHED: every clip scheduled by play(), so stopSpeaking() can cancel a whole queue
  private queueEnd = 0; // PATCHED: audio-context time (s) at which the last scheduled clip ends: the next clip starts exactly there (gapless)
  private epoch = 0; // PATCHED: bumped only by stopSpeaking(); a clip prepared before a stop can never be played after it
  private streamToken = 0;
  private speechToken = 0;
  private status: AvatarStatus = "listening";
  private disposed = false;

  constructor(options: TalkingAvatarOptions) {
    this.modelUrl = options.modelUrl ?? DEFAULT_MODEL_URL;
    this.streamDelayS = (options.streamDelayMs ?? DEFAULT_STREAM_DELAY_MS) / 1000;
    this.onError = options.onError ?? ((error) => console.error(error));
    this.renderer = new AvatarRenderer(options.container, () => this.frameNow());
    this.ready = this.setAvatar(options.avatarUrl ?? AVATARS.female, options.morphTargets);
    this.ready.catch(() => {}); // reported through onError; awaiting `ready` is optional
    loadModel(this.modelUrl).catch((error: Error) => this.onError(error)); // warm up
  }

  /**
   * How the avatar behaves while it isn't speaking: "listening" (default) or "thinking" (e.g. while your agent is
   * generating a reply). Speaking is detected automatically from its audio and takes priority.
   */
  setStatus(status: AvatarStatus): void {
    this.status = status;
  }

  /** PATCHED (Zakera, V6.4): test hook, the renderer's eased gaze state (0 = at the user, 1 = at the book). */
  debugGaze(): { head: number; eye: number; target: number } { return this.renderer.debugGaze(); }

  /** PATCHED (Zakera): per-character resting expression and head motion. Lip sync is not affected. */
  setExpressionProfile(profile: ExpressionProfile): void {
    this.renderer.setExpressionProfile(profile);
  }

  /** Swap the avatar (with its own `morphTargets`, if it needs them). Resolves when the new one is on screen. */
  setAvatar(url: string, morphTargets?: MorphTargetMap): Promise<void> {
    return this.renderer.load(url, morphTargets).catch((error: Error) => {
      this.onError(error);
      throw error;
    });
  }

  /**
   * Lip sync a live audio stream (WebRTC, getUserMedia, captureStream…). The avatar plays it, `streamDelayMs`
   * late. Replaces any previously attached stream.
   */
  async attachStream(stream: MediaStream): Promise<void> {
    this.detachStream();
    if (!stream.getAudioTracks().length) throw new Error("talking-avatar: the stream has no audio track");
    const token = ++this.streamToken;
    const [context, model] = await Promise.all([this.audioContext(), loadModel(this.modelUrl)]);
    if (token !== this.streamToken || this.disposed) return;

    // Chrome only feeds a remote (WebRTC) stream into Web Audio while a media element is playing it.
    const element = new Audio();
    element.muted = true;
    element.srcObject = stream;
    element.play().catch(() => {});
    const source = context.createMediaStreamSource(stream);
    const delay = context.createDelay(Math.max(1, this.streamDelayS * 2));
    delay.delayTime.value = this.streamDelayS;
    source.connect(delay).connect(this.master!);
    const capture = new AudioWorkletNode(context, CAPTURE_PROCESSOR, {
      numberOfOutputs: 0, channelCount: 1, channelCountMode: "explicit", channelInterpretation: "speakers",
    });
    source.connect(capture);

    const attached: AttachedStream = { source, delay, capture, element, detector: null, expectedTime: 0 };
    capture.port.onmessage = ({ data }: MessageEvent<{ time: number; samples: Float32Array }>) => {
      if (this.stream !== attached) return;
      try {
        // (Re)start the timeline when capture begins or after a gap (e.g. the context was suspended).
        if (!attached.detector || Math.abs(data.time - attached.expectedTime) > STREAM_GAP_S) {
          attached.detector?.flush();
          const heardAtMs = (data.time + this.streamDelayS) * 1000;
          attached.detector = new VisemeDetector(model, context.sampleRate, heardAtMs, (event) => this.addEvent(event));
        }
        attached.detector.push(data.samples);
        attached.expectedTime = data.time + data.samples.length / context.sampleRate;
      } catch (error) {
        this.onError(error as Error);
      }
    };
    this.stream = attached;
  }

  /** Stop playing and lip syncing the attached stream. */
  detachStream(): void {
    this.streamToken += 1;
    const attached = this.stream;
    if (!attached) return;
    this.stream = null;
    attached.capture.port.onmessage = null;
    attached.source.disconnect();
    attached.delay.disconnect();
    attached.capture.disconnect();
    attached.element.srcObject = null;
    this.events = [];
    this.segments = null;
  }

  /**
   * PATCHED (Zakera): step 1 of speak(), usable ahead of time. Decodes the clip and runs the lip-sync network over the REAL decoded
   * samples, so the mouth events come from the audio itself, never from an estimated duration. Call it for chunk N+1 while chunk N plays.
   * Returns null when stopSpeaking() ran meanwhile (the clip is stale and must not be played).
   */
  async prepare(audio: string | ArrayBuffer | Blob): Promise<PreparedClip | null> {
    const epoch = this.epoch;
    let bytes: ArrayBuffer;
    if (typeof audio === "string") {
      const res = await fetch(audio);
      if (!res.ok) throw new Error(`talking-avatar: ${audio}: HTTP ${res.status}`);
      bytes = await res.arrayBuffer();
    } else {
      bytes = audio instanceof Blob ? await audio.arrayBuffer() : audio.slice(0); // decodeAudioData detaches it
    }
    const [context, model] = await Promise.all([this.audioContext(), loadModel(this.modelUrl)]);
    const buffer = await context.decodeAudioData(bytes);
    if (epoch !== this.epoch || this.disposed) return null;

    const mono = new Float32Array(buffer.length);
    for (let c = 0; c < buffer.numberOfChannels; c += 1) {
      const channel = buffer.getChannelData(c);
      for (let i = 0; i < mono.length; i += 1) mono[i] += channel[i] / buffer.numberOfChannels;
    }
    const clipEvents: VisemeEvent[] = [];
    const detector = new VisemeDetector(model, buffer.sampleRate, 0, (event) => clipEvents.push(event));
    const chunk = Math.round(buffer.sampleRate * ANALYSIS_CHUNK_S);
    for (let i = 0; i < mono.length; i += chunk) {
      detector.push(mono.subarray(i, i + chunk));
      await new Promise((resolve) => setTimeout(resolve)); // yield between chunks
      if (epoch !== this.epoch || this.disposed) return null;
    }
    detector.flush();
    if (epoch !== this.epoch || this.disposed) return null;
    return { buffer, events: clipEvents, epoch };
  }

  /**
   * PATCHED (Zakera): step 2 of speak(). Schedules a prepared clip on the audio clock: it starts at the end of the clip scheduled
   * before it (or ~50 ms from now when nothing is playing), and its mouth events are stamped with that SAME start time, so audio and
   * animation share one clock and consecutive chunks join without a gap. Resolves when this clip has finished or was stopped.
   */
  async play(clip: PreparedClip | null, onStart?: () => void): Promise<void> {
    const context = this.context;
    if (!clip || !context || clip.epoch !== this.epoch || this.disposed) return;
    const startAt = Math.max(context.currentTime + SPEAK_START_MS / 1000, this.queueEnd);
    for (const event of clip.events) this.addEvent({ id: event.id, ms: startAt * 1000 + event.ms });
    const source = context.createBufferSource();
    source.buffer = clip.buffer;
    source.connect(this.master!);
    const ended = new Promise<void>((resolve) => { source.onended = () => resolve(); });
    source.start(startAt);
    this.queueEnd = startAt + clip.buffer.duration;
    this.sources.add(source);
    this.speech = source;
    onStart?.();
    await ended;
    this.sources.delete(source);
    if (this.speech === source) this.speech = null;
    if (!this.sources.size) this.queueEnd = 0;
  }

  /**
   * Play a clip (URL, encoded bytes or Blob, in any format the browser decodes) with lip sync. The whole clip is
   * analysed before it starts, so the mouth anticipates every sound. Resolves when it ends or is stopped.
   */
  async speak(audio: string | ArrayBuffer | Blob, onStart?: () => void): Promise<void> { // PATCHED: stops what is playing, then prepare() + play()
    this.stopSpeaking();
    this.speechToken += 1;
    await this.play(await this.prepare(audio), onStart);
  }

  /** Stop any clip started with speak(). */
  stopSpeaking(): void {
    this.speechToken += 1;
    this.epoch += 1; // invalidates every clip prepared or scheduled before this call
    const sources = [...this.sources];
    this.sources.clear();
    this.speech = null;
    this.queueEnd = 0;
    for (const source of sources) { try { source.stop(); } catch { /* already ended */ } source.disconnect(); }
    // Clears the mouth timeline (clip and approximate animation) but never a live stream's.
    if (!this.stream) { this.events = []; this.segments = null; }
    else if (sources.length) { this.events = []; this.segments = null; }
  }

  /** PATCHED: create/resume the AudioContext. Call from a click so later playback is allowed by autoplay rules. */
  async unlockAudio(): Promise<void> {
    await this.audioContext();
  }

  /** PATCHED: output volume 0..1 (applies to clips and streams, takes effect immediately). */
  setVolume(volume: number): void {
    this.volume = Math.min(1, Math.max(0, volume));
    this.applyGain();
  }

  /** PATCHED: mute without stopping playback, so the mouth keeps moving in sync with the (silent) audio. */
  setMuted(muted: boolean): void {
    this.muted = muted;
    this.applyGain();
  }

  private applyGain(): void {
    if (this.master && this.context) this.master.gain.setTargetAtTime(this.muted ? 0 : this.volume, this.context.currentTime, 0.015);
  }

  /**
   * PATCHED: approximate mouth movement for audio the page cannot capture (e.g. browser speechSynthesis).
   * This is NOT synchronised with the sound: it only cycles plausible mouth shapes for `durationMs`.
   * Resolves when finished or when stopSpeaking() is called.
   */
  async animateApproximate(durationMs: number): Promise<void> {
    this.stopSpeaking();
    const token = ++this.speechToken;
    const context = await this.audioContext();
    if (token !== this.speechToken || this.disposed) return;
    const pattern = [1, 4, 21, 8, 6, 3, 19, 7, 11, 15]; // model viseme IDs, see coarticulation.ts
    const startMs = (context.currentTime + 0.05) * 1000;
    let t = 0;
    let i = 0;
    while (t < durationMs) {
      this.addEvent({ id: pattern[i % pattern.length], ms: startMs + t });
      t += 120 + (i % 3) * 30;
      if (i % 7 === 6) { this.addEvent({ id: 0, ms: startMs + t }); t += 140; }
      i += 1;
    }
    this.addEvent({ id: 0, ms: startMs + durationMs });
    await new Promise<void>((resolve) => {
      const timer = window.setInterval(() => {
        if (token !== this.speechToken || this.disposed || this.heardMs() >= startMs + durationMs) {
          window.clearInterval(timer);
          resolve();
        }
      }, 50);
    });
  }

  /** Release the renderer, audio and model references. The instance can't be used afterwards. */
  dispose(): void {
    if (this.disposed) return;
    this.disposed = true;
    this.stopSpeaking();
    this.detachStream();
    this.renderer.dispose();
    void this.context?.close();
  }

  private async audioContext(): Promise<AudioContext> {
    this.contextReady ??= (async () => {
      const context = new AudioContext({ latencyHint: "interactive" });
      const url = URL.createObjectURL(new Blob([CAPTURE_WORKLET], { type: "text/javascript" }));
      try {
        await context.audioWorklet.addModule(url);
      } finally {
        URL.revokeObjectURL(url);
      }
      this.master = context.createGain();
      this.master.gain.value = this.muted ? 0 : this.volume;
      this.master.connect(context.destination);
      this.context = context;
      return context;
    })();
    const context = await this.contextReady;
    if (context.state === "suspended") await context.resume();
    return context;
  }

  private addEvent(event: VisemeEvent): void {
    const { events } = this;
    let i = events.length;
    while (i > 0 && events[i - 1].ms > event.ms) i -= 1; // keep time order when clip and stream overlap
    events.splice(i, 0, event);
    // Drop history well behind the playhead, keeping the event still in effect.
    const cutoff = this.heardMs() - HISTORY_MS;
    let drop = 0;
    while (drop + 1 < events.length && events[drop + 1].ms < cutoff) drop += 1;
    if (drop) events.splice(0, drop);
    this.segments = null;
  }

  /** The audio-context time (ms) currently coming out of the speakers. */
  private heardMs(): number {
    const { context } = this;
    if (!context) return 0;
    const stamp = context.state === "running" ? context.getOutputTimestamp?.() : undefined;
    if (stamp?.contextTime && stamp.performanceTime) {
      return stamp.contextTime * 1000 + (performance.now() - stamp.performanceTime);
    }
    return (context.currentTime - (context.outputLatency || 0)) * 1000;
  }

  private frameNow(): { visemes: Record<string, number>; mode: Mode } {
    if (!this.events.length) return { visemes: {}, mode: this.status };
    const now = this.heardMs();
    this.segments ??= buildSegments(this.events);
    return { visemes: mouthAt(this.segments, now), mode: isSpeakingAt(this.events, now) ? "speaking" : this.status };
  }
}
