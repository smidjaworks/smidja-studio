// A character's family as the page reads it (docs/spec/catalog.md, Variations and items): the base
// and its variations, a character's row of the matrix wherever it sits (a base's row or a
// variation's sub-row), what each of a variation's types is (its own, the base's, or not needed),
// and the short lines the strip, the list and the matrix say of a variation. Pure: the views are
// family_strip.tsx, character_list.tsx, sheets.tsx, family_grid.tsx and coverage.tsx.

import type { CatalogData, Character, CoverageMatrix } from "./state.js";
import { t, tn } from "../../lib/i18n.js";

export type CoverageRow = Schema<"CoverageRow">;
export type VariationRow = Schema<"VariationRow">;
export type Cell = Schema<"Cell">;
export type Family = { base: Character; variations: Character[] };
// What one animation type is to a variation: its own cell, the base's it plays, or not needed.
export type CellKind = "own" | "follows" | "not_needed";

// The base a character belongs to (itself for a base) and its variations, in the matrix's order.
export function familyOf(data: CatalogData, character: Character): Family {
  const base = (character.variant_of && data.characters.find((c) => c.id === character.variant_of)) || character;
  const variations = data.characters.filter((c) => c.variant_of === base.id);
  return { base, variations };
}

export const isVariation = (character: Character): boolean => !!character.variant_of;

// A character's row of the matrix: a base's row, or a variation's under its base.
export function rowOf(matrix: CoverageMatrix, id: string | null | undefined): CoverageRow | VariationRow | undefined {
  if (!id) return undefined;
  for (const row of matrix.rows) {
    if (row.character_id === id) return row;
    const variation = row.variations.find((v) => v.character_id === id);
    if (variation) return variation;
  }
  return undefined;
}

// A variation's sub-row (undefined for a base).
export const variationRowOf = (matrix: CoverageMatrix, id: string): VariationRow | undefined =>
  matrix.rows.flatMap((row) => row.variations).find((v) => v.character_id === id);

export const cellKind = (cell: Cell): CellKind => (cell.not_needed ? "not_needed" : cell.follows ? "follows" : "own");

// What the strip calls the base: its own label, else "the base".
export const baseLabel = (base: Character): string => base.variation_label || t("the base");

// The line under a variation's name: what it owns and what it follows ("1 own · 2 follow the base").
export function ownText(row: Pick<VariationRow, "own" | "follows" | "not_needed"> | undefined): string {
  if (!row) return t("nothing own yet");
  const parts = [row.own ? tn(row.own, "{n} own", "{n} own") : t("nothing own yet")];
  if (row.follows) parts.push(row.own ? tn(row.follows, "{n} follows the base", "{n} follow the base") : t("all follow"));
  if (row.not_needed) parts.push(tn(row.not_needed, "{n} not needed", "{n} not needed"));
  return parts.join(" · ");
}

// Whose rows play a type for a character: a variation's own once it has any row of the type, else
// its base's (it follows them); a base's are its own.
export function ownerOfType(data: CatalogData, character: Character, typeId: string): string {
  if (!character.variant_of) return character.id;
  const isOwn = data.animations.some((a) => a.character_id === character.id && a.anim_type_id === typeId);
  return isOwn ? character.id : character.variant_of;
}

// The directions a type is made in when a variation makes it its own: the base's cell's.
export const directionsOf = (cell: Cell): string[] => cell.slots.map((slot) => slot.direction);
