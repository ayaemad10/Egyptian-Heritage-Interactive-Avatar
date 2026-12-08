import type { Strings } from "../../data/strings";
import { safeHref } from "../../services/safeUrl";
import type { ChatMessage } from "../../types";

export function SourcesList({ message, t }: { message: ChatMessage; t: Strings }) {
  const sources = message.sources ?? [];
  const refs = message.references ?? [];
  if (message.found === false) return null; // nothing was retrieved, so nothing is cited
  if (!sources.length) return <p className="no-sources">{t.noSources}</p>;
  return (
    <details className="sources">
      <summary>{t.sources} ({sources.length}) · {refs.length} {t.foundRefs}</summary>
      <p className="found-flag">{t.sourcesFound}</p>
      <ol>
        {sources.map((s) => {
          const href = s.url ? safeHref(s.url) : null;
          return (
            <li key={s.id} value={s.n}>
              <span dir="auto">{s.title || s.id}</span>
              <dl className="src-meta">
                {s.publisher && <><dt>{t.publisher}</dt><dd dir="auto">{s.publisher}</dd></>}
                {s.date && <><dt>{t.date}</dt><dd>{s.date}</dd></>}
                {s.url && <><dt>URL</dt><dd>{href ? <a href={href} target="_blank" rel="noreferrer noopener">{t.openSource}</a> : <span dir="ltr">{s.url}</span>}</dd></>}
              </dl>
            </li>
          );
        })}
      </ol>
      {refs.length > 0 && (
        <details className="refs">
          <summary>{t.showRefs}</summary>
          <ul>{refs.map((r) => <li key={r.n} dir="auto">[{r.n}] {t.craftRef}: {r.craft}{r.governorate ? ` · ${t.governorate}: ${r.governorate}` : ""}{r.section ? ` · ${t.section}: ${r.section}` : ""}</li>)}</ul>
        </details>
      )}
    </details>
  );
}
