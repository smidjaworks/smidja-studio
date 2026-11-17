// The board drawn: an endless plane, panned and zoomed (`view`: {x, y, zoom}, the screen point of
// the board's origin and its scale), groups behind, then pictures, notes and swatches in the
// document's order, and the relations as lines with their names on them (and, while one is
// selected, its markdown note under its name; canvas_edges.tsx). All the pointer's work is
// canvas_pointer.ts's: a press on a thing selects it (shift adds) and drags the selection with the
// members of a selected group; a group is taken by its title; a press on the plane draws a box
// that selects what it touches; space, or the middle button, pans; the wheel zooms at the pointer.
// A selected thing has a handle at its corner to resize it and a dot on its right to draw a
// relation from it to whatever it is let go over.
//
// What is drawn in a thing's frame, and what a double-click on it does, is its kind's
// (kinds.tsx: Body, writes, named, keepsShape); a container (a group) is drawn here, behind.
//
// While the pen is held (`pen`, ink.tsx) a press anywhere draws instead: a stroke goes to
// `onStroke(points, pressure)` when let go (shift: a straight line), and the eraser calls
// `onErase(point, reach, cut, first)` as it goes (alt: cut). Space and the middle button still pan,
// the wheel still zooms; nothing is selected, moved, opened or has a menu.
//
// The place (board.tsx) holds the document and hears every change: `onBegin()` before a drag or a
// stroke changes anything (for undo), `onItems(map)` with the frames that moved, `onDone()` when
// let go.

import type { JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import { useKeymap } from "../../lib/keymap.js";
import { useWheelZoom } from "../../lib/view.js";
import type { View } from "../../lib/view.js";
import type { MarkdownOptions } from "../../lib/markdown.js";
import { t, tw, w } from "../../lib/i18n.js";
import { Chip } from "../../ui/chip.js";
import { ownName } from "./model.js";
import type { BoardItem, Frame, MadeLink, Point } from "./model.js";
import { isContainer, kindFor } from "./kinds.js";
import { Stroke } from "./ink.js";
import type { PenState } from "./ink.js";
import { useCanvasPointer } from "./canvas_pointer.js";
import type { PointerOptions } from "./canvas_pointer.js";
import { EdgeLabels, EdgeLines, EdgeNote, placed } from "./canvas_edges.js";
import type { EdgeHandlers } from "./canvas_edges.js";
import { CatalogTieLabels, CatalogTieLines, useCatalogTies } from "./catalog_ties.js";

export { Minimap } from "./minimap.js";

export const ZOOM_MIN = 0.1;
export const ZOOM_MAX = 4;

const MADE_TITLE: Record<string, string> = { character: w("open the character in the catalog"), asset: w("open the asset in the catalog"), background: w("open the background in the catalog"), prompts: w("open the prompts in generate"), palette: w("open generate, where the palette is on") };

// A right-click on the board, a thing or a relation: what it was on, where on the board and on screen.
export type CanvasMenu = { kind: "board" | "item" | "edge"; id: string | null; point: Point; at: Point; fromList?: boolean };

export type BoardCanvasProps = Omit<PointerOptions, "isPanning"> & {
  selEdge: string | null;
  hover?: string | null;
  // What a change made elsewhere just touched: ringed a moment (board_sync.ts).
  changed?: ReadonlySet<string>;
  // What the chat proposes and is not on the board yet: drawn as ghosts, not to be touched.
  proposed?: ReadonlySet<string>;
  onEdit: (id: string | null) => void;
  onNoteText: (id: string, text: string) => void;
  mdFor: (item: BoardItem) => MarkdownOptions;
  onMenu: (menu: CanvasMenu) => void;
  onAddNote: (point: Point) => void;
  onRename: (id: string) => void;
  onEdgeLabel: (id: string) => void;
  onMade: (item: BoardItem, link: MadeLink) => void;
  noteEdit: string | null;
  onNoteEdit: (id: string | null) => void;
  onEdgeNote: (id: string, note: string) => void;
  onDraw: (id: string) => void;
};

// Space held pans, as in a paint program (the board scope's `pan`, fixed).
function usePanKey(): boolean {
  const [isPanning, setPanning] = useState(false);
  useKeymap("board", {
    pan: (e) => {
      e.preventDefault();
      if (!isPanning) setPanning(true);
    },
  }, { onUp: (_e, _key, id) => { if (id === "pan") setPanning(false); } });
  return isPanning;
}

type Pointer = ReturnType<typeof useCanvasPointer>;

// A double-click: the stage captured the pointer at the press, so the browser aims the click at
// the stage whatever was under it; what was under it is looked up by where it happened. A thing
// is written (a page: opened) or named, a group's title or a relation's name chip named, a
// group's frame, clear of its things, selects the group (its frame is hard to hit otherwise), and
// the plane gets a note.
function doubleClickOn(e: MouseEvent, props: BoardCanvasProps, pointer: Pointer): void {
  if (props.pen) return;
  const under = document.elementFromPoint(e.clientX, e.clientY);
  const item = under?.closest<HTMLElement>(".bd-item");
  if (item) {
    const id = item.dataset.id as string; // every .bd-item carries its thing's id
    const kind = kindFor(pointer.byId.get(id));
    if (kind.draws) props.onDraw(id);
    else if (kind.writes || kind.opens) props.onEdit(id);
    else if (kind.named && !kind.nameFixed) props.onRename(id);
    return;
  }
  const title = under?.closest(".bd-group-title");
  if (title) { props.onRename((title.closest(".bd-group") as HTMLElement).dataset.id as string); return; } // a title sits in its group's frame, which carries the id
  const label = under?.closest<HTMLElement>(".bd-edge-label");
  if (label) { props.onEdgeLabel(label.dataset.id as string); return; } // every chip carries its relation's id
  const group = under?.classList.contains("bd-group") ? (under as HTMLElement) : null;
  if (group) { props.onSelect(new Set([group.dataset.id as string]), null); return; } // the frame carries its group's id
  if (under === pointer.stageRef.current) props.onAddNote(pointer.point(e));
}

// The right-click handlers: a thing's selects it first, a relation's selects that alone.
function useMenus(props: BoardCanvasProps, pointer: Pointer) {
  const { pen, selection, onSelect, onMenu } = props;
  const menu = (kind: CanvasMenu["kind"], id: string | null) => (e: MouseEvent) => {
    e.preventDefault();
    e.stopPropagation();
    if (pen) return;
    if (kind === "item" && id && !selection.has(id)) onSelect(new Set([id]), null);
    if (kind === "edge") onSelect(new Set(), id);
    onMenu({ kind, id, point: pointer.point(e), at: { x: e.clientX, y: e.clientY } });
  };
  const edges: EdgeHandlers = {
    onPress: (id) => (e) => { e.stopPropagation(); onSelect(new Set(), id); },
    onMenu: (id) => menu("edge", id),
  };
  return { menu, edges };
}

const frameStyle = (frame: Frame): string => `left:${frame.x}px;top:${frame.y}px;width:${frame.w}px;height:${frame.h}px`;

type MadeChipsProps = { item: BoardItem; onMade: (item: BoardItem, link: MadeLink) => void };

// What a thing was made into (make.tsx), each a link to it.
function MadeChips({ item, onMade }: MadeChipsProps): JSX.Element | null {
  if (!(item.made || []).length) return null;
  return (
    <span class="bd-made" onPointerDown={(e) => e.stopPropagation()}>
      {(item.made || []).map((link, i) => <Chip key={i} className="ok" title={tw(MADE_TITLE[link.kind])}
        onClick={() => onMade(item, link)}>→ {link.label}</Chip>)}
    </span>
  );
}

type PartsProps = { props: BoardCanvasProps; pointer: Pointer; menu: ReturnType<typeof useMenus>["menu"] };

function GroupFrames({ props, pointer, menu }: PartsProps): JSX.Element {
  const { doc, selection, hover } = props;
  return (
    <>
      {doc.items.filter(isContainer).map((group) => (
        <div key={group.id} data-id={group.id} class={"bd-group" + (selection.has(group.id) ? " on" : "") + (hover === group.id ? " hover" : "")
          + (props.proposed?.has(group.id) ? " proposed" : "")}
          style={frameStyle(group)} onContextMenu={menu("item", group.id)}>
          <button type="button" class="bd-group-title" onPointerDown={pointer.pressItem(group)}
            title={t("drag to move the group and what is in it")}>{ownName(group) || t("group")}</button>
          <MadeChips item={group} onMade={props.onMade} />
        </div>
      ))}
    </>
  );
}

function Things({ props, pointer, menu }: PartsProps): JSX.Element {
  const { doc, selection, hover, editing, view, mdFor } = props;
  return (
    <>
      {doc.items.filter((it) => !isContainer(it)).map((it) => {
        const kind = kindFor(it);
        const Body = kind.Body;
        const classes = "bd-item bd-" + it.kind + (it.kind === "note" && it.page ? " page" : "") + (selection.has(it.id) ? " on" : "")
          + (hover === it.id ? " hover" : "") + (editing === it.id ? " editing" : "") + (props.changed?.has(it.id) ? " changed" : "")
          + (props.proposed?.has(it.id) ? " proposed" : "");
        return (
          <div key={it.id} data-id={it.id} class={classes} style={frameStyle(it)} onPointerDown={pointer.pressItem(it)} onContextMenu={menu("item", it.id)}>
            {Body && <Body item={it} zoom={view.zoom} editing={editing === it.id} mdOpts={kind.writes ? mdFor(it) : null}
              onText={(text) => props.onNoteText(it.id, text)} onDone={() => props.onEdit(null)} />}
            <MadeChips item={it} onMade={props.onMade} />
          </div>
        );
      })}
    </>
  );
}

// The one thing selected: its resize handle and its relate dot, kept the same size on screen.
function Handles({ props, pointer }: PartsProps): JSX.Element | null {
  const { selection, editing, pen, view } = props;
  const one = selection.size === 1 ? pointer.byId.get([...selection][0]) : null;
  if (!one || editing === one.id || pen) return null;
  return (
    <>
      <span class="bd-resize" style={`left:${one.x + one.w}px;top:${one.y + one.h}px;--z:${1 / view.zoom}`}
        title={t("drag to resize (shift: free)")} onPointerDown={pointer.pressResize(one)}></span>
      <span class="bd-relate" style={`left:${one.x + one.w}px;top:${one.y + one.h / 2}px;--z:${1 / view.zoom}`}
        title={t("drag to another thing to relate them")} onPointerDown={pointer.pressRelate(one)}></span>
    </>
  );
}

export function BoardCanvas(props: BoardCanvasProps): JSX.Element {
  const { doc, view, onView, pen = null } = props;
  const isPanning = usePanKey();
  const pointer = useCanvasPointer({ ...props, pen, isPanning });
  const { menu, edges } = useMenus(props, pointer);
  // The wheel zooms at the pointer.
  useWheelZoom(pointer.stageRef, { view, onView, min: ZOOM_MIN, max: ZOOM_MAX });
  const lines = placed(doc.edges, pointer.byId);
  const ties = useCatalogTies(doc);
  const parts = { props, pointer, menu };
  return (
    <div ref={pointer.stageRef} class={"bd-stage" + (isPanning ? " panning" : "") + (pen ? " drawing " + pen.tool : "")} tabindex={-1}
      style={`background-position:${view.x}px ${view.y}px;background-size:${24 * view.zoom}px ${24 * view.zoom}px`}
      onPointerDown={pointer.pressPlane} onPointerMove={pointer.move} onPointerUp={pointer.up} onPointerCancel={pointer.up}
      onDblClick={(e) => doubleClickOn(e, props, pointer)} onContextMenu={menu("board", null)}>
      <div class="bd-world" style={`transform:translate(${view.x}px, ${view.y}px) scale(${view.zoom})`}>
        <GroupFrames {...parts} />
        <CatalogTieLines ties={ties} />
        <CatalogTieLabels ties={ties} />
        <EdgeLines lines={lines} selEdge={props.selEdge} ghost={pointer.ghost} handlers={edges} proposed={props.proposed} />
        <EdgeLabels lines={lines} selEdge={props.selEdge} noteEdit={props.noteEdit} handlers={edges} proposed={props.proposed} />
        <EdgeNote lines={lines} selEdge={props.selEdge} noteEdit={props.noteEdit} handlers={edges}
          onNoteEdit={props.onNoteEdit} onEdgeNote={props.onEdgeNote} />
        <Things {...parts} />
        {pointer.wet && <svg class="bd-wet" aria-hidden="true"><Stroke stroke={pointer.wet} /></svg>}
        <Handles {...parts} />
        {pointer.box && <div class="bd-box" style={frameStyle(pointer.box)}></div>}
      </div>
    </div>
  );
}
