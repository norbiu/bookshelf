import { describe, expect, it } from "vitest";
import { applyChoices, CREATE_NEW, defaultChoices, toAuthorRefs, type AuthorDraft } from "./authors";

const drafts: AuthorDraft[] = [
  { key: "k1", name: "Mihai Eminescu" },
  { key: "k2", name: "  " },
  { key: "k3", name: "ion creanga" },
  { key: "k4", name: "Existent", id: "a9" },
];

describe("author drafts", () => {
  it("serializes rows to API author references, skipping empty rows", () => {
    expect(toAuthorRefs(drafts)).toEqual([
      { name: "Mihai Eminescu" },
      { name: "ion creanga" },
      { id: "a9" },
    ]);
  });

  it("applies collision choices by index among filled rows", () => {
    const collisions = [
      { index: 1, name: "ion creanga", candidates: [{ id: "a1", name: "Ion Creangă" }] },
    ];
    expect(defaultChoices(collisions)).toEqual({ 1: "a1" });
    const reused = applyChoices(drafts, collisions, { 1: "a1" });
    expect(toAuthorRefs(reused)).toEqual([{ name: "Mihai Eminescu" }, { id: "a1" }, { id: "a9" }]);
    expect(reused[2]?.name).toBe("Ion Creangă");

    const separate = applyChoices(drafts, collisions, { 1: CREATE_NEW });
    expect(toAuthorRefs(separate)[1]).toEqual({ name: "ion creanga", create_new: true });
  });
});
