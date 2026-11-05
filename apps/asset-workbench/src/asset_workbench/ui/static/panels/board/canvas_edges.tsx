// The relations drawn on the canvas (canvas.tsx): their lines with an arrow (dashed when loose),
// the line being drawn from a thing's dot, each named one's chip at its middle, and, while one is
// selected, its markdown note under its chip, read or written in place.

import type { JSX } from "preact";
import { Markdown } from "../../lib/markdown.js";
import { IconNote } from "../../ui/icons.js";
import { TextArea } from "../../ui/fields.js";
import { t } from "../../lib/i18n.js";
import { edgeLine } from "./model.js";
import type { BoardEdge, BoardItem, EdgeLine } from "./model.js";
import type { Ghost } from "./canvas_pointer.js";

// A press on a relation selects it; the right-click is its menu.
export type EdgeHandlers = {
  onPress: (id: string) => (e: PointerEvent) => void;
  onMenu: (id: string) => (e: MouseEvent) => void;
};

// Each relation whose ends are both on the board, with its line.
export const placed = (edges: ReadonlyArray<BoardEdge>, byId: Map<string, BoardItem>): [BoardEdge, EdgeLine][] =>
  edges.flatMap((edge): [BoardEdge, EdgeLine][] => {
    const a = byId.get(edge.from);
    const b = byId.get(edge.to);
    return a && b ? [[edge, edgeLine(a, b)]] : [];
  });

// `proposed`: relations the board's chat proposes, drawn as ghosts (canvas.tsx).
const edgeClass = (base: string, edge: BoardEdge, selEdge: string | null, proposed?: ReadonlySet<string>): string =>
  base + (edge.loose ? " loose" : "") + (selEdge === edge.id ? " on" : "") + (proposed?.has(edge.id) ? " proposed" : "");

type EdgeLinesProps = {
  lines: [BoardEdge, EdgeLine][];
  selEdge: string | null;
  ghost: Ghost | null;
  handlers: EdgeHandlers;
  proposed?: ReadonlySet<string>;
};

export function EdgeLines({ lines, selEdge, ghost, handlers, proposed }: EdgeLinesProps): JSX.Element {
  return (
    <svg class="bd-edges" aria-hidden="true">
      <defs><marker id="bd-arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse">
        <path d="M0 0L10 5L0 10z" /></marker></defs>
      {lines.map(([edge, line]) => (
        <g key={edge.id} class={edgeClass("bd-edge", edge, selEdge, proposed)}>
          <line x1={line.x1} y1={line.y1} x2={line.x2} y2={line.y2} class="bd-edge-hit"
            onPointerDown={handlers.onPress(edge.id)} onContextMenu={handlers.onMenu(edge.id)} />
          <line x1={line.x1} y1={line.y1} x2={line.x2} y2={line.y2} marker-end={edge.loose ? undefined : "url(#bd-arrow)"} />
        </g>
      ))}
      {ghost && <line class="bd-ghost" x1={ghost.from.x + ghost.from.w} y1={ghost.from.y + ghost.from.h / 2} x2={ghost.to.x} y2={ghost.to.y} />}
    </svg>
  );
}

type EdgeLabelsProps = {
  lines: [BoardEdge, EdgeLine][];
  selEdge: string | null;
  noteEdit: string | null;
  handlers: EdgeHandlers;
  proposed?: ReadonlySet<string>;
};

// A chip at the middle of each relation that has a name or a note (or a note being written).
export function EdgeLabels({ lines, selEdge, noteEdit, handlers, proposed }: EdgeLabelsProps): JSX.Element {
  return (
    <>
      {lines.filter(([edge]) => edge.label || edge.note || noteEdit === edge.id).map(([edge, line]) => (
        <button type="button" key={"l" + edge.id} data-id={edge.id} class={edgeClass("bd-edge-label", edge, selEdge, proposed)}
          style={`left:${line.mx}px;top:${line.my}px`} onPointerDown={handlers.onPress(edge.id)}
          title={edge.note ? t("this relation has a note; select it to read it") : undefined} onContextMenu={handlers.onMenu(edge.id)}>
          {edge.note && <IconNote size="xs" />}{edge.label || (edge.note || noteEdit === edge.id ? "note" : "")}</button>
      ))}
    </>
  );
}

type EdgeNoteProps = {
  lines: [BoardEdge, EdgeLine][];
  selEdge: string | null;
  noteEdit: string | null;
  handlers: EdgeHandlers;
  onNoteEdit: (id: string | null) => void;
  onEdgeNote: (id: string, note: string) => void;
};

const keep = (e: Event) => e.stopPropagation();

// A relation's note, under its chip while it is selected: read, or written after a click.
export function EdgeNote({ lines, selEdge, noteEdit, handlers, onNoteEdit, onEdgeNote }: EdgeNoteProps): JSX.Element | null {
  const shown = lines.find(([edge]) => selEdge === edge.id && (edge.note || noteEdit === edge.id));
  if (!shown) return null;
  const [edge, line] = shown;
  const isWriting = noteEdit === edge.id;
  return (
    <div key={"n" + edge.id} class={"bd-edge-note" + (isWriting ? " editing" : "")} style={`left:${line.mx}px;top:${line.my + 16}px`}
      onPointerDown={keep} onWheel={keep} onContextMenu={handlers.onMenu(edge.id)}>
      {isWriting
        ? <EdgeNoteText value={edge.note || ""} onText={(text) => onEdgeNote(edge.id, text)} onDone={() => onNoteEdit(null)} />
        : <div class="bd-edge-note-read" title={t("click to write")} onClick={() => onNoteEdit(edge.id)}><Markdown text={edge.note} /></div>}
    </div>
  );
}

type EdgeNoteTextProps = { value: string; onText: (text: string) => void; onDone: () => void };

// A relation's note being written: focused at once; Escape or leaving it stops.
function EdgeNoteText({ value, onText, onDone }: EdgeNoteTextProps): JSX.Element {
  return <TextArea bare autoFocus className="bd-edge-note-text" value={value} spellcheck={false} maxLength={4000}
    label={t("the relation's note, in markdown")} placeholder={t("why the two are related…")}
    onInput={(e) => onText(e.currentTarget.value)}
    onKeyDown={(e) => { e.stopPropagation(); if (e.key === "Escape") onDone(); }} onBlur={onDone} />;
}
