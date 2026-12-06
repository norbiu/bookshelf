import { ro } from "../../i18n/ro";
import { newDraftKey, type AuthorDraft } from "./authors";

/** Ordered list of author names. Editing a linked name unlinks it, so it is resolved again. */
export function AuthorsField({
  value,
  onChange,
}: {
  value: AuthorDraft[];
  onChange: (value: AuthorDraft[]) => void;
}) {
  const update = (index: number, name: string) =>
    onChange(value.map((d, i) => (i === index ? { key: d.key, name } : d)));
  const move = (index: number, delta: number) => {
    const next = [...value];
    const [item] = next.splice(index, 1);
    if (item) next.splice(index + delta, 0, item);
    onChange(next);
  };

  return (
    <fieldset className="authors-field">
      <legend>{ro.book.authors}</legend>
      <ol>
        {value.map((draft, index) => (
          <li key={draft.key} className="authors-field__row">
            <input
              aria-label={ro.form.authorName(index + 1)}
              value={draft.name}
              onChange={(e) => update(index, e.target.value)}
              autoComplete="off"
            />
            {(draft.id || draft.createNew) && (
              <span className="tag">{draft.id ? ro.form.selectedAuthor : ro.form.newAuthor}</span>
            )}
            <div className="authors-field__buttons">
              <button type="button" className="icon-button" aria-label={ro.form.moveUp}
                disabled={index === 0} onClick={() => move(index, -1)}>↑</button>
              <button type="button" className="icon-button" aria-label={ro.form.moveDown}
                disabled={index === value.length - 1} onClick={() => move(index, 1)}>↓</button>
              <button type="button" className="icon-button" aria-label={ro.form.removeAuthor}
                onClick={() => onChange(value.filter((_, i) => i !== index))}>×</button>
            </div>
          </li>
        ))}
      </ol>
      <button type="button" className="button button--secondary"
        onClick={() => onChange([...value, { key: newDraftKey(), name: "" }])}>
        + {ro.form.addAuthor}
      </button>
    </fieldset>
  );
}
