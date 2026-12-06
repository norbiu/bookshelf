/** Conversion between the years + months the user types and the months the API stores. */

export interface AgeParts {
  years: string;
  months: string;
}

export const EMPTY_AGE: AgeParts = { years: "", months: "" };

export function monthsToParts(months: number | null): AgeParts {
  if (months === null) return EMPTY_AGE;
  return { years: String(Math.floor(months / 12)), months: String(months % 12) };
}

export type AgeParseResult =
  | { ok: true; months: number | null }
  | { ok: false; field: "years" | "months" };

/** Both fields empty means "no value". Years 0–100, months 0–11. */
export function partsToMonths(parts: AgeParts): AgeParseResult {
  const years = parts.years.trim();
  const months = parts.months.trim();
  if (!years && !months) return { ok: true, months: null };
  const y = years ? Number(years) : 0;
  const m = months ? Number(months) : 0;
  if (!Number.isInteger(y) || y < 0 || y > 100) return { ok: false, field: "years" };
  if (!Number.isInteger(m) || m < 0 || m > 11) return { ok: false, field: "months" };
  return { ok: true, months: y * 12 + m };
}

export function formatAge(months: number): string {
  const years = Math.floor(months / 12);
  const rest = months % 12;
  const yearText = years === 1 ? "1 an" : `${years} ani`;
  const monthText = rest === 1 ? "1 lună" : `${rest} luni`;
  if (years === 0) return monthText;
  if (rest === 0) return yearText;
  return `${yearText} și ${monthText}`;
}

/** Display text for a (possibly open-ended) range; null when the range is missing. */
export function formatAgeRange(min: number | null, max: number | null): string | null {
  if (min === null && max === null) return null;
  if (min !== null && max === null) return `${formatAge(min)}+`;
  if (min === null && max !== null) return `până la ${formatAge(max)}`;
  if (min === max) return formatAge(min as number);
  const bothWholeYears = (min as number) % 12 === 0 && (max as number) % 12 === 0;
  if (bothWholeYears) return `${(min as number) / 12}–${(max as number) / 12} ani`;
  return `${formatAge(min as number)} – ${formatAge(max as number)}`;
}
