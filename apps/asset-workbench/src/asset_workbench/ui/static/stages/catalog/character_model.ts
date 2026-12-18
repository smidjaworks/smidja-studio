// A character's form apart from its drawing (characters.tsx and its parts): the draft the form
// edits, the body a save sends, the list's order, and what a character owes.

import { guardUnload } from "../../lib/unsaved.js";
import type { FieldLink } from "./link_field.js";
import type { CatalogData, Character, CoverageMatrix } from "./state.js";

export const NO_TEMPLATE = "";

// What the form edits: the character's fields as typed, the standing height as its box's text.
export type CharacterDraft = {
  id: string | null;
  name: string;
  description: string;
  role: Character["role"];
  directions: Character["directions"];
  template_id: string;
  variant_of: string;
  variation_label: string;
  standing_height: string;
  portrait: FieldLink | null;
  artist: string;
  license: string;
  notes: string;
  tags: string[];
  extras: Character["extras"];
};

export function blank(variantOf: string): CharacterDraft {
  return { id: null, name: "", description: "", role: "other", directions: 1, template_id: NO_TEMPLATE,
    variant_of: variantOf || "", variation_label: "", standing_height: "", portrait: null, artist: "", license: "", notes: "", tags: [], extras: {} };
}

// A saved character as the form starts it.
export function draftOf(character: Character): CharacterDraft {
  return { id: character.id, name: character.name, description: character.description, role: character.role,
    directions: character.directions, template_id: character.template_id || NO_TEMPLATE, variant_of: character.variant_of || "",
    variation_label: character.variation_label || "", standing_height: character.standing_height == null ? "" : String(character.standing_height), portrait: character.portrait,
    artist: character.artist, license: character.license, notes: character.notes, tags: character.tags, extras: character.extras };
}

// What was typed into a form and not saved yet, by form (a character's id, "new", or "new" and
// the original a variant is made of). Kept while the page lives, so another character, tab or
// place opened in between throws nothing away, and a form made afresh by a change written at once
// (a template, a reference) keeps what was typed. Only the fields changed are kept, laid over the
// character as it is saved now; a reload is asked about (lib/unsaved.ts).
export type DraftChanges = Partial<CharacterDraft>;
const unsaved = new Map<string, DraftChanges>();
guardUnload(() => unsaved.size > 0);

const isSame = (one: unknown, other: unknown): boolean => JSON.stringify(one) === JSON.stringify(other);

// The changes that still differ from the character as saved.
function differing(changes: DraftChanges, start: CharacterDraft): DraftChanges {
  const fields = Object.keys(changes) as (keyof CharacterDraft)[];
  return Object.fromEntries(fields.filter((field) => !isSame(changes[field], start[field])).map((field) => [field, changes[field]]));
}

export const unsavedOf = (key: string, start: CharacterDraft): DraftChanges => differing(unsaved.get(key) ?? {}, start);
export const hasUnsaved = (key: string): boolean => unsaved.has(key);

// Keep the form's changes (what differs from `start`), or forget them when nothing does. Answers what is kept.
export function keepUnsaved(key: string, changes: DraftChanges, start: CharacterDraft): DraftChanges {
  const kept = differing(changes, start);
  if (Object.keys(kept).length) unsaved.set(key, kept); else unsaved.delete(key);
  return kept;
}

// What a save sends: a new character also says its template.
export function bodyOf(draft: CharacterDraft): BodyOf<"saveCharacter"> {
  const isFresh = !draft.id;
  return {
    ...(draft.id ? { id: draft.id } : {}), name: draft.name, description: draft.description, role: draft.role,
    directions: draft.directions, variant_of: draft.variant_of || null, variation_label: draft.variation_label.trim() || null, portrait: draft.portrait, artist: draft.artist,
    standing_height: draft.standing_height === "" || draft.standing_height == null ? null : Number(draft.standing_height),
    license: draft.license, notes: draft.notes, tags: draft.tags,
    ...(isFresh ? { template_id: draft.template_id || null } : {}),
  };
}

// The list's order: each original followed by its variants, then any variant whose original is gone.
export function castOrder(characters: Character[]): Character[] {
  const order: Character[] = [];
  for (const character of characters.filter((c) => !c.variant_of)) {
    order.push(character, ...characters.filter((v) => v.variant_of === character.id));
  }
  for (const character of characters) if (!order.includes(character)) order.push(character);
  return order;
}

// The moves the character owes: its required anim types not approved yet (a variation's own only:
// what it follows is the base's to make).
export function owedOf(data: CatalogData, row: Pick<CoverageMatrix["rows"][number], "cells"> | undefined): string[] {
  return neededOf(data, row).filter((need) => need.status !== "approved").map((need) => need.name);
}

// The moves the game needs of a character, each with how far it is.
export function neededOf(data: CatalogData, row: Pick<CoverageMatrix["rows"][number], "cells"> | undefined): { name: string; status: string }[] {
  if (!row) return [];
  const isNeeded = (cell: Schema<"Cell"> | undefined): cell is Schema<"Cell"> => !!cell && cell.required && !cell.follows && !cell.not_needed;
  return data.anim_types.flatMap((a) => { const cell = row.cells[a.id]; return isNeeded(cell) ? [{ name: a.name, status: cell.status }] : []; });
}
