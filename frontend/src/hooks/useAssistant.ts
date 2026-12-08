import { useCallback, useEffect, useRef, useState, type RefObject } from "react";
import type { AvatarController } from "../components/avatar/AvatarStage";
import type { CharacterConfig } from "../data/characters";
import type { Strings } from "../data/strings";
import { cleanForSpeech, detectLanguage, splitIntoChunks } from "../services/speechText";
import { localTts as local, TtsError, type PlaybackHandle } from "../services/tts";
import type { PreparedClip } from "../vendor/talking-avatar";
import { ApiError, askZakera } from "../services/zakeraApi";
import type { AnswerLanguage, AssistantStatus, ChatMessage } from "../types";
import type { ConversationsApi } from "./useConversations";

interface Options {
  avatarRef: RefObject<AvatarController>;
  character: CharacterConfig;
  conversations: ConversationsApi;
  /** Language the ANSWER must be in; "auto" = the language of the question. Independent of the UI language and of the character. */
  answerLang: AnswerLanguage;
  volume: number;
  muted: boolean;
  t: Strings;
}

const LOOKAHEAD = 2; // chunks synthesised and analysed ahead of the one being played
const uid = () => (crypto.randomUUID ? crypto.randomUUID() : `${Date.now()}-${Math.random().toString(16).slice(2)}`);

/**
 * The conversation flow: question -> Zakera -> show answer -> clean text -> TTS -> avatar plays it -> idle.
 * Every asynchronous step checks `run`, so a new question, a replay, "stop" or an avatar switch cancels whatever
 * was in flight and two answers can never overlap.
 */
export function useAssistant(opts: Options) {
  const messages: ChatMessage[] = opts.conversations.active.messages;
  const [status, setStatus] = useState<AssistantStatus>("idle");
  const [note, setNote] = useState<string | null>(null);
  const [voiceFailed, setVoiceFailed] = useState(false);
  const run = useRef(0);
  const abort = useRef<AbortController | null>(null);
  const playback = useRef<PlaybackHandle | null>(null);
  const o = useRef(opts);
  o.current = opts;

  const halt = useCallback(() => {
    run.current += 1;
    abort.current?.abort();
    abort.current = null;
    playback.current?.cancel();
    playback.current = null;
    o.current.avatarRef.current?.stop();
    o.current.avatarRef.current?.setStatus("listening");
  }, []);

  const stop = useCallback(() => { halt(); setStatus("idle"); }, [halt]);

  /**
   * Speaks the COMPLETE answer, once, in order: clean -> split into sentence chunks -> synthesise on the server with the selected
   * character's voice -> decode + lip-sync-analyse each chunk (prepare) -> schedule it right after the previous one on the audio clock.
   * Synthesis and analysis run up to LOOKAHEAD chunks ahead of playback, so there is no silence between sentences, and the mouth
   * events of every chunk come from that chunk's real decoded audio. If real audio cannot be produced the answer text stays on screen,
   * the failure is shown and the user can retry: there is NO approximate-animation / browser-voice substitute that could be mistaken for lip sync.
   */
  const speakAnswer = useCallback(async (answer: string, myRun: number) => {
    const alive = () => run.current === myRun;
    const { t, avatarRef } = o.current;
    const { text } = cleanForSpeech(answer);
    if (!text) { setStatus("idle"); return; }
    const lang = detectLanguage(text);
    const chunks = splitIntoChunks(text);
    const ctrl = new AbortController();
    abort.current = ctrl;
    const fail = (why: string) => { if (alive()) { setNote(why); setVoiceFailed(true); } };
    setVoiceFailed(false);
    setStatus("preparing");
    try {
      const localState = await local.state(lang, ctrl.signal);
      if (!alive()) return;
      if (localState !== "ready") { fail(localState === "unavailable" ? t.ttsUnavailable : t.noServerVoice); return; }
      // The server resolves the voice from character + language (voice_profiles.py); the page never holds voice ids or keys.
      const ch = o.current.character;
      const prepared: Promise<PreparedClip | null>[] = [];
      const kick = (i: number) => {
        if (i >= chunks.length || i in prepared) return;
        const p = local.synthesize(chunks[i], lang, undefined, ch.gender, ctrl.signal, ch.id).then((blob) => avatarRef.current!.prepare(blob));
        p.catch(() => {}); // handled when that chunk is awaited; this only prevents an unhandled rejection
        prepared[i] = p;
      };
      for (let i = 0; i <= LOOKAHEAD; i += 1) kick(i);
      const plays: Promise<void>[] = [];
      for (let i = 0; i < chunks.length; i += 1) {
        const clip = await prepared[i];
        if (!alive()) return;
        if (!clip) return;                                    // stopped while this chunk was being prepared
        kick(i + LOOKAHEAD + 1);
        // At most two clips are queued on the audio clock at any time: the next one is always already scheduled behind the current one.
        if (i >= 2) await plays[i - 2];
        if (!alive()) return;
        plays.push(avatarRef.current!.play(clip, () => { if (alive()) { setNote(null); setStatus("speaking"); } }));
      }
      await Promise.all(plays);                               // the last chunk really finishes before we report "done"
      if (alive()) avatarRef.current?.stop();                 // mouth back to neutral right after the last sample
    } catch (e) {
      if (!alive() || (e as Error).name === "AbortError") return;
      console.warn("Server TTS failed:", e instanceof TtsError ? `${e.code}/${e.category ?? "-"}` : e);
      avatarRef.current?.stop();                              // a partially played answer must not leave a half-open mouth or queued audio
      fail(e instanceof TtsError ? `${t.ttsFailed} (${e.code})` : t.ttsFailed);
    } finally {
      if (alive()) setStatus("idle");
    }
  }, []);

  /** `retryOf`: the id of an error message being retried. The original user message is already in the history, so it is not added twice. */
  const send = useCallback(async (question: string, retryOf?: string) => {
    halt();
    const myRun = run.current;
    const ctrl = new AbortController();
    abort.current = ctrl;
    const { t, avatarRef, conversations, character, answerLang } = o.current;
    const convId = conversations.active.id;                 // the conversation id is also the RAG session id: it survives character and language changes
    setNote(null);
    setVoiceFailed(false);
    if (retryOf) conversations.remove(convId, retryOf);
    else conversations.append(convId, { id: uid(), role: "user", text: question });
    setStatus("thinking");
    avatarRef.current?.setStatus("thinking");
    void avatarRef.current?.unlock().catch(() => {}); // the click that sent the question allows audio later
    try {
      const r = await askZakera(question, convId, ctrl.signal, { language: answerLang });
      if (run.current !== myRun) return;
      conversations.append(convId, {
        id: uid(), role: "assistant", text: r.answer, sources: r.sources, references: r.references, found: r.found, mode: r.mode,
        character: character.id, answerLanguage: r.answer_language, translatedQuery: r.translated_query, limitation: r.limitation,
      });
      avatarRef.current?.setStatus("listening");
      await speakAnswer(r.answer, myRun);
    } catch (e) {
      if (run.current !== myRun) return;
      avatarRef.current?.setStatus("listening");
      const kind = e instanceof ApiError ? e.kind : "other";
      const text = kind === "unreachable" ? t.errUnreachable : kind === "cors" ? t.errCors : kind === "not_ready" ? t.errNotReady : t.errGeneric;
      conversations.append(convId, { id: uid(), role: "error", text, retryQuestion: question });
      setStatus("idle");
    }
  }, [halt, speakAnswer]);

  const retry = useCallback((message: ChatMessage) => {
    if (message.role === "error" && message.retryQuestion) void send(message.retryQuestion, message.id);
  }, [send]);

  const replay = useCallback((message: ChatMessage) => {
    halt();
    void o.current.avatarRef.current?.unlock().catch(() => {});
    void speakAnswer(message.text, run.current);
  }, [halt, speakAnswer]);

  /** Retries the voice for the latest answer after a voice failure (the answer text is already on screen). */
  const retryVoice = useCallback(() => {
    const last = [...o.current.conversations.active.messages].reverse().find((m) => m.role === "assistant");
    if (last) { halt(); void o.current.avatarRef.current?.unlock().catch(() => {}); void speakAnswer(last.text, run.current); }
  }, [halt, speakAnswer]);

  /** Starts a new conversation (the previous one stays in the history). */
  const clear = useCallback(() => {
    halt();
    o.current.conversations.create();
    setNote(null);
    setStatus("idle");
  }, [halt]);

  useEffect(() => halt, [halt]); // cancel everything on unmount

  return { messages, status, note, voiceFailed, retryVoice, send: (q: string) => send(q), retry, replay, stop, clear };
}
