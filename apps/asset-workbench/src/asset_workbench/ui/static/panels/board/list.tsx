// The board's list (board sidebar canvas 2026-11-01: A + E + F2 + G2, with B's find): everything
// on the board in a strip at its left, the shared layers strip (shared/layers_strip.tsx). Rows are
// in reading order, as the markdown export reads a board: the groups top to bottom, then left to
// right, each with its things under it, then the things in no group. A group folds; one holding
// something selected stays open. The list and the board are one selection: a click selects (shift
// or ctrl adds) and brings the thing into view when it is off screen, the pointer over a row rings
// the thing on the board, a double-click renames what has a name and frames the rest, the
// right-click is the thing's own menu. Dragging a row onto a group puts it in that group's frame;
// onto a row in no group, out of its group. The selected thing's relations are the foot.
// How wide (board list width canvas 2026-11-22, W3): at first it follows the screen (style.css),
// until its right edge (PanelGrip) is dragged; that width is kept, a double-click lets it follow again.

import type { JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import { t, tn } from "../../lib/i18n.js";
import { TextField } from "../../ui/fields.js";
import { PanelGrip } from "../../ui/panel_grip.js";
import { LayersStrip } from "../../shared/layers_strip.js";
import type { LayerRowData } from "../../shared/layers_row.js";
import { isContainer, kindFor, nameOf } from "./kinds.js";
import { NAME_MAX, membersOf, textOf } from "./model.js";
import type { BoardDoc, BoardItem, Point } from "./model.js";
import { Relations } from "./selection_bar.js";
import { toggled } from "../../lib/collections.js";

// Top to bottom, then left to right.
const byReading = (a: BoardItem, b: BoardItem): number => a.y - b.y || a.x - b.x;

// What the find field looks through: a thing's name and a note's words.
const matches = (it: BoardItem, query: string): boolean =>
  !query || nameOf(it).toLowerCase().includes(query) || textOf(it).toLowerCase().includes(query);

type Fold = LayerRowData["fold"];

// The widths the list's edge is dragged between.
const NARROWEST = 200;
const WIDEST = 480;

// One thing's row: its name, its kind's line (a group's count, its relations), its thumbnail.
function rowOf(doc: BoardDoc, selection: ReadonlySet<string>, it: BoardItem, depth: number, fold: Fold = null): LayerRowData {
  const kind = kindFor(it);
  const Icon = kind.icon(it);
  const relations = doc.edges.filter((e) => e.from === it.id || e.to === it.id).length;
  const line = isContainer(it) ? `${kind.line(it)} · ${tn(membersOf(doc.items, it.id).length, "{n} thing", "{n} things")}` : kind.line(it);
  return {
    id: it.id, name: nameOf(it), depth, fold, on: selection.has(it.id), eye: false, renamable: !!kind.named && !kind.nameFixed,
    kind: relations ? `${line} · ${tn(relations, "{n} relation", "{n} relations")}` : line,
    thumb: kind.thumb?.(it) || <span class="layer-thumb icon"><Icon size="lg" /></span>,
  };
}

type RowsOptions = { doc: BoardDoc; selection: ReadonlySet<string>; query: string; folded: ReadonlySet<string>; onFold: (id: string, isOpen: boolean) => void };

// The rows in reading order: each group with what it holds (folded unless found or holding the
// selection), then the things in no group; the find narrows them.
function rowsOf({ doc, selection, query, folded, onFold }: RowsOptions): LayerRowData[] {
  const rows: LayerRowData[] = [];
  const groups = doc.items.filter(isContainer).sort(byReading);
  const groupIds = new Set(groups.map((group) => group.id));
  for (const group of groups) {
    const things = membersOf(doc.items, group.id).sort(byReading);
    const shown = matches(group, query) ? things : things.filter((it) => matches(it, query));
    if (query && !shown.length && !matches(group, query)) continue;
    const isOpen = !!query || !folded.has(group.id) || things.some((it) => selection.has(it.id));
    const fold = things.length ? { open: isOpen, onFold: (isOn: boolean) => onFold(group.id, isOn) } : null;
    rows.push(rowOf(doc, selection, group, 0, fold));
    if (isOpen) for (const it of shown) rows.push(rowOf(doc, selection, it, 1));
  }
  for (const it of doc.items.filter((x) => !isContainer(x) && !(x.group && groupIds.has(x.group))).sort(byReading)) {
    if (matches(it, query)) rows.push(rowOf(doc, selection, it, 0));
  }
  return rows;
}

type BoardListProps = {
  doc: BoardDoc;
  selection: ReadonlySet<string>;
  open: boolean;
  onOpen: (isOpen: boolean) => void;
  onPick: (id: string, event: MouseEvent) => void;
  onShow: (id: string) => void;
  onRename: (id: string, name: string) => void;
  onHover: (id: string | null) => void;
  onMenu: (id: string, at: Point) => void;
  onMoveInto: (id: string, groupId: string | null) => void;
  onRelation: (edgeId: string) => void;
  width: number | null;
  onWidth: (width: number | null) => void;
  nameAsk?: { id: string } | null;
  waiting?: boolean;
};

/**
 * `selection` the ids selected, `hover` the id ringed.
 * `onPick(id, event)`, `onShow(id)` (frame it), `onRename(id, name)`, `onHover(id | null)`,
 * `onMenu(id, at)`, `onMoveInto(id, groupId | null)`, `onRelation(edgeId)`; `nameAsk` ({ id })
 * starts typing a name; `waiting` while the pen is held (the rows wait). `width` the width dragged
 * to (null: it follows the screen), `onWidth(width | null)` hears a new one.
 */
export function BoardList({ doc, selection, open, onOpen, onPick, onShow, onRename, onHover, onMenu, onMoveInto, onRelation,
  width, onWidth, nameAsk = null, waiting = false }: BoardListProps): JSX.Element {
  const [folded, setFolded] = useState<ReadonlySet<string>>(() => new Set());
  const [find, setFind] = useState("");
  const query = find.trim().toLowerCase();
  const rows = rowsOf({ doc, selection, query, folded, onFold: (id, isOn) => setFolded((was) => toggled(was, id, !isOn)) });
  const byId = new Map(doc.items.map((it) => [it.id, it]));
  // A row dropped on a group goes into it; on a thing, into that thing's group, or out of any.
  const move = (from: number, to: number) => {
    const it = byId.get(rows[from].id);
    const at = byId.get(rows[to].id);
    if (!it || !at || isContainer(it)) return;
    const inGroup = at.group && isContainer(byId.get(at.group)) ? at.group : null;
    onMoveInto(it.id, isContainer(at) ? at.id : inGroup);
  };
  const one = selection.size === 1 ? byId.get([...selection][0]) : null;
  return <LayersStrip className={"bd-list" + (waiting ? " waiting" : "")} rows={rows} open={open} onOpen={onOpen}
    title={t("on the board")} foldLabel={t("fold the list")} showLabel={t("show the list of what is on the board")} nameMax={NAME_MAX}
    onPick={onPick} onDouble={onShow} onHover={onHover} onRename={onRename} onMenu={onMenu} onMove={move} nameAsk={nameAsk}
    empty={query ? t("nothing here is called that") : t("nothing on the board yet")}
    top={<TextField bare type="search" className="fbar-search" label={t("find on the board")} placeholder={t("find on the board")}
      value={find} onInput={(e) => setFind(e.currentTarget.value)} onKeyDown={(e) => { if (e.key === "Escape") setFind(""); }} />}
    footTop={one && <Relations doc={doc} item={one} onPick={onRelation} inline />} width={width}
    grip={<PanelGrip min={NARROWEST} max={WIDEST} label={t("the list's width")} onWidth={onWidth} onReset={() => onWidth(null)}
      title={t("drag to set the list's width · double-click: follow the screen again")} />} />;
}
