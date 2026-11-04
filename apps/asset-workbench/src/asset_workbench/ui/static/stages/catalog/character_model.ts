// A character's form apart from its drawing (characters.tsx and its parts): the draft the form
// edits, the body a save sends, the list's order, and what a character owes.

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
    variant_of: variantOf || "", standing_height: "", portrait: null, artist: "", license: "", notes: "", tags: [], extras: {} };
}

// A saved character as the form starts it.
export function draftOf(character: Character): CharacterDraft {
  return { id: character.id, name: character.name, description: character.description, role: character.role,
    directions: character.directions, template_id: character.template_id || NO_TEMPLATE, variant_of: character.variant_of || "",
    standing_height: character.standing_height == null ? "" : String(character.standing_height), portrait: character.portrait,
    artist: character.artist, license: character.license, notes: character.notes, tags: character.tags, extras: character.extras };
}

// What a save sends: a new character also says its template.
export function bodyOf(draft: CharacterDraft): BodyOf<"saveCharacter"> {
  const isFresh = !draft.id;
  return {
    ...(draft.id ? { id: draft.id } : {}), name: draft.name, description: draft.description, role: draft.role,
    directions: draft.directions, variant_of: draft.variant_of || null, portrait: draft.portrait, artist: draft.artist,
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

// The moves the character owes: its required anim types not approved yet.
export function owedOf(data: CatalogData, row: CoverageMatrix["rows"][number] | undefined): string[] {
  if (!row) return [];
  return data.anim_types.filter((a) => row.cells[a.id] && row.cells[a.id].required && row.cells[a.id].status !== "approved").map((a) => a.name);
}
