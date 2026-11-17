// The ties between catalog characters as the page reads them (TODO canvas 2026-11-17, row R): their
// kinds and how each is drawn, the groups the filter chips and a character's list share, where a
// node stands on a map (every character, or one and her ties), and a tie said in words.
//
// A tie from A to B reads "A is B's <label>" (Ember Matron is Fire Mage's mother). One both ways
// (`mutual`) has no arrow and says ⇄; mentor and serves are drawn with an arrow from A to B.

import type { Place } from "../../shared/plane.js";
import { t, w } from "../../lib/i18n.js";
import { RELATION_KINDS, kindWord, tieChip } from "../../shared/relation_kinds.js";
import type { CatalogData, Character } from "./state.js";

export type Relation = Schema<"CharacterRelation">;
export type RelationKind = Schema<"RelationKind">;

// The kinds, their words and how a tie is drawn are shared with the board (shared/relation_kinds.ts).
export { hasArrow, kindWord } from "../../shared/relation_kinds.js";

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

// The words on a tie's chip: its label (or its kind), and ⇄ when it goes both ways.
export const chipWords = tieChip;

export const nameOf = (data: CatalogData, id: string): string => data.characters.find((c) => c.id === id)?.name ?? "?";

// The tie said from where `seenFrom` stands: "Ember Matron is Fire Mage's mother", or both ways.
export function tieSentence(data: CatalogData, relation: Relation): string {
  const words = relation.label || kindWord(relation.kind);
  if (relation.mutual) return t("both ways · {words}", { words: firstLine(relation.note) || words });
  return t("{from} is {to}'s {words}", { from: nameOf(data, relation.from_id), to: nameOf(data, relation.to_id), words });
}

const firstLine = (note: string): string => note.trim().split("\n")[0].replace(/^[#>*\-\s]+/, "").slice(0, 80);

// The ties `id` is in, either way.
export const tiesOf = (relations: Relation[], id: string): Relation[] => relations.filter((r) => r.from_id === id || r.to_id === id);

export const otherEnd = (relation: Relation, id: string): string => (relation.from_id === id ? relation.to_id : relation.from_id);

export const NODE_W = 210;
export const NODE_H = 60;
export const GAP = 70;

// Every character on a ring (a few) or in rows (many); a place dragged to is kept by its id.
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

// The ties shown when some groups are filtered out.
export const shownTies = (relations: Relation[], hidden: string[]): Relation[] =>
  relations.filter((relation) => !hidden.includes(groupOf(relation.kind)));

// The characters in the order the maps lay them out: by name.
export const byName = (characters: Character[]): Character[] => [...characters].sort((a, b) => a.name.localeCompare(b.name));

// Set where a tie is asked for from elsewhere (a character's relations view), so the map opens on it.
let wanted: string | null = null;
export const showRelation = (id: string): void => { wanted = id; };
export const takeWanted = (): string | null => { const first = wanted; wanted = null; return first; };
