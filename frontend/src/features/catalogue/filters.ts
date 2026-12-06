import type { BookQuery, SortKey } from "../../api/types";

/** Catalogue filters, kept in the URL so they survive reloads and the back button. */
export interface CatalogueFilters {
  search: string;
  author: string;
  authorName: string;
  language: string;
  ageMinMonths: number | null;
  ageMaxMonths: number | null;
  missingAge: boolean | null;
  owned: boolean | null;
  hasRead: boolean | null;
  currentlyBorrowed: boolean | null;
  everBorrowed: boolean | null;
  discovery: boolean | null;
  sort: SortKey;
  page: number;
}

export const SORT_KEYS: SortKey[] = ["title", "-title", "-created_at", "created_at", "author", "-author"];
export const PAGE_SIZE = 20;

export const DEFAULT_FILTERS: CatalogueFilters = {
  search: "",
  author: "",
  authorName: "",
  language: "",
  ageMinMonths: null,
  ageMaxMonths: null,
  missingAge: null,
  owned: null,
  hasRead: null,
  currentlyBorrowed: null,
  everBorrowed: null,
  discovery: null,
  sort: "title",
  page: 1,
};

const FLAG_PARAMS = {
  missingAge: "missing_age_range",
  owned: "owned",
  hasRead: "has_read",
  currentlyBorrowed: "currently_borrowed",
  everBorrowed: "ever_borrowed",
  discovery: "discovery",
} as const;

type FlagKey = keyof typeof FLAG_PARAMS;
export const FLAG_KEYS = Object.keys(FLAG_PARAMS) as FlagKey[];

function parseFlag(value: string | null): boolean | null {
  if (value === "true") return true;
  if (value === "false") return false;
  return null;
}

function parseMonths(value: string | null): number | null {
  if (value === null || value === "") return null;
  const n = Number(value);
  return Number.isInteger(n) && n >= 0 && n <= 1200 ? n : null;
}

export function parseFilters(params: URLSearchParams): CatalogueFilters {
  const sort = params.get("sort") as SortKey | null;
  const page = Number(params.get("page"));
  const filters: CatalogueFilters = {
    ...DEFAULT_FILTERS,
    search: params.get("search") ?? "",
    author: params.get("author") ?? "",
    authorName: params.get("author_name") ?? "",
    language: params.get("language") ?? "",
    ageMinMonths: parseMonths(params.get("age_min_months")),
    ageMaxMonths: parseMonths(params.get("age_max_months")),
    sort: sort && SORT_KEYS.includes(sort) ? sort : "title",
    page: Number.isInteger(page) && page > 0 ? page : 1,
  };
  for (const key of FLAG_KEYS) filters[key] = parseFlag(params.get(FLAG_PARAMS[key]));
  return filters;
}

export function filtersToParams(filters: CatalogueFilters): URLSearchParams {
  const params = new URLSearchParams();
  if (filters.search.trim()) params.set("search", filters.search.trim());
  if (filters.author) {
    params.set("author", filters.author);
    if (filters.authorName) params.set("author_name", filters.authorName);
  }
  if (filters.language) params.set("language", filters.language);
  if (filters.ageMinMonths !== null) params.set("age_min_months", String(filters.ageMinMonths));
  if (filters.ageMaxMonths !== null) params.set("age_max_months", String(filters.ageMaxMonths));
  for (const key of FLAG_KEYS) {
    const value = filters[key];
    if (value !== null) params.set(FLAG_PARAMS[key], String(value));
  }
  if (filters.sort !== "title") params.set("sort", filters.sort);
  if (filters.page > 1) params.set("page", String(filters.page));
  return params;
}

export function toBookQuery(filters: CatalogueFilters): BookQuery {
  const query: BookQuery = { sort: filters.sort, page: filters.page, page_size: PAGE_SIZE };
  if (filters.search.trim()) query.search = filters.search.trim();
  if (filters.author) query.author = filters.author;
  if (filters.language) query.language = filters.language;
  if (filters.ageMinMonths !== null) query.age_min_months = filters.ageMinMonths;
  if (filters.ageMaxMonths !== null) query.age_max_months = filters.ageMaxMonths;
  for (const key of FLAG_KEYS) {
    const value = filters[key];
    if (value !== null) query[FLAG_PARAMS[key]] = value;
  }
  return query;
}

/** Number of active filters besides search and sort, for the "Filtre (n)" button. */
export function activeFilterCount(filters: CatalogueFilters): number {
  let count = 0;
  if (filters.author) count += 1;
  if (filters.language) count += 1;
  if (filters.ageMinMonths !== null || filters.ageMaxMonths !== null) count += 1;
  for (const key of FLAG_KEYS) if (filters[key] !== null) count += 1;
  return count;
}

/** Any filter change returns to the first page. */
export function updateFilters(
  current: CatalogueFilters,
  patch: Partial<CatalogueFilters>,
): CatalogueFilters {
  return { ...current, page: 1, ...patch };
}
