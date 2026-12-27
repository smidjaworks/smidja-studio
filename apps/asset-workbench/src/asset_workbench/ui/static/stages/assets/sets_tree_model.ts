// The frame sets *by character* (sets and characters canvas 2026-11-23, C1), worked out from the
// overview: each character with its sets, then each of its variations with theirs, and *no
// character* last. Read from what is stored (ADR 0007): a set's `character_id`, the set it was made
// from (`made_from_set`, `made_from_version`), its versions as kept, the sheets packed from it (by
// their owner and the version their atlas names) and what links to it; nothing is guessed. Pure,
// so the view only draws.

import { baseOf, characterLabel, familyOrder } from "../../shared/set_characters.js";
import type { SetCharacter } from "../../shared/set_characters.js";
import type { FrameSource, ListedSet, ListedSheet } from "./frame_sets_model.js";

// A set in the tree: the set, the sheets packed from it, and the set it was made from (by its name
// as it is now, and the version it was made from when that is known).
export type TreeSet = { set: ListedSet; sheets: ListedSheet[]; from: { name: string; version: number | null } | null };
type TreeVariation = { character: SetCharacter; sets: TreeSet[] };
export type TreeCharacter = { character: SetCharacter; label: string; sets: TreeSet[]; variations: TreeVariation[] };
export type SetTree = { characters: TreeCharacter[]; none: TreeSet[] };

// Every source's characters once: the footage folders of a game share its catalog.
export function charactersOf(projects: FrameSource[]): SetCharacter[] {
  const byId = new Map<string, SetCharacter>();
  for (const source of projects) for (const one of source.characters || []) byId.set(one.id, one);
  return [...byId.values()];
}

// The set `set` was made from, among `all`: by its row's id, else by the name the listing says.
function madeFrom(set: ListedSet, byId: Map<string, ListedSet>): TreeSet["from"] {
  const source = set.made_from_set ? byId.get(set.made_from_set) : undefined;
  const name = source ? source.name : set.from;
  return name ? { name, version: set.made_from_version ?? null } : null;
}

// Sets made from nothing first, then those made from another, each by name.
const setOrder = (a: TreeSet, b: TreeSet): number => Number(!!a.from) - Number(!!b.from) || a.set.name.localeCompare(b.set.name);

function treeSets(sets: ListedSet[], all: ListedSet[], sheets: ListedSheet[]): TreeSet[] {
  const byId = new Map(all.filter((set) => set.id).map((set) => [set.id as string, set]));
  return sets.map((set): TreeSet => ({
    set,
    sheets: sheets.filter((row) => row.project_path === set.project_path && row.set === set.name),
    from: madeFrom(set, byId),
  })).sort(setOrder);
}

// The character a set stands under: its own (a variation too, which names the branch), none when it
// is not the game's.
function ownerOf(set: ListedSet, characters: SetCharacter[]): SetCharacter | undefined {
  return set.character_id ? characters.find((one) => one.id === set.character_id) : undefined;
}

// The sets shown, under their characters (bases by name, a variation's sets under its base), the
// sets of no character last. A character none of the shown sets is of is left out.
export function setTree(shown: ListedSet[], all: ListedSet[], sheets: ListedSheet[], characters: SetCharacter[]): SetTree {
  const held = new Map<string, ListedSet[]>();
  const none: ListedSet[] = [];
  for (const set of shown) {
    const owner = ownerOf(set, characters);
    if (owner) held.set(owner.id, [...(held.get(owner.id) || []), set]);
    else none.push(set);
  }
  const of = (one: SetCharacter): TreeSet[] => treeSets(held.get(one.id) || [], all, sheets);
  const branches = familyOrder(characters).filter((one) => !baseOf(one, characters)).map((base): TreeCharacter => ({
    character: base, label: characterLabel(base, characters), sets: of(base),
    variations: familyOrder(characters).filter((one) => one.variant_of === base.id)
      .map((variation) => ({ character: variation, sets: of(variation) })).filter((variation) => variation.sets.length > 0),
  }));
  return {
    characters: branches.filter((branch) => branch.sets.length > 0 || branch.variations.length > 0),
    none: treeSets(none, all, sheets),
  };
}

// Every set of a branch, its variations' too.
export const branchSets = (branch: TreeCharacter): TreeSet[] => [...branch.sets, ...branch.variations.flatMap((variation) => variation.sets)];

// How many sheets the sets hold between them.
export const sheetCount = (sets: TreeSet[]): number => sets.reduce((sum, one) => sum + one.sheets.length, 0);

// A set's versions newest first, as the line under it says them: its number and what made it.
export function versionLine(set: ListedSet): { n: number; mark: string }[] {
  const held = set.versions;
  if (!held) return [{ n: 1, mark: "import" }];
  return held.versions.map((version) => ({ n: version.n, mark: version.mark }));
}

// The version a set is at: its current, 1 for a set that has only its own frames.
export const currentOf = (set: ListedSet): number => (set.versions ? set.versions.current : 1);

// How many frames that version has.
export const currentCount = (set: ListedSet): number =>
  set.versions?.versions.find((version) => version.n === currentOf(set))?.count ?? set.count;
