import { useState } from "react";
import { AgeInput } from "../../components/AgeInput";
import { TriStateSelect } from "../../components/TriStateSelect";
import { languageOptions } from "../../i18n/languages";
import { ro } from "../../i18n/ro";
import { monthsToParts, partsToMonths, type AgeParts } from "../books/age";
import { DEFAULT_FILTERS, type CatalogueFilters } from "./filters";

export function FilterPanel({
  filters,
  onChange,
}: {
  filters: CatalogueFilters;
  onChange: (patch: Partial<CatalogueFilters>) => void;
}) {
  const [ageMin, setAgeMin] = useState<AgeParts>(() => monthsToParts(filters.ageMinMonths));
  const [ageMax, setAgeMax] = useState<AgeParts>(() => monthsToParts(filters.ageMaxMonths));
  const minResult = partsToMonths(ageMin);
  const maxResult = partsToMonths(ageMax);

  const commitAge = (min: AgeParts, max: AgeParts) => {
    const a = partsToMonths(min);
    const b = partsToMonths(max);
    if (a.ok && b.ok) onChange({ ageMinMonths: a.months, ageMaxMonths: b.months });
  };

  const ageError = (result: ReturnType<typeof partsToMonths>) =>
    result.ok ? undefined : result.field === "years" ? ro.form.yearsInvalid : ro.form.monthsInvalid;

  return (
    <section className="filters" aria-label={ro.catalogue.filters}>
      <div className="filters__grid">
        <TriStateSelect id="f-owned" label={ro.catalogue.owned} value={filters.owned}
          onChange={(owned) => onChange({ owned })} />
        <TriStateSelect id="f-read" label={ro.catalogue.hasRead} value={filters.hasRead}
          onChange={(hasRead) => onChange({ hasRead })} />
        <TriStateSelect id="f-borrowed" label={ro.catalogue.currentlyBorrowed}
          value={filters.currentlyBorrowed}
          onChange={(currentlyBorrowed) => onChange({ currentlyBorrowed })} />
        <TriStateSelect id="f-ever" label={ro.catalogue.everBorrowed} value={filters.everBorrowed}
          onChange={(everBorrowed) => onChange({ everBorrowed })} />
        <TriStateSelect id="f-discovery" label={ro.catalogue.discovery} value={filters.discovery}
          onChange={(discovery) => onChange({ discovery })} />
        <TriStateSelect id="f-missing-age" label={ro.catalogue.missingAge} value={filters.missingAge}
          onChange={(missingAge) => onChange({ missingAge })} />
        <div className="field">
          <label htmlFor="f-language">{ro.catalogue.language}</label>
          <select id="f-language" value={filters.language}
            onChange={(e) => onChange({ language: e.target.value })}>
            <option value="">{ro.catalogue.anyLanguage}</option>
            {languageOptions(filters.language).map((l) => (
              <option key={l.code} value={l.code}>{l.label}</option>
            ))}
          </select>
        </div>
      </div>
      <div className="filters__ages">
        <AgeInput label={ro.catalogue.ageFrom} value={ageMin} error={ageError(minResult)}
          onChange={(v) => { setAgeMin(v); commitAge(v, ageMax); }} />
        <AgeInput label={ro.catalogue.ageTo} value={ageMax} error={ageError(maxResult)}
          onChange={(v) => { setAgeMax(v); commitAge(ageMin, v); }} />
      </div>
      <button
        type="button"
        className="button button--secondary"
        onClick={() => {
          setAgeMin(monthsToParts(null));
          setAgeMax(monthsToParts(null));
          onChange({ ...DEFAULT_FILTERS, search: filters.search, sort: filters.sort });
        }}
      >
        {ro.catalogue.clearFilters}
      </button>
    </section>
  );
}
