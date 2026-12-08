import { CHARACTERS, type CharacterId } from "../../data/characters";
import type { Strings } from "../../data/strings";
import type { Lang } from "../../types";

interface Props { value: CharacterId; lang: Lang; t: Strings; onChange: (id: CharacterId) => void; disabled?: boolean }

/**
 * The speaker selector, part of the chat (above the text box): three equal cards, portrait + name + role. It never changes the question,
 * the answer text, the conversation or the RAG session; it only changes avatar, voice and expression. Radio inputs keep it keyboard accessible.
 */
export function CharacterSwitcher({ value, lang, t, onChange, disabled }: Props) {
  return (
    <fieldset className="speakers" disabled={disabled}>
      <legend>{t.chooseSpeaker}</legend>
      {CHARACTERS.map((c) => (
        <label key={c.id} className={`speaker${value === c.id ? " is-on" : ""}`} data-character={c.id}>
          <input type="radio" name="character" value={c.id} checked={value === c.id} onChange={() => onChange(c.id)} />
          <img src={c.thumbnail} alt="" width={72} height={72} />
          <span className="speaker-text">
            <span className="speaker-name">{c.name[lang]}</span>
            <span className="speaker-title">{c.title[lang]}</span>
          </span>
          <span className="speaker-check" aria-hidden="true">{value === c.id ? "✓" : ""}</span>
        </label>
      ))}
    </fieldset>
  );
}
