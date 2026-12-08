import type { Lang } from "../types";
import { TTS_URL } from "./config.ts";

/**
 * Speech output is split in two kinds so a future engine only has to implement one of them:
 *  - "audio" providers return a WAV/MP3 Blob. The avatar plays it, so the mouth is driven by the real audio.
 *  - "playback" providers (browser speechSynthesis) play the sound themselves. The page cannot capture that audio,
 *    so the avatar can only show an approximate, NOT audio-synchronised mouth animation.
 */
export interface AudioTtsProvider {
  kind: "audio";
  id: string;
  supports(lang: Lang, signal?: AbortSignal): Promise<boolean>;
  /** `character` selects the server-side voice profile (character + language); an explicit voiceId still wins. */
  synthesize(text: string, lang: Lang, voiceId: string | undefined, gender: "female" | "male" | undefined, signal?: AbortSignal, character?: string): Promise<Blob>;
}

export interface PlaybackHandle { done: Promise<void>; cancel(): void }

export interface PlaybackTtsProvider {
  kind: "playback";
  id: string;
  supports(lang: Lang): Promise<boolean>;
  speak(text: string, lang: Lang, volume: number, onStart: () => void): PlaybackHandle;
}

export interface LocalVoice {
  id: string; name: string; language: string; provider: string;
  locale?: string; gender?: string;
  /** "untested" until the server really synthesised with it. Being listed does NOT mean the voice works. */
  synthesis?: "untested" | "ok" | "failed"; last_error?: string | null;
}
export type LocalTtsState = "ready" | "unavailable" | "no_voice";

export interface FailedAttempt { voice: string; provider: string; category: string; message: string }

/** A synthesis request failed. `code`/`category` come from the service (see tts-service/app.py) or are client-side ("unreachable", "client_timeout", "bad_audio"). */
export class TtsError extends Error {
  code: string;
  category?: string;
  status?: number;
  attempts?: FailedAttempt[];
  constructor(message: string, code: string, category?: string, status?: number, attempts?: FailedAttempt[]) {
    super(message);
    this.name = "TtsError";
    this.code = code; this.category = category; this.status = status; this.attempts = attempts;
  }
}

/** What the last real synthesis did. Never contains the spoken text (privacy): only its length. */
export interface SynthesisReport {
  ok: boolean; at: number; lang: Lang; chars: number;
  requestedVoice?: string; actualVoice?: string; provider?: string; locale?: string; fallback?: boolean; failedAttempts?: number;
  errorCode?: string; errorCategory?: string; message?: string;
}
let lastSynthesis: SynthesisReport | null = null;
const synthesisListeners = new Set<(r: SynthesisReport) => void>();
export const getLastSynthesis = () => lastSynthesis;
export function subscribeSynthesis(fn: (r: SynthesisReport) => void): () => void { synthesisListeners.add(fn); return () => { synthesisListeners.delete(fn); }; }
function reportSynthesis(r: SynthesisReport) { lastSynthesis = r; synthesisListeners.forEach((fn) => fn(r)); }
/** test helper */
export function resetSynthesisReport() { lastSynthesis = null; }

/** Identify the audio container from its first bytes. */
export function sniffAudio(head: Uint8Array): "wav" | "mp3" | null {
  if (head.length >= 4 && String.fromCharCode(head[0], head[1], head[2], head[3]) === "RIFF") return "wav";
  if (head.length >= 3 && String.fromCharCode(head[0], head[1], head[2]) === "ID3") return "mp3";
  if (head.length >= 2 && head[0] === 0xff && (head[1] & 0xe0) === 0xe0) return "mp3";    // raw MPEG frame sync
  return null;
}

export const SYNTH_TIMEOUT_MS = 60_000;   // above the server's worst case (3 voices x retries); a hung request must not leave the UI loading forever

/** Abort when the caller aborts OR after `ms`. Works on Node 18+/all browsers (no AbortSignal.any). */
export function linkSignal(parent: AbortSignal | undefined, ms: number) {
  const ctrl = new AbortController();
  let timedOut = false;
  const onAbort = () => ctrl.abort();
  if (parent) { if (parent.aborted) ctrl.abort(); else parent.addEventListener("abort", onAbort, { once: true }); }
  const timer = setTimeout(() => { timedOut = true; ctrl.abort(); }, ms);
  return { signal: ctrl.signal, timedOut: () => timedOut, dispose: () => { clearTimeout(timer); parent?.removeEventListener("abort", onAbort); } };
}

/** Local service in tts-service/ (POST /tts, GET /voices). */
export class LocalTtsProvider implements AudioTtsProvider {
  kind = "audio" as const;
  id = "local-service";
  private cache: { at: number; voices: LocalVoice[] } | null = null;
  private lastRequestFailed = false;
  private timeoutMs: number;
  constructor(timeoutMs: number = SYNTH_TIMEOUT_MS) { this.timeoutMs = timeoutMs; }

  async voices(signal?: AbortSignal): Promise<LocalVoice[]> {
    if (this.cache && Date.now() - this.cache.at < 15_000) return this.cache.voices;
    try {
      const res = await fetch(`${TTS_URL}/voices`, { signal });
      const voices: LocalVoice[] = res.ok ? await res.json() : [];
      this.lastRequestFailed = !res.ok;
      this.cache = { at: Date.now(), voices: Array.isArray(voices) ? voices : [] };
    } catch (e) {
      if ((e as Error).name === "AbortError") throw e;       // a cancelled check is not "the service is down"
      this.lastRequestFailed = true;
      this.cache = { at: Date.now(), voices: [] };
    }
    return this.cache.voices;
  }

  forgetCache() { this.cache = null; this.lastRequestFailed = false; }

  async state(lang: Lang, signal?: AbortSignal): Promise<LocalTtsState> {
    const voices = await this.voices(signal);
    if (this.lastRequestFailed) return "unavailable";
    return voices.some((v) => v.language === lang) ? "ready" : "no_voice";
  }

  async supports(lang: Lang, signal?: AbortSignal) {
    return (await this.state(lang, signal)) === "ready";
  }

  async synthesize(text: string, lang: Lang, voiceId: string | undefined, gender: "female" | "male" | undefined, signal?: AbortSignal, character?: string): Promise<Blob> {
    const link = linkSignal(signal, this.timeoutMs);
    const base = { at: Date.now(), lang, chars: text.length, requestedVoice: voiceId };
    const fail = (err: TtsError): never => {
      reportSynthesis({ ...base, ok: false, errorCode: err.code, errorCategory: err.category, message: err.message, failedAttempts: err.attempts?.length });
      throw err;
    };
    try {
      let res: Response;
      try {
        res = await fetch(`${TTS_URL}/tts`, {
          method: "POST",
          // JSON.stringify keeps real Unicode and fetch encodes string bodies as UTF-8: nothing is URL-encoded or escaped by hand.
          headers: { "Content-Type": "application/json; charset=utf-8", Accept: "audio/mpeg, audio/wav, application/json" },
          body: JSON.stringify({ text, language: lang, voice_id: voiceId ?? null, gender: gender ?? null, ...(character ? { character } : {}) }),
          signal: link.signal,
        });
      } catch (e) {
        if (signal?.aborted) throw e;                                          // cancelled by the caller: not a failure, report nothing
        if (link.timedOut()) return fail(new TtsError("The voice service took too long to answer", "client_timeout", "timeout"));
        this.forgetCache();                                                    // service probably went away: re-check next time
        return fail(new TtsError("Cannot reach the voice service", "unreachable", "network"));
      }
      if (!res.ok) {
        let d: { code?: string; message?: string; category?: string; attempts?: FailedAttempt[] } = {};
        try { const j = await res.json(); d = typeof j?.detail === "object" && j.detail ? j.detail : { message: String(j?.detail ?? "") }; } catch { /* not JSON */ }
        return fail(new TtsError(d.message || `TTS service returned HTTP ${res.status}`, d.code || `http_${res.status}`, d.category, res.status, d.attempts));
      }
      let blob: Blob;
      try { blob = await res.blob(); } catch (e) {
        if (signal?.aborted) throw e;
        return fail(new TtsError(link.timedOut() ? "The voice service took too long to answer" : "The audio download was interrupted", link.timedOut() ? "client_timeout" : "network", link.timedOut() ? "timeout" : "network"));
      }
      if (blob.size < 100) return fail(new TtsError("The voice service returned an empty audio file", "empty_audio", "empty_audio", res.status));
      const kind = sniffAudio(new Uint8Array(await blob.slice(0, 4).arrayBuffer()));
      if (!kind) return fail(new TtsError("The voice service did not return a WAV or MP3 file", "bad_audio", "invalid_audio", res.status));
      reportSynthesis({
        ...base, ok: true,
        actualVoice: res.headers.get("X-TTS-Voice") ?? undefined, provider: res.headers.get("X-TTS-Provider") ?? undefined,
        locale: res.headers.get("X-TTS-Locale") ?? undefined, fallback: res.headers.get("X-TTS-Fallback") === "1",
        failedAttempts: Number(res.headers.get("X-TTS-Failed-Attempts") ?? 0),
      });
      return blob; // the exact bytes received are what the avatar plays: no re-encoding anywhere
    } finally {
      link.dispose();
    }
  }
}

/** One shared instance so the conversation hook and the diagnostics panel see the same cache and the same reports. */
export const localTts = new LocalTtsProvider();

const LOCALE: Record<Lang, string> = { ar: "ar-EG", en: "en-US" };

/** Browser speechSynthesis fallback. Quality, voices and the privacy model depend on the browser/OS. */
export class BrowserSpeechProvider implements PlaybackTtsProvider {
  kind = "playback" as const;
  id = "browser-speech-synthesis";

  private async voiceFor(lang: Lang): Promise<SpeechSynthesisVoice | null> {
    if (typeof speechSynthesis === "undefined") return null;
    let voices = speechSynthesis.getVoices();
    if (!voices.length) {
      voices = await new Promise<SpeechSynthesisVoice[]>((resolve) => {
        const timer = window.setTimeout(() => resolve(speechSynthesis.getVoices()), 800);
        speechSynthesis.addEventListener("voiceschanged", () => { window.clearTimeout(timer); resolve(speechSynthesis.getVoices()); }, { once: true });
      });
    }
    const exact = voices.find((v) => v.lang.toLowerCase() === LOCALE[lang].toLowerCase());
    return exact ?? voices.find((v) => v.lang.toLowerCase().startsWith(lang)) ?? null;
  }

  async supports(lang: Lang) {
    return (await this.voiceFor(lang)) !== null;
  }

  speak(text: string, lang: Lang, volume: number, onStart: () => void): PlaybackHandle {
    const utterance = new SpeechSynthesisUtterance(text);
    utterance.lang = LOCALE[lang];
    utterance.volume = volume;
    let finish: () => void = () => {};
    let cancelled = false;
    const done = new Promise<void>((resolve) => { finish = resolve; });
    this.voiceFor(lang).then((voice) => {
      if (cancelled) return; // cancel() arrived while the voice list was still loading
      if (voice) utterance.voice = voice;
      utterance.onstart = onStart;
      utterance.onend = () => finish();
      utterance.onerror = () => finish();
      speechSynthesis.cancel();
      speechSynthesis.speak(utterance);
    }).catch((e) => { console.warn("speechSynthesis failed:", e); finish(); }); // never leave the UI waiting forever
    return { done, cancel: () => { cancelled = true; speechSynthesis.cancel(); finish(); } };
  }
}

export interface TtsHealth { ok: boolean; languages: string[]; providers: { id: string; available: boolean; detail: string }[]; lastSynthesis?: { ok: boolean; voice?: string | null; error?: string | null } | null }

export async function ttsHealth(signal?: AbortSignal): Promise<TtsHealth> {
  try {
    const res = await fetch(`${TTS_URL}/health`, { signal });
    if (!res.ok) return { ok: false, languages: [], providers: [] };
    const d = await res.json();
    return { ok: d.status === "ok", languages: d.languages ?? [], providers: d.providers ?? [], lastSynthesis: d.last_synthesis ?? null };
  } catch {
    return { ok: false, languages: [], providers: [] };
  }
}
