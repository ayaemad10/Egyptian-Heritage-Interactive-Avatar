import { useEffect, useRef, useState } from "react";
import { AvatarStage, type AvatarController } from "./components/avatar/AvatarStage";
import { AudioControls } from "./components/chat/AudioControls";
import { ChatPanel } from "./components/chat/ChatPanel";
import { Composer } from "./components/chat/Composer";
import { Diagnostics } from "./components/chat/Diagnostics";
import { CharacterSwitcher } from "./components/character/CharacterSwitcher";
import { ConversationList } from "./components/history/ConversationList";
import { DEFAULT_CHARACTER, getCharacter, isCharacterId, type CharacterId, type ModelStatus } from "./data/characters";
import { STR } from "./data/strings";
import { useAssistant } from "./hooks/useAssistant";
import { useConversations } from "./hooks/useConversations";
import { useServiceHealth } from "./hooks/useServiceHealth";
import { BrowserSpeechProvider } from "./services/tts";
import type { AnswerLanguage, Lang } from "./types";

const ANSWER_LANG_KEY = "zakera.answerLang";
const CHARACTER_KEY = "zakera.character";
/** The saved speaker if it is still a valid registered character, otherwise the default. The chat opens directly: there is no selection screen. */
const readCharacter = (): CharacterId => {
  try { const v = localStorage.getItem(CHARACTER_KEY); return isCharacterId(v) ? v : DEFAULT_CHARACTER; } catch { return DEFAULT_CHARACTER; }
};
const readAnswerLang = (): AnswerLanguage => {
  try { const v = localStorage.getItem(ANSWER_LANG_KEY); return v === "ar" || v === "en" ? v : "auto"; } catch { return "auto"; }
};

export default function App() {
  const [uiLang, setUiLang] = useState<Lang>(() => (navigator.language.toLowerCase().startsWith("en") ? "en" : "ar"));
  const [answerLang, setAnswerLangState] = useState<AnswerLanguage>(readAnswerLang);
  const [characterId, setCharacterId] = useState<CharacterId>(readCharacter);
  const [volume, setVolume] = useState(0.9);
  const [muted, setMuted] = useState(false);
  const [browserArabic, setBrowserArabic] = useState(false);
  const [modelNow, setModelNow] = useState<ModelStatus | "checking">("checking");
  const avatarRef = useRef<AvatarController>(null);
  const t = STR[uiLang];

  const conversations = useConversations();
  const character = getCharacter(characterId);
  const a = useAssistant({ avatarRef, character, conversations, answerLang, volume, muted, t });
  const health = useServiceHealth();

  const setAnswerLang = (v: AnswerLanguage) => { setAnswerLangState(v); try { localStorage.setItem(ANSWER_LANG_KEY, v); } catch { /* storage blocked: the choice lasts for this page */ } };

  useEffect(() => {
    document.documentElement.lang = uiLang;
    document.documentElement.dir = uiLang === "ar" ? "rtl" : "ltr";
  }, [uiLang]);

  useEffect(() => { void new BrowserSpeechProvider().supports("ar").then(setBrowserArabic); }, []);

  const busy = a.status === "thinking" || a.status === "preparing";
  const voiceLabel = health.tts?.languages.includes("ar") ? t.localVoice : browserArabic ? t.browserVoice : t.noVoiceShort;
  const voiceOk = voiceLabel !== t.noVoiceShort;
  // Stops audio and lip sync, then switches speaker. The conversation (and its id = the RAG session id) is untouched.
  const choose = (id: CharacterId) => { a.stop(); setCharacterId(id); try { localStorage.setItem(CHARACTER_KEY, id); } catch { /* storage blocked: the choice lasts for this page */ } };

  return (
    <div className="app">
      <header className="top">
        <div className="brand">
          <h1 className="cartouche">{t.title}</h1>
          <p>{t.subtitle}</p>
        </div>
        <div className="top-actions">
          <button type="button" className="btn-quiet" onClick={() => setUiLang(uiLang === "ar" ? "en" : "ar")}>{t.language}</button>
        </div>
      </header>

      <main className="stage">
        <section className="chat" aria-label="chat">
          <ConversationList api={conversations} t={t} lang={uiLang} onBeforeChange={a.stop} />
          <ChatPanel messages={a.messages} status={a.status} t={t} lang={uiLang} note={a.note} voiceFailed={a.voiceFailed}
                     onRetryVoice={a.retryVoice} onReplay={a.replay} onRetry={a.retry} onPick={a.send} />
          <CharacterSwitcher value={characterId} lang={uiLang} t={t} onChange={choose} />
          <Composer t={t} uiLang={uiLang} answerLang={answerLang} onAnswerLang={setAnswerLang} disabled={busy} onSend={a.send} onMicStart={a.stop} />
        </section>

        <section className="side" aria-label={t.avatar}>
          <AvatarStage ref={avatarRef} character={character} volume={volume} muted={muted} t={t}
                       speaking={a.status === "speaking"} thinking={busy} onModelStatus={(_, s) => setModelNow(s)} />
          <p className="state" role="status" data-state={a.status}>{character.name[uiLang]} — {t[a.status]}</p>
          <AudioControls volume={volume} muted={muted} status={a.status} t={t} onVolume={setVolume} onMute={setMuted} onStop={a.stop} />
        </section>
      </main>

      <Diagnostics zakera={health.zakera} tts={health.tts} browserArabic={browserArabic} uiLang={uiLang}
                   character={character} modelStatus={modelNow} answerLang={answerLang}
                   onRefresh={() => void health.refresh()} />

      <footer className="foot">
        <span className={`dot ${health.zakera?.ok ? "on" : "off"}`}>{t.svcKnowledge}: {health.zakera?.ok ? t.ok : t.down}</span>
        <span className={`dot ${voiceOk ? "on" : "off"}`}>{t.svcVoice}: {voiceLabel}</span>
        <button type="button" className="btn-quiet" onClick={() => void health.refresh()}>↻</button>
      </footer>
    </div>
  );
}
