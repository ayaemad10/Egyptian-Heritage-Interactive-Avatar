import type { Strings } from "../../data/strings";
import type { ConversationsApi } from "../../hooks/useConversations";
import type { Lang } from "../../types";

interface Props { api: ConversationsApi; t: Strings; lang: Lang; onBeforeChange: () => void }

export function ConversationList({ api, t, lang, onBeforeChange }: Props) {
  const fmt = new Intl.DateTimeFormat(lang === "ar" ? "ar-EG" : "en-GB", { dateStyle: "medium", timeStyle: "short" });
  return (
    <details className="history">
      <summary>{t.history} ({api.list.length})</summary>
      <button type="button" className="btn-quiet" onClick={() => { onBeforeChange(); api.create(); }}>{t.newConv}</button>
      <ul>
        {api.list.map((c) => (
          <li key={c.id} className={c.id === api.active.id ? "is-active" : undefined}>
            <button type="button" className="hist-open" aria-current={c.id === api.active.id} onClick={() => { if (c.id !== api.active.id) { onBeforeChange(); api.select(c.id); } }}>
              <span className="hist-title" dir="auto">{c.title || t.untitled}</span>
              <small>{fmt.format(c.updatedAt)} · {c.messages.length}</small>
            </button>
            <button type="button" className="btn-quiet hist-del" aria-label={`${t.deleteConv}: ${c.title || t.untitled}`} onClick={() => { onBeforeChange(); api.del(c.id); }}>×</button>
          </li>
        ))}
      </ul>
      <small>{api.persisted ? t.localOnly : t.persistFail}</small>
    </details>
  );
}
