// What the board editor's controls do (board.tsx): the bar's and the menus' actions, an add put at a
// point, a row of the list picked or framed, a made chip followed, and the [[links]] of a note.

import { useMemo } from "../../vendor/hooks.module.js";
import { toggleTodo } from "../../lib/markdown.js";
import type { MarkdownOptions } from "../../lib/markdown.js";
import { toggled } from "../../lib/collections.js";
import { t } from "../../lib/i18n.js";
import { useBanner } from "../../ui/banner.js";
import * as api from "../../lib/api.js";
import { isMake, runMake } from "../../shared/make_list.js";
import type { RecolourLive } from "../../shared/recolour_open.js";
import type { BoardItem, ItemPatch, MadeLink, Point } from "./model.js";
import { freeSpot } from "./model.js";
import { withRecolour } from "./board_model.js";
import { ADDS, ADD_KEPT, isContainer, kindFor, nameOf, pickedItem } from "./kinds.js";
import { scopeOf } from "./making.js";
import { IN_CATALOG } from "./board_making.js";
import type { BoardState } from "./board_state.js";
import type { BarAction } from "./selection_bar.js";
import { pictureSubject } from "./board_menus.js";
import type { BoardMenu } from "./board_menus.js";

// The one thing selected, or null.
export const oneSelected = (board: BoardState): BoardItem | null =>
  (board.sel.selection.size === 1 ? board.docs.current().items.find((it) => board.sel.selection.has(it.id)) ?? null : null);

// What the bar's buttons, the menus' last entries and the keys ask for.
function useAction(board: BoardState) {
  const { sel, edits, pen } = board;
  return (what: BarAction | string) => {
    const one = oneSelected(board);
    if (what === "remove") edits.removeSelected();
    else if (what === "group") edits.groupSelected();
    else if (what === "relate" && sel.selection.size === 2) { const [a, b] = [...sel.selection]; edits.relate(a, b); }
    else if (what === "reverse" && sel.selEdge) edits.reverse(sel.selEdge);
    else if (what === "note" && sel.selEdge) edits.startEdgeNote(sel.selEdge);
    else if (what === "colours" && one?.kind === "picture") edits.coloursFrom(one);
    else if (what === "edit" && one && (kindFor(one).writes || kindFor(one).opens)) edits.startEdit(one.id);
    else if (what === "draw" && one && kindFor(one).draws) pen.startPen(one.id);
  };
}

// Picking a row of the list, framing one, and showing a thing in the middle of the view.
function useListRows(board: BoardState) {
  const { docs, sel, views, pen } = board;
  const show = (item: BoardItem) => { sel.select(new Set([item.id])); views.centreOn(item); };
  // A row picked: the thing selected (shift or ctrl: added or taken off) and, when it is off
  // screen, brought into view at the same zoom.
  const pickRow = (id: string, e: MouseEvent) => {
    if (pen.pen) return;
    sel.setSelEdge(null);
    sel.setNoteEdit(null);
    if (e.shiftKey || e.ctrlKey || e.metaKey) { sel.setSelection((was) => toggled(was, id)); return; }
    sel.setSelection(new Set([id]));
    if (sel.editing && sel.editing !== id) sel.setEditing(null);
    const it = docs.current().items.find((x) => x.id === id) as BoardItem; // a row is a thing on the board
    if (views.isAway(it)) show(it);
  };
  // A double-click on a row that has no name to type: the view framed on it (a group with what it holds).
  const frameRow = (id: string) => {
    const items = docs.current().items;
    const it = items.find((x) => x.id === id);
    if (!it) return;
    sel.select(new Set([id]));
    views.frameThings(isContainer(it) ? [it, ...items.filter((x) => x.group === id)] : [it]);
  };
  return { show, pickRow, frameRow };
}

// The links from notes: a [[name]] shows the thing so named, a to-do ticks in the note's text.
function useLinks(board: BoardState, show: (item: BoardItem) => void) {
  const { docs } = board;
  const named = useMemo(() => {
    const byName = new Map<string, BoardItem>();
    for (const it of docs.doc?.items || []) {
      const kind = kindFor(it);
      const name = nameOf(it).trim().toLowerCase();
      if (name && (kind.named || kind.writes) && !byName.has(name)) byName.set(name, it);
    }
    return byName;
  }, [docs.doc]);
  const mdFor = (item: BoardItem): MarkdownOptions => ({
    onToggle: (line) => { if (item.kind === "note") docs.patchItem(item.id, { text: toggleTodo(item.text, line) }); },
    link: (name) => {
      const found = named.get(name.toLowerCase());
      return found && found.id !== item.id ? { title: t("show {name} on the board", { name }), onOpen: () => show(found) } : null;
    },
  });
  return { named, mdFor };
}

// A make… entry picked. `makeOf`: for these things (the hand-off's: the selection, or everything
// on the board). `make`: for a thing (its menu, a character's bar) or, with several selected, for
// them all.
function useMake(board: BoardState) {
  const { docs, sel, making } = board;
  const makeOf = (id: string, ids: ReadonlySet<string>) => {
    const scope = scopeOf(docs.current().items, ids);
    if (id === "make-prompts") making.openPrompts(scope);
    else if (id === "make-catalog") making.setMaking({ what: "catalog", scope });
    else if (id === "make-palette") making.giveColours(scope);
    else if (id === "make-saved-palette") making.setMaking({ what: "saved-palette", scope });
    else making.describeAll(scope);
  };
  // A make is picked from a thing's menu, so `ownerId` names one.
  const make = (id: string, ownerId: string | null) => makeOf(id, sel.selection.size > 1 ? sel.selection : new Set([ownerId as string]));
  return { make, makeOf };
}

// What a picture's "recolour…" hears when the new picture is kept: it is put beside the one it was
// made from, a "recolour of" relation between the two, as one step of undo.
function useRecoloured(board: BoardState) {
  const { docs, sel, views } = board;
  const showBanner = useBanner();
  return (from: BoardItem): RecolourLive => ({
    onMade: (made) => {
      api.board.picture({ library_id: made.picture.id }).then((answer) => {
        const drawn = pickedItem(answer, { x: 0, y: 0 });
        const item = { ...drawn, ...freeSpot(docs.current().items, { x: from.x + from.w + 24, y: from.y, w: drawn.w, h: drawn.h }) };
        docs.change((doc) => withRecolour(doc, from.id, item));
        sel.select(new Set([item.id]));
        views.reveal(item);
      }).catch((error) => showBanner.error(error));
    },
  });
}

// The make list's entry picked on a picture (its menu, its bar): a board's own picture is kept in
// assets first.
function usePictureMake(board: BoardState) {
  const showBanner = useBanner();
  const recoloured = useRecoloured(board);
  return (id: string, itemId: string | null) => {
    const it = board.docs.current().items.find((x) => x.id === itemId);
    if (it?.kind === "picture") runMake(id, [pictureSubject(it)], { recolour: recoloured(it), plain: true }).catch((error) => showBanner.error(error));
  };
}

// A thing's or the plane's menu entry picked.
function useMenuPick(board: BoardState, action: (what: string) => void, rows: ReturnType<typeof useListRows>) {
  const { docs, sel, edits, pen, others, menu, setMenu, lists } = board;
  const makeFrom = useMake(board).make;
  const showBanner = useBanner();
  const pictureMake = usePictureMake(board);
  const edgePick = (id: string, edgeId: string) => {
    if (id === "name") sel.focusName();
    else if (id === "note") edits.startEdgeNote(edgeId);
    else if (id === "loose") docs.patchEdge(edgeId, { loose: !docs.current().edges.find((e) => e.id === edgeId)?.loose });
    else action(id);
  };
  const itemPick = (id: string, itemId: string, isFromList: boolean) => {
    const it = docs.current().items.find((x) => x.id === itemId) as BoardItem; // the menu was opened on this thing
    const menuContext = { patch: (patch: ItemPatch) => docs.patchItem(itemId, patch), coloursFrom: () => { if (it.kind === "picture") edits.coloursFrom(it); },
      draw: () => pen.startPen(itemId), openCatalog: board.props.onCatalog ?? null };
    if (kindFor(it).act?.(id, it, menuContext)) return;
    if (id === "move" || id === "copy") others.setAsking({ what: "send", copy: id === "copy", ids: sel.selection.size > 1 ? sel.selection : new Set([itemId]) });
    else if (id === "edit") edits.startEdit(itemId);
    else if (id === "rename") { if (isFromList && lists.isListOpen) lists.setNameAsk({ id: itemId }); else sel.focusName(); }
    else if (id === "ungroup") edits.ungroup(itemId);
    else if (id === "front") edits.toFront(itemId);
    else if (id === "back") edits.toBack(itemId);
    else if (id === "out") edits.moveInto(itemId, null);
    else if (id === "show") rows.frameRow(itemId);
    else action(id);
  };
  return (id: string) => {
    const opened = menu as BoardMenu; // the menu's entries are only picked while it is open
    setMenu(null);
    if (isMake(id)) pictureMake(id, opened.id);
    else if (id.startsWith("make-") || id === "describe") makeFrom(id, opened.id);
    else if (opened.kind === "edge") edgePick(id, opened.id as string); // a relation's menu names it
    else if (opened.kind === "item") itemPick(id, opened.id as string, !!opened.fromList); // a thing's menu names it
    else if (id === "fit") board.views.fit(docs.current().items);
    else putAt(board, id, opened.point as Point); // the plane's menu is opened at a point
  };
}

// The chat shown (the empty board's filled button, the palette): its drawer, in place of a page's
// or a swatch's sheet, or, pinned, the column already beside the board (chat.tsx).
export function showChat(board: BoardState): void {
  if (!board.talk.isPinned) board.sel.setPageOpen(null);
  board.talk.setOpen(true);
}

// What the board's menu puts at its point (kinds.tsx, `adds`), and, `isFree`, what the dock and
// the empty board put in free space near `p`, the middle of the view (board_edits.ts, `near`).
export function putAt(board: BoardState, id: string, p: Point, isFree = false): void {
  const near = isFree ? { near: p } : {};
  [...ADDS, ADD_KEPT].find((add) => add.id === id)?.put(p, {
    add: (item, opts) => board.edits.add(item, { ...opts, ...near }),
    shelf: (tab, at) => board.shelf.open(tab, isFree ? null : at),
    draw: () => board.pen.startPen(),
  });
}

// The dock's *add…* closes the shelf it opened.
export function putInView(board: BoardState, id: string): void {
  if (id === ADD_KEPT.id && board.shelf.isOpen) board.shelf.close();
  else putAt(board, id, board.views.centreOfView(), true);
}

export function useBoardActions(board: BoardState) {
  const { props } = board;
  const action = useAction(board);
  const rows = useListRows(board);
  const links = useLinks(board, rows.show);
  const pickMenu = useMenuPick(board, action, rows);
  const followMade = (_item: BoardItem, link: MadeLink) => {
    if (IN_CATALOG.has(link.kind)) { if (props.onCatalog && link.ref) props.onCatalog(link.kind, link.ref); }
    else if (link.tab && props.onOpenTab) props.onOpenTab(link.tab);
  };
  const makes = useMake(board);
  const pictureMake = usePictureMake(board);
  // A bar's make: the make list's entry on the picture, else what the board makes from the thing.
  const make = (id: string, ownerId: string | null) => (isMake(id) ? pictureMake(id, ownerId) : makes.make(id, ownerId));
  return { action, ...rows, ...links, pickMenu, followMade, ...makes, make };
}

export type BoardActions = ReturnType<typeof useBoardActions>;
