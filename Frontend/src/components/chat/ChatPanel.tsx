import { useEffect, useRef } from "react";
import { getCharacter } from "../../data/characters";
import type { Strings } from "../../data/strings";
import type { Lang } from "../../types";
import type { AssistantStatus, ChatMessage } from "../../types";
import { SourcesList } from "./SourcesList";

interface Props {
  messages: ChatMessage[]; status: AssistantStatus; t: Strings; note: string | null; voiceFailed: boolean; onRetryVoice: () => void;
  lang: Lang; onReplay: (m: ChatMessage) => void; onRetry: (m: ChatMessage) => void; onPick: (q: string) => void;
}

export function ChatPanel({ messages, status, t, note, voiceFailed, onRetryVoice, lang, onReplay, onRetry, onPick }: Props) {
  const endRef = useRef<HTMLDivElement>(null);
  useEffect(() => { endRef.current?.scrollIntoView({ block: "end", behavior: "smooth" }); }, [messages.length, status]);

  return (
    <div className="log" role="log" aria-live="polite">
      {messages.length === 0 && (
        <div className="empty">
          <h2>{t.emptyTitle}</h2>
          <p>{t.emptyBody}</p>
          <div className="starters">
            {t.starters.map((q) => <button key={q} type="button" className="chip" onClick={() => onPick(q)}>{q}</button>)}
          </div>
        </div>
      )}
      {messages.map((m) => (
        <article key={m.id} className={`msg msg-${m.role}`}>
          {m.role === "assistant" && m.character && <p className="msg-by">{t.presentedBy} {getCharacter(m.character).name[lang]}</p>}
          {m.role === "assistant" && m.found === false && <p className="msg-flag">{m.limitation ? t.limitationNote : t.notFound}</p>}
          <p className="msg-text" dir="auto">{m.text}</p>
          {m.role === "assistant" && m.translatedQuery && <p className="msg-xlat">{t.translatedAs}: <span dir="rtl">{m.translatedQuery}</span></p>}
          {m.role === "error" && m.retryQuestion && <button type="button" className="btn-quiet" onClick={() => onRetry(m)}>{t.retry}</button>}
          {m.role === "assistant" && <SourcesList message={m} t={t} />}
          {m.role === "assistant" && (
            <button type="button" className="btn-quiet replay" onClick={() => onReplay(m)}>{t.replay}</button>
          )}
        </article>
      ))}
      {status === "thinking" && <p className="msg msg-wait" role="status">{t.thinking}</p>}
      {note && (
        <p className={`note${voiceFailed ? " note-error" : ""}`} role={voiceFailed ? "alert" : "status"}>
          {note}{voiceFailed && <> <button type="button" className="btn-quiet" onClick={onRetryVoice}>{t.retryVoice}</button></>}
        </p>
      )}
      <div ref={endRef} />
    </div>
  );
}
