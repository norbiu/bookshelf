/** ISO 639-1 language codes with Romanian display names. */

/** Shown first in pickers: the languages a Romanian household is most likely to use. */
export const COMMON_LANGUAGES = ["ro", "en", "hu", "de", "fr", "it", "es"] as const;

const OVERRIDES: Record<string, string> = {
  ro: "Română",
  en: "Engleză",
  hu: "Maghiară",
  de: "Germană",
  fr: "Franceză",
  it: "Italiană",
  es: "Spaniolă",
};

export const ISO_639_1 = (
  "aa ab ae af ak am an ar as av ay az ba be bg bi bm bn bo br bs ca ce ch co cr cs cu cv cy da " +
  "de dv dz ee el en eo es et eu fa ff fi fj fo fr fy ga gd gl gn gu gv ha he hi ho hr ht hu hy " +
  "hz ia id ie ig ii ik io is it iu ja jv ka kg ki kj kk kl km kn ko kr ks ku kv kw ky la lb lg " +
  "li ln lo lt lu lv mg mh mi mk ml mn mr ms mt my na nb nd ne ng nl nn no nr nv ny oc oj om or " +
  "os pa pi pl ps pt qu rm rn ro ru rw sa sc sd se sg si sk sl sm sn so sq sr ss st su sv sw ta " +
  "te tg th ti tk tl tn to tr ts tt tw ty ug uk ur uz ve vi vo wa wo xh yi yo za zh zu"
).split(" ");

let displayNames: Intl.DisplayNames | null = null;
try {
  displayNames = new Intl.DisplayNames(["ro"], { type: "language" });
} catch {
  displayNames = null;
}

function romanianName(code: string): string | null {
  const override = OVERRIDES[code];
  if (override) return override;
  const name = displayNames?.of(code);
  if (!name || name.toLowerCase() === code) return null;
  return name.charAt(0).toLocaleUpperCase("ro") + name.slice(1);
}

/** Romanian name of a language code; the code itself when no name is known. */
export function languageLabel(code: string): string {
  return romanianName(code) ?? code.toUpperCase();
}

/**
 * Picker options: common languages first, then every code with a Romanian name, sorted.
 * Codes without a name are left out unless currently selected; duplicate names show the code.
 */
export function languageOptions(selected?: string | null): { code: string; label: string }[] {
  const named = ISO_639_1.flatMap((code) => {
    const label = romanianName(code);
    return label || code === selected ? [{ code, label: label ?? code.toUpperCase() }] : [];
  });
  const counts = new Map<string, number>();
  for (const option of named) counts.set(option.label, (counts.get(option.label) ?? 0) + 1);
  const labelled = named.map((o) =>
    (counts.get(o.label) ?? 0) > 1 ? { ...o, label: `${o.label} (${o.code})` } : o,
  );
  const isCommon = (code: string) => (COMMON_LANGUAGES as readonly string[]).includes(code);
  const common = COMMON_LANGUAGES.flatMap((code) => labelled.filter((o) => o.code === code));
  const rest = labelled
    .filter((o) => !isCommon(o.code))
    .sort((a, b) => a.label.localeCompare(b.label, "ro"));
  return [...common, ...rest];
}
