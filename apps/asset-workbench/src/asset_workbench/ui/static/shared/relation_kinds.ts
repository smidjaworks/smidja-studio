// The kinds of tie between two catalog characters (TODO canvas 2026-11-17, row R), their words and
// how a tie is drawn, wherever ties are drawn: the catalog's relations map and a character's own
// (stages/catalog), and the catalog's ties between character cards on a board (panels/board).
// A tie from A to B with the label L reads "A is B's L"; `mutual` is both ways.
//
//   <line class={tieClass(tie)} marker-end={hasArrow(tie) ? "url(#…)" : undefined} />
//   <span>{tieChip(tie)}</span>          // "mother", or "rival ⇄"
//
// The line's look is style.css's `.rel-tie` with `solid`, `dotted` or `dashed`.

import { tc } from "../lib/i18n.js";

export type RelationKind = Schema<"RelationKind">;
export type CharacterRelation = Schema<"CharacterRelation">;
export type TieLine = "solid" | "dotted" | "dashed";

// Every kind, in the order a menu or a filter lists them.
export const RELATION_KINDS: ReadonlyArray<RelationKind> = ["family", "friend", "ally", "rival", "enemy", "mentor", "serves", "other"];

const WORDS: Record<RelationKind, () => string> = {
  family: () => tc("tie", "family"),
  friend: () => tc("tie", "friend"),
  ally: () => tc("tie", "ally"),
  rival: () => tc("tie", "rival"),
  enemy: () => tc("tie", "enemy"),
  mentor: () => tc("tie", "mentor"),
  serves: () => tc("tie", "serves"),
  other: () => tc("tie", "other"),
};

// A kind in the person's language.
export const kindWord = (kind: RelationKind): string => WORDS[kind]();

// How a kind's line is drawn: family and the ones that lead solid, a friend or an ally dotted,
// a rival or an enemy dashed; other solid.
export function lineOf(kind: RelationKind): TieLine {
  if (kind === "friend" || kind === "ally") return "dotted";
  if (kind === "rival" || kind === "enemy") return "dashed";
  return "solid";
}

// Whether a tie's line ends in an arrow at its `to` end: a mentor or who serves whom, one way.
export const hasArrow = (tie: Pick<CharacterRelation, "kind" | "mutual">): boolean =>
  !tie.mutual && (tie.kind === "mentor" || tie.kind === "serves");

// Whether a new tie of a kind starts both ways: a friend, an ally, a rival or an enemy usually is.
export const mutualAtFirst = (kind: RelationKind): boolean =>
  kind === "friend" || kind === "ally" || kind === "rival" || kind === "enemy";

// The classes of a tie's line.
export const tieClass = (tie: Pick<CharacterRelation, "kind">): string => `rel-tie ${lineOf(tie.kind)}`;

// What a tie's chip says: its label, else its kind; ⇄ when it is both ways.
export const tieChip = (tie: Pick<CharacterRelation, "kind" | "label" | "mutual">): string =>
  (tie.label || kindWord(tie.kind)) + (tie.mutual ? " ⇄" : "");

// The ties between two characters, either way.
export const tiesBetween = (ties: ReadonlyArray<CharacterRelation>, a: string, b: string): CharacterRelation[] =>
  ties.filter((tie) => (tie.from_id === a && tie.to_id === b) || (tie.from_id === b && tie.to_id === a));
