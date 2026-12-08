import { useEffect, useRef, useState } from "react";
import type { Strings } from "../../data/strings";
import { useSpeechRecognition, type MicError } from "../../hooks/useSpeechRecognition";
import type { AnswerLanguage, Lang } from "../../types";

interface Props { t: Strings; disabled: boolean; uiLang: Lang; answerLang: AnswerLanguage; onAnswerLang: (l: AnswerLanguage) => void; onSend: (text: string) => void; onMicStart: () => void }

const MIC_MESSAGE: Record<MicError, keyof Strings> = {
  unsupported: "micUnsupported", denied: "micDenied", "no-speech": "micNoSpeech",
  "no-device": "micNoDevice", network: "micNetwork", other: "micOther",
};

export function Composer({ t, disabled, uiLang, answerLang, onAnswerLang, onSend, onMicStart }: Props) {
  const [draft, setDraft] = useState("");
  const [micLang, setMicLang] = useState<Lang>(uiLang);
  const [fromMic, setFromMic] = useState(false);
  const area = useRef<HTMLTextAreaElement>(null);
  const mic = useSpeechRecognition((text) => {
    setDraft((d) => (d.trim() ? `${d.trim()} ${text}` : text)); // recognised text goes into the editable box, never straight to the server
    setFromMic(true);
    area.current?.focus();
  });

  useEffect(() => setMicLang(answerLang === "auto" ? uiLang : answerLang), [uiLang, answerLang]);

  const submit = () => {
    const text = draft.trim();
    if (!text || disabled) return;
    onSend(text);
    setDraft("");
    setFromMic(false);
  };

  return (
    <div className="composer">
      {mic.listening && <p className="mic-live" role="status">{t.listening} {mic.interim && <span dir="auto">{mic.interim}</span>}</p>}
      {fromMic && !mic.listening && <p className="mic-hint">{t.reviewHint}</p>}
      {mic.error && <p className="mic-error" role="alert">{t[MIC_MESSAGE[mic.error]] as string}</p>}
      <div className="composer-row">
        <textarea
          ref={area} dir="auto" rows={2} value={draft} placeholder={t.placeholder} aria-label={t.placeholder}
          onChange={(e) => { setDraft(e.target.value); setFromMic(false); }}
          onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) { e.preventDefault(); submit(); } }}
        />
        <div className="composer-actions">
          <button type="button" className="btn-send" onClick={submit} disabled={disabled || !draft.trim()}>{t.send}</button>
          <button
            type="button" className={`btn-mic${mic.listening ? " is-rec" : ""}`}
            aria-pressed={mic.listening}
            onClick={() => { if (mic.listening) mic.stop(); else { onMicStart(); mic.start(micLang); } }}
          >
            {mic.listening ? t.micStop : t.mic}
          </button>
        </div>
      </div>
      <div className="composer-meta">
        <label>
          <span>{t.micLang}</span>{" "}
          <select value={micLang} onChange={(e) => setMicLang(e.target.value as Lang)} disabled={mic.listening}>
            <option value="ar">العربية (ar-EG)</option>
            <option value="en">English (en-US)</option>
          </select>
        </label>
        <label>
          <span>{t.answerLang}</span>{" "}
          <select value={answerLang} onChange={(e) => onAnswerLang(e.target.value as AnswerLanguage)}>
            <option value="auto">{t.langAuto}</option>
            <option value="ar">{t.arabic}</option>
            <option value="en">{t.english}</option>
          </select>
        </label>
        <small>{t.privacy}</small>
      </div>
    </div>
  );
}
