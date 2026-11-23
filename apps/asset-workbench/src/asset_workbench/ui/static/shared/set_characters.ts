// The game's characters as its frame sets are grouped under them (sets and characters canvas
// 2026-11-23, C1): the assets' *by character* tree, the set bar's set select and *belongs to…* say
// the same names in the same order. Whose a set is comes from its row (`character_id`, ADR 0007),
// never from a guess; a variation's sets stand under its base.

import { useAnswer } from "../lib/hooks.js";
import * as api from "../lib/api.js";

export type SetCharacter = Schema<"SetCharacter">;

const byName = (a: SetCharacter, b: SetCharacter): number => a.name.localeCompare(b.name);

// A character's base among `all`, when it is a variation of one that is there.
export const baseOf = (character: SetCharacter, all: SetCharacter[]): SetCharacter | undefined =>
  (character.variant_of ? all.find((one) => one.id === character.variant_of) : undefined);

// A character's name out of its family: a variation's "<base> · <name>", unless its name already
// starts with the base's (as the catalog's full_name says it).
export function characterLabel(character: SetCharacter, all: SetCharacter[]): string {
  const base = baseOf(character, all);
  if (!base || character.name.toLowerCase().startsWith(base.name.toLowerCase())) return character.name;
  return `${base.name} · ${character.name}`;
}

// Bases by name, each followed by its variations by name: the order sets are grouped in.
export function familyOrder(all: SetCharacter[]): SetCharacter[] {
  const bases = all.filter((one) => !baseOf(one, all)).sort(byName);
  return bases.flatMap((base) => [base, ...all.filter((one) => one.variant_of === base.id).sort(byName)]);
}

// The open game's characters, read from its catalog again whenever `deps` change; none while
// reading or when the catalog cannot be read (the sets are then listed as they were).
export function useSetCharacters(deps: ReadonlyArray<unknown>): SetCharacter[] {
  const [found] = useAnswer(
    () => api.catalog.read().then((data) => data.characters.map(({ id, name, variant_of }): SetCharacter => ({ id, name, variant_of }))),
    deps, { empty: [] });
  return found || [];
}
