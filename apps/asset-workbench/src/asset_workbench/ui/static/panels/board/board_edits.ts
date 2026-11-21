// The board place's own verbs (board.tsx), the same for every kind: add, remove, group and ungroup,
// relate and reverse, a picture's colours as a swatch, a thing into a group, bring to front, and
// opening a thing to write it. Each is one step of undo; the document's changes are board_model.ts's.

import * as api from "../../lib/api.js";
import { useBanner } from "../../ui/banner.js";
import { readImageFile } from "../../shared/picker.js";
import { about, bounds, coloursOf, freeSpot, newId, pictureUrl } from "./model.js";
import type { BoardItem, PictureItem, Point } from "./model.js";
import { KINDS, isContainer, kindFor, pickedItem } from "./kinds.js";
import type { BoardPicture } from "./picture_dialog.js";
import { movedInto, regroup, reversed, toBack, toFront, ungrouped, withItems, without } from "./board_model.js";
import type { DocState, Selection } from "./board_doc.js";
import type { ViewState } from "./board_view.js";

type EditsOptions = { docs: DocState; sel: Selection; views: ViewState };

// `near`: the thing was given no point of its own (the dock, a key, a paste), so it goes in free
// space nearest that one (model.ts, freeSpot) and is brought into view.
export type AddOptions = { select?: boolean; write?: boolean; near?: Point };

// Adding: a thing selected once it is on the board, and written at once when asked (`write`: a
// note in place, a page in its drawer); pictures dropped, pasted or chosen. One put at a point (a
// double-click, a drop, the board's menu) stays there; one with none (`near`, `isFree`) goes in
// free space near the middle of the view.
function useAdding({ docs, sel, views }: EditsOptions) {
  const showBanner = useBanner();
  const add = (made: BoardItem, { select = true, write = false, near }: AddOptions = {}) => {
    const item = near ? { ...made, ...freeSpot(docs.current().items, about(near, made)) } : made;
    docs.change((doc) => withItems(doc, [item]));
    if (near) views.reveal(item);
    if (select) sel.select(new Set([item.id]));
    if (write) { if (item.kind === "note" && item.page) sel.setPageOpen(item.id); else sel.setEditing(item.id); }
  };
  // Several things at once (a character's parts laid out), selected: one step of undo.
  const addAll = (items: BoardItem[]) => {
    docs.change((doc) => withItems(doc, items));
    sel.select(new Set(items.map((item) => item.id)));
    views.reveal(items[0]);
  };
  const addNote = (p: Point, isPage = false) => add(KINDS.note.create(p, { page: isPage }), { write: true });
  const addNoteInView = (isPage = false) =>
    add(KINDS.note.create(views.centreOfView(), { page: isPage }), { write: true, near: views.centreOfView() });
  const addPicture = (answer: BoardPicture, p: Point, isFree = false) =>
    add(pickedItem(answer, p), isFree ? { near: p } : {});
  const upload = (files: File[], p: Point, isFree = false) => {
    files.filter((file) => file.type.startsWith("image/")).forEach((file, i) => {
      readImageFile(file)
        .then((read) => api.board.picture({ upload: { name: read.name, data: read.data } }))
        .then((answer) => addPicture(answer, { x: p.x + i * 30, y: p.y + i * 30 }, isFree))
        .catch((e) => showBanner.error(e));
    });
  };
  const pictureColours = (item: PictureItem) => coloursOf(pictureUrl(item, 200));
  const coloursFrom = (item: PictureItem) => pictureColours(item)
    .then((colours) => add(KINDS.swatch.create({ x: item.x, y: item.y + item.h + 16 }, { colours })))
    .catch((e) => showBanner.error(e));
  return { add, addAll, addNote, addNoteInView, addPicture, upload, pictureColours, coloursFrom };
}

// Grouping and relating: a group round the things selected, its name field asked for; a relation
// between two (the one there already, if any), its name field asked for.
function useGrouping({ docs, sel }: EditsOptions) {
  const groupSelected = () => {
    const chosen = docs.current().items.filter((it) => sel.selection.has(it.id) && !isContainer(it));
    const frame = bounds(chosen);
    if (!frame) return;
    const item = KINDS.group.create(frame);
    docs.change((doc) => ({ ...doc, items: regroup([item, ...doc.items]) }));
    sel.setSelection(new Set([item.id]));
    sel.focusName();
  };
  const ungroup = (id: string) => {
    docs.change((doc) => ungrouped(doc, id));
    sel.setSelection(new Set());
  };
  const relate = (from: string, to: string) => {
    const there = docs.current().edges.find((e) => e.from === from && e.to === to);
    if (there) { sel.selectEdge(there.id); return; }
    const edge = { id: newId(), from, to, label: "" };
    docs.change((doc) => ({ ...doc, edges: [...doc.edges, edge] }));
    sel.selectEdge(edge.id);
    sel.focusName();
  };
  return { groupSelected, ungroup, relate, reverse: (id: string) => docs.change((doc) => reversed(doc, id)) };
}

export function useBoardEdits(options: EditsOptions) {
  const { docs, sel, views } = options;
  const removeSelected = () => {
    if (sel.selEdge) {
      const gone = sel.selEdge;
      docs.change((doc) => ({ ...doc, edges: doc.edges.filter((e) => e.id !== gone) }));
      sel.setSelEdge(null);
      return;
    }
    if (!sel.selection.size) return;
    const gone = sel.selection;
    docs.change((doc) => without(doc, gone));
    sel.setSelection(new Set());
  };
  // Writing a relation's note is one step of undo, as writing a note is.
  const startEdgeNote = (id: string | null) => { if (id) { docs.remember(); sel.selectEdge(id); } sel.setNoteEdit(id); };
  // Writing is one step of undo. A page or a swatch opens in its sheet, selected; a sticky is written
  // in place.
  const startEdit = (id: string | null) => {
    if (!id) { sel.setEditing(null); return; }
    docs.remember();
    const it = docs.current().items.find((x) => x.id === id);
    if ((it?.kind === "note" && it.page) || kindFor(it).opens) { sel.select(new Set([id])); sel.setPageOpen(id); }
    // A swatch stays in sight above its sheet. The sheet is as tall as its colours, so this keeps
    // clear of the most it can be (style.css: .bd-swatch-drawer, max-height min(60%, 520px)).
    if (it && kindFor(it).opens) views.keepAbove(it, views.size.height - Math.min(views.size.height * 0.6, 520) - 16);
    else sel.setEditing(id);
  };
  return {
    ...useAdding(options), ...useGrouping(options), removeSelected, startEdgeNote, startEdit,
    moveInto: (id: string, groupId: string | null) => docs.change((doc) => movedInto(doc, id, groupId)),
    toFront: (id: string) => docs.change((doc) => toFront(doc, id)),
    toBack: (id: string) => docs.change((doc) => toBack(doc, id)),
  };
}

export type Edits = ReturnType<typeof useBoardEdits>;
