import { useId } from "react";
import type { AgeParts } from "../features/books/age";
import { ro } from "../i18n/ro";

/** Age typed as years and months. */
export function AgeInput({
  label,
  value,
  onChange,
  error,
}: {
  label: string;
  value: AgeParts;
  onChange: (value: AgeParts) => void;
  error?: string;
}) {
  const id = useId();
  return (
    <fieldset className="age-input" aria-describedby={error ? `${id}-error` : undefined}>
      <legend>{label}</legend>
      <div className="age-input__row">
        <label className="age-input__part">
          <input
            inputMode="numeric"
            pattern="[0-9]*"
            value={value.years}
            onChange={(e) => onChange({ ...value, years: e.target.value })}
            aria-label={`${label} – ${ro.book.years}`}
            aria-invalid={Boolean(error)}
          />
          <span>{ro.book.years}</span>
        </label>
        <label className="age-input__part">
          <input
            inputMode="numeric"
            pattern="[0-9]*"
            value={value.months}
            onChange={(e) => onChange({ ...value, months: e.target.value })}
            aria-label={`${label} – ${ro.book.months}`}
            aria-invalid={Boolean(error)}
          />
          <span>{ro.book.months}</span>
        </label>
      </div>
      {error && (
        <p className="field__error" id={`${id}-error`}>
          {error}
        </p>
      )}
    </fieldset>
  );
}
