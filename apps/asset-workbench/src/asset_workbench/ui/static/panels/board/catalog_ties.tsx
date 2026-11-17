// The catalog's ties between character cards (TODO canvas 2026-11-17, R3): when two cards of
// characters the catalog ties are on one board, the tie is drawn between them, its chip marked
// with a link (*kept in the catalog*). Read from the catalog the board already reads (cast.ts),
// never written into the board's document: the board stays the server's, changed by operations
// (docs/spec/sync.md), and a tie changes only in the catalog. Nothing here can be pressed; the
// tie is edited in catalog › relations. A board relation between two cards is saved to the
// catalog from its bar (CatalogSave, board_catalog_save.tsx).
//
//   <CatalogTieLines ties={ties} />    // under the things, beside the board's own relations
//   <CatalogTieLabels ties={ties} />
//   const ties = useCatalogTies(doc);

import type { JSX } from "preact";
import { t } from "../../lib/i18n.js";
import { IconLink } from "../../ui/icons.js";
import { hasArrow, tieChip, tieClass } from "../../shared/relation_kinds.js";
import type { CharacterRelation } from "../../shared/relation_kinds.js";
import { cardsOf } from "./cast.js";
import { useCast } from "./character.js";
import { edgeLine } from "./model.js";
import type { BoardDoc, CharacterItem, EdgeLine } from "./model.js";

// One tie drawn between two cards: the cards' ids say which, the line where.
export type DrawnTie = { key: string; tie: CharacterRelation; line: EdgeLine };

// How far a tie stands off a board relation drawn between the same two cards, so both show.
const ASIDE = 14;

// The line moved `by` across itself.
function aside(line: EdgeLine, by: number): EdgeLine {
  const len = Math.hypot(line.x2 - line.x1, line.y2 - line.y1) || 1;
  const nx = (-(line.y2 - line.y1) / len) * by;
  const ny = ((line.x2 - line.x1) / len) * by;
  return { x1: line.x1 + nx, y1: line.y1 + ny, x2: line.x2 + nx, y2: line.y2 + ny, mx: line.mx + nx, my: line.my + ny };
}

// Whether the board relates the two cards itself, either way.
const relatedOnBoard = (doc: BoardDoc, a: string, b: string): boolean =>
  doc.edges.some((edge) => (edge.from === a && edge.to === b) || (edge.from === b && edge.to === a));

// Every tie of the catalog whose two characters both have a card here, once per pair of cards.
export function tiesOn(doc: BoardDoc, ties: ReadonlyArray<CharacterRelation>): DrawnTie[] {
  const cards = cardsOf(doc.items);
  const of = (ref: string): CharacterItem[] => cards.filter((card) => card.ref === ref);
  return ties.flatMap((tie) => of(tie.from_id).flatMap((a) => of(tie.to_id).map((b): DrawnTie => {
    const line = edgeLine(a, b);
    return { key: `${tie.id}:${a.id}:${b.id}`, tie, line: relatedOnBoard(doc, a.id, b.id) ? aside(line, ASIDE) : line };
  })));
}

// The ties to draw on this board, none before the catalog is read.
export function useCatalogTies(doc: BoardDoc): DrawnTie[] {
  const cast = useCast();
  const ties = cast?.data?.character_relations;
  return ties?.length ? tiesOn(doc, ties) : [];
}

export function CatalogTieLines({ ties }: { ties: DrawnTie[] }): JSX.Element | null {
  if (!ties.length) return null;
  return (
    <svg class="bd-edges bd-ties" aria-hidden="true">
      <defs><marker id="bd-tie-arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse">
        <path d="M0 0L10 5L0 10z" /></marker></defs>
      {ties.map(({ key, tie, line }) => (
        <line key={key} data-tie={tie.id} class={tieClass(tie)} x1={line.x1} y1={line.y1} x2={line.x2} y2={line.y2}
          marker-end={hasArrow(tie) ? "url(#bd-tie-arrow)" : undefined} />
      ))}
    </svg>
  );
}

// Each tie's chip at its middle: the link mark, its label or kind, ⇄ when both ways.
export function CatalogTieLabels({ ties }: { ties: DrawnTie[] }): JSX.Element {
  return (
    <>
      {ties.map(({ key, tie, line }) => (
        <span key={"l" + key} data-tie={tie.id} class="bd-edge-label bd-tie-label" style={`left:${line.mx}px;top:${line.my}px`}
          title={t("kept in the catalog; change it in catalog › relations")}>
          <IconLink size="xs" />{tieChip(tie)}
        </span>
      ))}
    </>
  );
}
