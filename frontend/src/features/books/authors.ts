import type { Author, AuthorCollision, AuthorRef } from "../../api/types";

/** One row in the authors editor. `id` is set when the row is linked to an existing author. */
export interface AuthorDraft {
  key: string;
  name: string;
  id?: string;
  createNew?: boolean;
}

let counter = 0;
export function newDraftKey(): string {
  counter += 1;
  return `author-${counter}`;
}

export function draftsFromAuthors(authors: Author[]): AuthorDraft[] {
  return authors.map((a) => ({ key: newDraftKey(), name: a.name, id: a.id }));
}

/** Rows with an empty name are ignored. Indexes in the result match the API's `index`. */
export function toAuthorRefs(drafts: AuthorDraft[]): AuthorRef[] {
  return drafts
    .filter((d) => d.name.trim() !== "")
    .map((d) => {
      if (d.id) return { id: d.id };
      if (d.createNew) return { name: d.name.trim(), create_new: true as const };
      return { name: d.name.trim() };
    });
}

/** "new" or an existing author id, per collision index. */
export type CollisionChoices = Record<number, string>;

export const CREATE_NEW = "new";

export function defaultChoices(collisions: AuthorCollision[]): CollisionChoices {
  const choices: CollisionChoices = {};
  for (const c of collisions) choices[c.index] = c.candidates[0]?.id ?? CREATE_NEW;
  return choices;
}

/** Applies the user's collision choices to the drafts (by index among non-empty rows). */
export function applyChoices(
  drafts: AuthorDraft[],
  collisions: AuthorCollision[],
  choices: CollisionChoices,
): AuthorDraft[] {
  const filled = drafts.filter((d) => d.name.trim() !== "");
  const byKey = new Map<string, AuthorDraft>();
  for (const collision of collisions) {
    const draft = filled[collision.index];
    if (!draft) continue;
    const choice = choices[collision.index] ?? CREATE_NEW;
    if (choice === CREATE_NEW) {
      byKey.set(draft.key, { key: draft.key, name: draft.name, createNew: true });
    } else {
      const author = collision.candidates.find((c) => c.id === choice);
      byKey.set(draft.key, { key: draft.key, name: author?.name ?? draft.name, id: choice });
    }
  }
  return drafts.map((d) => byKey.get(d.key) ?? d);
}
