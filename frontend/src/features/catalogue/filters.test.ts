import { describe, expect, it } from "vitest";
import {
  activeFilterCount,
  DEFAULT_FILTERS,
  filtersToParams,
  parseFilters,
  toBookQuery,
  updateFilters,
} from "./filters";

describe("catalogue filters", () => {
  it("parses defaults from an empty URL", () => {
    expect(parseFilters(new URLSearchParams())).toEqual(DEFAULT_FILTERS);
  });

  it("round-trips every filter through the URL", () => {
    const filters = {
      ...DEFAULT_FILTERS,
      search: "Povești",
      author: "a1",
      authorName: "Ion Creangă",
      language: "ro",
      ageMinMonths: 36,
      ageMaxMonths: 72,
      missingAge: false,
      owned: true,
      hasRead: false,
      currentlyBorrowed: true,
      everBorrowed: false,
      discovery: true,
      sort: "-author" as const,
      page: 3,
    };
    expect(parseFilters(filtersToParams(filters))).toEqual(filters);
  });

  it("ignores invalid URL values", () => {
    const parsed = parseFilters(
      new URLSearchParams("sort=publisher&page=-2&owned=yes&age_min_months=abc&age_max_months=5000"),
    );
    expect(parsed.sort).toBe("title");
    expect(parsed.page).toBe(1);
    expect(parsed.owned).toBeNull();
    expect(parsed.ageMinMonths).toBeNull();
    expect(parsed.ageMaxMonths).toBeNull();
  });

  it("maps filters to API query parameters", () => {
    const query = toBookQuery({
      ...DEFAULT_FILTERS,
      search: "  creanga ",
      owned: false,
      missingAge: true,
      ageMinMonths: 0,
      currentlyBorrowed: true,
      everBorrowed: true,
      discovery: false,
      hasRead: true,
    });
    expect(query).toEqual({
      sort: "title",
      page: 1,
      page_size: 20,
      search: "creanga",
      owned: false,
      missing_age_range: true,
      age_min_months: 0,
      currently_borrowed: true,
      ever_borrowed: true,
      discovery: false,
      has_read: true,
    });
  });

  it("omits unset filters and keeps open-ended age ranges", () => {
    const query = toBookQuery({ ...DEFAULT_FILTERS, ageMaxMonths: 48 });
    expect(query).toEqual({ sort: "title", page: 1, page_size: 20, age_max_months: 48 });
  });

  it("returns to the first page when a filter changes", () => {
    const next = updateFilters({ ...DEFAULT_FILTERS, page: 4 }, { owned: true });
    expect(next.page).toBe(1);
    expect(next.owned).toBe(true);
  });

  it("counts active filters, excluding search and sort", () => {
    expect(activeFilterCount(DEFAULT_FILTERS)).toBe(0);
    expect(
      activeFilterCount({
        ...DEFAULT_FILTERS,
        search: "x",
        sort: "-title",
        owned: false,
        ageMinMonths: 12,
        ageMaxMonths: 24,
        language: "en",
      }),
    ).toBe(3);
  });
});
