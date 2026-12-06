import { useState, type FormEvent } from "react";
import { Link } from "react-router";
import { ApiError, errorMessage } from "../../api/client";
import type { AuthorCollision, Book, BookInput } from "../../api/types";
import { AgeInput } from "../../components/AgeInput";
import { Dialog } from "../../components/Dialog";
import { languageOptions } from "../../i18n/languages";
import { ro } from "../../i18n/ro";
import { monthsToParts, partsToMonths, type AgeParts } from "./age";
import {
  applyChoices,
  CREATE_NEW,
  defaultChoices,
  draftsFromAuthors,
  newDraftKey,
  toAuthorRefs,
  type AuthorDraft,
  type CollisionChoices,
} from "./authors";
import { AuthorsField } from "./AuthorsField";

type AgeKey =
  | "publisher_age_min_months"
  | "publisher_age_max_months"
  | "custom_age_min_months"
  | "custom_age_max_months";
const AGE_KEYS: AgeKey[] = [
  "publisher_age_min_months",
  "publisher_age_max_months",
  "custom_age_min_months",
  "custom_age_max_months",
];

interface FormState {
  title: string;
  subtitle: string;
  isbn: string;
  publisher: string;
  publication_year: string;
  language: string;
  description: string;
  cover_url: string;
  age_source_name: string;
  age_source_url: string;
  owned: boolean;
  has_read: boolean;
  wishlist: "auto" | "true" | "false";
  ages: Record<AgeKey, AgeParts>;
  authors: AuthorDraft[];
}

function initialState(book?: Book): FormState {
  return {
    title: book?.title ?? "",
    subtitle: book?.subtitle ?? "",
    isbn: book?.isbn13 ?? "",
    publisher: book?.publisher ?? "",
    publication_year: book?.publication_year?.toString() ?? "",
    language: book?.language ?? "",
    description: book?.description ?? "",
    cover_url: book?.cover_url ?? "",
    age_source_name: book?.age_source_name ?? "",
    age_source_url: book?.age_source_url ?? "",
    owned: book?.owned ?? false,
    has_read: book?.has_read ?? false,
    wishlist: book?.wishlist_override == null ? "auto" : book.wishlist_override ? "true" : "false",
    ages: Object.fromEntries(
      AGE_KEYS.map((k) => [k, monthsToParts(book?.[k] ?? null)]),
    ) as Record<AgeKey, AgeParts>,
    authors: book ? draftsFromAuthors(book.authors) : [{ key: newDraftKey(), name: "" }],
  };
}

const blank = (value: string) => (value.trim() === "" ? null : value.trim());

type Errors = Partial<Record<string, string>>;

export function BookForm({
  book,
  submitLabel,
  onSubmit,
  onSaved,
}: {
  book?: Book;
  submitLabel: string;
  onSubmit: (input: BookInput) => Promise<Book>;
  onSaved: (book: Book) => void;
}) {
  const [state, setState] = useState<FormState>(() => initialState(book));
  const [errors, setErrors] = useState<Errors>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [duplicateId, setDuplicateId] = useState<string | null>(null);
  const [collisions, setCollisions] = useState<AuthorCollision[] | null>(null);
  const [choices, setChoices] = useState<CollisionChoices>({});
  const [saving, setSaving] = useState(false);

  const set = <K extends keyof FormState>(key: K, value: FormState[K]) =>
    setState((s) => ({ ...s, [key]: value }));
  const setAge = (key: AgeKey, value: AgeParts) =>
    setState((s) => ({ ...s, ages: { ...s.ages, [key]: value } }));

  const build = (current: FormState): { input?: BookInput; errors: Errors } => {
    const found: Errors = {};
    if (!current.title.trim()) found.title = ro.form.titleRequired;
    const ages: Partial<Record<AgeKey, number | null>> = {};
    for (const key of AGE_KEYS) {
      const result = partsToMonths(current.ages[key]);
      if (result.ok) ages[key] = result.months;
      else found[key] = result.field === "years" ? ro.form.yearsInvalid : ro.form.monthsInvalid;
    }
    const year = current.publication_year.trim();
    if (year && !/^\d{1,4}$/.test(year)) found.publication_year = ro.form.yearsInvalid;
    if (Object.keys(found).length) return { errors: found };
    return {
      errors: {},
      input: {
        title: current.title.trim(),
        subtitle: blank(current.subtitle),
        isbn: blank(current.isbn),
        publisher: blank(current.publisher),
        publication_year: year ? Number(year) : null,
        language: blank(current.language),
        description: blank(current.description),
        cover_url: blank(current.cover_url),
        age_source_name: blank(current.age_source_name),
        age_source_url: blank(current.age_source_url),
        owned: current.owned,
        has_read: current.has_read,
        wishlist_override: current.wishlist === "auto" ? null : current.wishlist === "true",
        publisher_age_min_months: ages.publisher_age_min_months ?? null,
        publisher_age_max_months: ages.publisher_age_max_months ?? null,
        custom_age_min_months: ages.custom_age_min_months ?? null,
        custom_age_max_months: ages.custom_age_max_months ?? null,
        authors: toAuthorRefs(current.authors),
      },
    };
  };

  const save = async (current: FormState) => {
    setFormError(null);
    setDuplicateId(null);
    const { input, errors: found } = build(current);
    setErrors(found);
    if (!input) {
      setFormError(ro.form.fixErrors);
      return;
    }
    setSaving(true);
    try {
      onSaved(await onSubmit(input));
    } catch (error) {
      handleError(error);
    } finally {
      setSaving(false);
    }
  };

  const handleError = (error: unknown) => {
    if (!(error instanceof ApiError)) {
      setFormError(errorMessage(error));
      return;
    }
    if (error.code === "author_name_collision" && error.details.collisions) {
      setCollisions(error.details.collisions);
      setChoices(defaultChoices(error.details.collisions));
      return;
    }
    if (error.code === "invalid_isbn") {
      setErrors({ isbn: error.message });
      setFormError(ro.form.fixErrors);
      return;
    }
    if (error.code === "duplicate_isbn") {
      setErrors({ isbn: ro.form.duplicateIsbn });
      setDuplicateId(error.details.book_id ?? null);
      return;
    }
    if (error.code === "validation_error" && error.details.fields) {
      const found: Errors = {};
      for (const field of error.details.fields) {
        const name = field.loc[1];
        if (name) found[name] = field.message;
      }
      setErrors(found);
    }
    setFormError(error.message);
  };

  const confirmCollisions = () => {
    if (!collisions) return;
    const next = { ...state, authors: applyChoices(state.authors, collisions, choices) };
    setState(next);
    setCollisions(null);
    void save(next);
  };

  const submit = (event: FormEvent) => {
    event.preventDefault();
    void save(state);
  };

  const text = (key: keyof FormState & string, label: string, props: Record<string, unknown> = {}) => (
    <div className="field">
      <label htmlFor={`b-${key}`}>{label}</label>
      <input
        id={`b-${key}`}
        value={state[key] as string}
        onChange={(e) => set(key, e.target.value as never)}
        aria-invalid={Boolean(errors[key])}
        aria-describedby={errors[key] ? `b-${key}-error` : undefined}
        {...props}
      />
      {errors[key] && <p className="field__error" id={`b-${key}-error`}>{errors[key]}</p>}
    </div>
  );

  return (
    <form className="book-form" onSubmit={submit} noValidate>
      {formError && <p className="alert alert--error" role="alert">{formError}</p>}

      {text("title", `${ro.book.title} *`, { required: true })}
      {text("subtitle", ro.book.subtitle)}
      <AuthorsField value={state.authors} onChange={(authors) => set("authors", authors)} />
      {text("isbn", ro.book.isbn, { inputMode: "numeric", autoComplete: "off" })}
      <p className="field__hint">{ro.book.isbnHint}</p>
      {duplicateId && (
        <p><Link to={`/carti/${duplicateId}`}>{ro.form.openExisting}</Link></p>
      )}
      {text("publisher", ro.book.publisher)}
      {text("publication_year", ro.book.publicationYear, { inputMode: "numeric" })}
      <div className="field">
        <label htmlFor="b-language">{ro.book.language}</label>
        <select id="b-language" value={state.language} onChange={(e) => set("language", e.target.value)}>
          <option value="">—</option>
          {languageOptions(state.language).map((l) => (
            <option key={l.code} value={l.code}>{l.label}</option>
          ))}
        </select>
        {errors.language && <p className="field__error">{errors.language}</p>}
      </div>
      {text("cover_url", ro.book.coverUrl, { type: "url", inputMode: "url" })}
      <div className="field">
        <label htmlFor="b-description">{ro.book.description}</label>
        <textarea id="b-description" rows={4} value={state.description}
          onChange={(e) => set("description", e.target.value)} />
      </div>

      <fieldset className="age-group">
        <legend>{ro.book.publisherAge}</legend>
        <div className="age-group__pair">
          <AgeInput label={ro.book.ageMin} value={state.ages.publisher_age_min_months}
            onChange={(v) => setAge("publisher_age_min_months", v)} error={errors.publisher_age_min_months} />
          <AgeInput label={ro.book.ageMax} value={state.ages.publisher_age_max_months}
            onChange={(v) => setAge("publisher_age_max_months", v)} error={errors.publisher_age_max_months} />
        </div>
        {text("age_source_name", ro.book.ageSourceName)}
        {text("age_source_url", ro.book.ageSourceUrl, { type: "url", inputMode: "url" })}
      </fieldset>

      <fieldset className="age-group">
        <legend>{ro.book.customAge}</legend>
        <p className="field__hint">{ro.book.customAgeHint}</p>
        <div className="age-group__pair">
          <AgeInput label={ro.book.ageMin} value={state.ages.custom_age_min_months}
            onChange={(v) => setAge("custom_age_min_months", v)} error={errors.custom_age_min_months} />
          <AgeInput label={ro.book.ageMax} value={state.ages.custom_age_max_months}
            onChange={(v) => setAge("custom_age_max_months", v)} error={errors.custom_age_max_months} />
        </div>
      </fieldset>

      <div className="checks">
        <label className="check">
          <input type="checkbox" checked={state.owned} onChange={(e) => set("owned", e.target.checked)} />
          {ro.book.owned}
        </label>
        <label className="check">
          <input type="checkbox" checked={state.has_read} onChange={(e) => set("has_read", e.target.checked)} />
          {ro.book.hasRead}
        </label>
      </div>
      <div className="field">
        <label htmlFor="b-wishlist">{ro.book.wishlist}</label>
        <select id="b-wishlist" value={state.wishlist}
          onChange={(e) => set("wishlist", e.target.value as FormState["wishlist"])}>
          <option value="auto">{ro.book.wishlistAuto}</option>
          <option value="true">{ro.book.wishlistInclude}</option>
          <option value="false">{ro.book.wishlistExclude}</option>
        </select>
      </div>

      <div className="form-actions">
        <button type="submit" className="button button--primary" disabled={saving}>
          {saving ? ro.common.saving : submitLabel}
        </button>
      </div>

      {collisions && (
        <Dialog
          title={ro.form.collisionTitle}
          onClose={() => setCollisions(null)}
          actions={
            <>
              <button type="button" className="button button--secondary" onClick={() => setCollisions(null)}>
                {ro.common.cancel}
              </button>
              <button type="button" className="button button--primary" onClick={confirmCollisions}>
                {ro.form.collisionConfirm}
              </button>
            </>
          }
        >
          <p>{ro.form.collisionIntro}</p>
          {collisions.map((collision) => (
            <fieldset key={collision.index} className="collision">
              <legend>„{collision.name}”</legend>
              {collision.candidates.map((candidate) => (
                <label key={candidate.id} className="check">
                  <input
                    type="radio"
                    name={`collision-${collision.index}`}
                    checked={choices[collision.index] === candidate.id}
                    onChange={() => setChoices((c) => ({ ...c, [collision.index]: candidate.id }))}
                  />
                  {ro.form.collisionUseExisting(candidate.name)}
                </label>
              ))}
              <label className="check">
                <input
                  type="radio"
                  name={`collision-${collision.index}`}
                  checked={choices[collision.index] === CREATE_NEW}
                  onChange={() => setChoices((c) => ({ ...c, [collision.index]: CREATE_NEW }))}
                />
                {ro.form.collisionCreateNew(collision.name)}
              </label>
            </fieldset>
          ))}
        </Dialog>
      )}
    </form>
  );
}
