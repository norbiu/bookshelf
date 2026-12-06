import { describe, expect, it } from "vitest";
import { formatAgeRange, monthsToParts, partsToMonths } from "./age";

describe("age conversion", () => {
  it("converts years and months to months", () => {
    expect(partsToMonths({ years: "3", months: "" })).toEqual({ ok: true, months: 36 });
    expect(partsToMonths({ years: "1", months: "6" })).toEqual({ ok: true, months: 18 });
    expect(partsToMonths({ years: "", months: "9" })).toEqual({ ok: true, months: 9 });
    expect(partsToMonths({ years: " ", months: "" })).toEqual({ ok: true, months: null });
    expect(partsToMonths({ years: "0", months: "0" })).toEqual({ ok: true, months: 0 });
  });

  it("rejects invalid values", () => {
    expect(partsToMonths({ years: "-1", months: "" })).toEqual({ ok: false, field: "years" });
    expect(partsToMonths({ years: "2.5", months: "" })).toEqual({ ok: false, field: "years" });
    expect(partsToMonths({ years: "101", months: "" })).toEqual({ ok: false, field: "years" });
    expect(partsToMonths({ years: "1", months: "12" })).toEqual({ ok: false, field: "months" });
  });

  it("splits months back into years and months", () => {
    expect(monthsToParts(null)).toEqual({ years: "", months: "" });
    expect(monthsToParts(42)).toEqual({ years: "3", months: "6" });
  });

  it("formats ranges, including open-ended ones", () => {
    expect(formatAgeRange(null, null)).toBeNull();
    expect(formatAgeRange(36, 72)).toBe("3–6 ani");
    expect(formatAgeRange(36, null)).toBe("3 ani+");
    expect(formatAgeRange(null, 48)).toBe("până la 4 ani");
    expect(formatAgeRange(12, 18)).toBe("1 an – 1 an și 6 luni");
    expect(formatAgeRange(6, 6)).toBe("6 luni");
  });
});
