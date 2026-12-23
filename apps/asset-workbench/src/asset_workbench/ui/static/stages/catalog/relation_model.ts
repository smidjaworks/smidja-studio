// The ties between catalog characters as the page reads them (TODO canvas 2026-11-17, row R): their
// kinds and how each is drawn, the groups the filter chips and a character's list share, where a
// node stands on a map (every character, or one and her ties), and a tie said in words.
//
// A tie from A to B reads "A is B's <label>" (Ember Matron is Fire Mage's mother). One both ways
// (`mutual`) has no arrow and says ⇄; mentor and serves are drawn with an arrow from A to B.

import type { Place } from "../../shared/plane.js";
import { t, w } from "../../lib/i18n.js";
import { RELATION_KINDS, kindWord } from "../../shared/relation_kinds.js";
import type { CharacterRelation, RelationKind } from "../../shared/relation_kinds.js";
import type { CatalogData, Character } from "./state.js";

// The kinds, their words, how a tie is drawn and its chip are shared with the board
// (shared/relation_kinds.ts): taken from there by their own names.

// The kinds as a SelectBox's options.
export const kindOptions = (): { value: RelationKind; label: string }[] =>
  RELATION_KINDS.map((value) => ({ value, label: kindWord(value) }));

// The groups a filter chip shows or hides, and a character's list is headed by, in order.
export const GROUPS: ReadonlyArray<{ id: string; name: string; kinds: RelationKind[] }> = [
  { id: "family", name: w("family"), kinds: ["family"] },
  { id: "friends", name: w("friends"), kinds: ["friend", "ally"] },
  { id: "mentors", name: w("mentors"), kinds: ["mentor"] },
  { id: "rivals", name: w("rivals and enemies"), kinds: ["rival", "enemy"] },
  { id: "serves", name: w("serves"), kinds: ["serves"] },
  { id: "other", name: w("other"), kinds: ["other"] },
];

export const groupOf = (kind: RelationKind): string => GROUPS.find((group) => group.kinds.includes(kind))?.id ?? "other";

export const nameOf = (data: CatalogData, id: string): string => data.characters.find((c) => c.id === id)?.name ?? "?";

// The two ends as a head says them ("Ember Matron → Fire Mage", ⇄ both ways), and as removing the
// tie asks about it.
export const tieTitle = (data: CatalogData, tie: CharacterRelation): string =>
  `${nameOf(data, tie.from_id)} ${tie.mutual ? "⇄" : "→"} ${nameOf(data, tie.to_id)}`;
export const tieWhat = (data: CatalogData, tie: CharacterRelation): string =>
  t("the tie between {from} and {to}", { from: nameOf(data, tie.from_id), to: nameOf(data, tie.to_id) });

// The tie the other way round: "Fire Mage is Ember Matron's", instead.
export const reversed = (tie: CharacterRelation): { from_id: string; to_id: string } => ({ from_id: tie.to_id, to_id: tie.from_id });

// The tie in words: "Ember Matron is Fire Mage's mother", or, both ways, its note's first line.
export function tieSentence(data: CatalogData, relation: CharacterRelation): string {
  const words = relation.label || kindWord(relation.kind);
  if (relation.mutual) return t("both ways · {words}", { words: firstLine(relation.note) || words });
  return t("{from} is {to}'s {words}", { from: nameOf(data, relation.from_id), to: nameOf(data, relation.to_id), words });
}

const firstLine = (note: string): string => note.trim().split("\n")[0].replace(/^[#>*\-\s]+/, "").slice(0, 80);

// The ties `id` is in, either way.
export const tiesOf = (relations: CharacterRelation[], id: string): CharacterRelation[] => relations.filter((r) => r.from_id === id || r.to_id === id);

export const otherEnd = (relation: CharacterRelation, id: string): string => (relation.from_id === id ? relation.to_id : relation.from_id);

export const NODE_W = 210;
export const NODE_H = 60;
export const GAP = 70;

// Every character on a ring (a few) or in rows (many); a place dragged to is kept by its id. The
// relations tab lays out the whole cast, so a card stands still when another is put on or taken off.
export function layoutAll(ids: string[], kept: Record<string, Place>): Map<string, Place> {
  const places = new Map<string, Place>();
  const columns = Math.max(1, Math.ceil(Math.sqrt(ids.length * 1.5)));
  const ring = ids.length <= 8;
  const radius = 150 + ids.length * 15;
  ids.forEach((id, index) => {
    const angle = (index / ids.length) * Math.PI * 2 - Math.PI / 2;
    const auto = ring
      ? { x: Math.round(radius * 1.5 + Math.cos(angle) * radius * 1.5), y: Math.round(radius + Math.sin(angle) * radius) }
      : { x: (index % columns) * (NODE_W + GAP * 2), y: Math.floor(index / columns) * (NODE_H + GAP * 2) };
    places.set(id, kept[id] ?? auto);
  });
  return places;
}

// One character in the middle and the ones she is tied to round her.
export function layoutAround(centre: string, others: string[]): Map<string, Place> {
  const places = new Map<string, Place>([[centre, { x: 0, y: 0 }]]);
  const radius = 140 + others.length * 12;
  others.forEach((id, index) => {
    // Four or eight stand on the diagonals, so none sits level with her wide card.
    const turn = others.length % 4 === 0 ? Math.PI / others.length : 0;
    const angle = (index / Math.max(1, others.length)) * Math.PI * 2 - Math.PI / 2 + turn;
    places.set(id, { x: Math.round(Math.cos(angle) * radius * 0.8), y: Math.round(Math.sin(angle) * radius) });
  });
  return places;
}

// Who the relations map holds (TODO canvas 2026-11-20, R3), the game's pref beside the places:
// those put on it from the cast (`added`) and those taken off (`removed`). Everyone tied to
// someone, or dragged to a place before, is on it unless taken off; the rest wait in the cast.
export type MapCast = { added: string[]; removed: string[] };

export const NO_CAST: MapCast = { added: [], removed: [] };

export const isMapCast = (value: unknown): value is MapCast =>
  !!value && typeof value === "object" && Array.isArray((value as MapCast).added) && Array.isArray((value as MapCast).removed);

export function onTheMap(characters: Character[], relations: CharacterRelation[], kept: Record<string, Place>, cast: MapCast): Character[] {
  const tied = new Set(relations.flatMap((r) => [r.from_id, r.to_id]));
  return characters.filter((c) => !cast.removed.includes(c.id) && (tied.has(c.id) || c.id in kept || cast.added.includes(c.id)));
}

// The cast with `ids` put on the map, or taken off it.
export const castWith = (cast: MapCast, ids: string[], isOn: boolean): MapCast => ({
  added: isOn ? [...new Set([...cast.added, ...ids])] : cast.added.filter((id) => !ids.includes(id)),
  removed: isOn ? cast.removed.filter((id) => !ids.includes(id)) : [...new Set([...cast.removed, ...ids])],
});

// The ties shown when some groups are filtered out.
export const shownTies = (relations: CharacterRelation[], hidden: string[]): CharacterRelation[] =>
  relations.filter((relation) => !hidden.includes(groupOf(relation.kind)));

// The characters in the order the maps lay them out: by name.
export const byName = (characters: Character[]): Character[] => [...characters].sort((a, b) => a.name.localeCompare(b.name));

// Set where a tie is asked for from elsewhere (a character's relations view), so the map opens on it.
let wanted: string | null = null;
export const showRelation = (id: string): void => { wanted = id; };
export const takeWanted = (): string | null => { const first = wanted; wanted = null; return first; };
