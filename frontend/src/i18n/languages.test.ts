import { describe, expect, it } from "vitest";
import { languageLabel, languageOptions } from "./languages";

describe("language labels", () => {
  it("shows Romanian names for common languages", () => {
    expect(languageLabel("ro")).toBe("Română");
    expect(languageLabel("en")).toBe("Engleză");
    expect(languageLabel("hu")).toBe("Maghiară");
  });

  it("lists common languages first and only named languages", () => {
    const options = languageOptions();
    expect(options.slice(0, 3).map((o) => o.code)).toEqual(["ro", "en", "hu"]);
    expect(options.every((o) => o.label !== o.code.toUpperCase())).toBe(true);
    const labels = options.map((o) => o.label);
    expect(new Set(labels).size).toBe(labels.length);
  });

  it("keeps a selected code even when it has no Romanian name", () => {
    const unnamed = ["aa", "ab", "ae", "av"].find((c) => languageLabel(c) === c.toUpperCase());
    if (!unnamed) return; // every code is named by this runtime's ICU data
    expect(languageOptions().some((o) => o.code === unnamed)).toBe(false);
    expect(languageOptions(unnamed).some((o) => o.code === unnamed)).toBe(true);
  });
});
