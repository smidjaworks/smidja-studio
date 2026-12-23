// The changes the board place (board.tsx) makes to its document, with nothing drawn: each answers
// the document as it is after one change (a thing patched, things removed, a group made or undone,
// a thing put into a group, the writer's notes placed, …), so the place's hooks only choose which
// to make and keep them for undo. What the document is, is model.ts's.

import { GROUP_HEAD, GROUP_PAD, RECOLOUR_OF, bounds, groupAt, isPage, newId } from "./model.js";
import type { BoardDoc, BoardEdge, BoardItem, EdgePatch, ItemPatch, MadeLink, NoteItem, Point } from "./model.js";
import { KINDS, isContainer, kindFor } from "./kinds.js";
import { tn, t } from "../../lib/i18n.js";

// Each item's group, from where it now sits: the smallest group holding its centre.
export function regroup(items: ReadonlyArray<BoardItem>): BoardItem[] {
  return items.map((it) => {
    if (isContainer(it)) return it;
    const group = groupAt(items, it);
    if ((group?.id || null) === (it.group || null)) return it;
    const { group: _was, ...rest } = it;
    return group ? { ...rest, group: group.id } : rest;
  });
}

// The item with the patch's fields; a field patched to undefined goes.
export function patched(item: BoardItem, patch: ItemPatch): BoardItem {
  const next: Record<string, unknown> = { ...item, ...patch };
  // Object.keys names only the patch's own fields.
  for (const key of Object.keys(patch)) if (patch[key as keyof ItemPatch] === undefined) delete next[key];
  return next as BoardItem; // a patch only sets fields of the item's own kind (ItemPatch)
}

// The relation with the patch's fields; it stays firm and loses a blank note.
export function patchedEdge(edge: BoardEdge, patch: EdgePatch): BoardEdge {
  const { loose, ...rest } = { ...edge, ...patch };
  const next: BoardEdge = loose ? { ...rest, loose: true } : rest;
  if (!next.note?.trim()) delete next.note;
  return next;
}

// A recoloured picture beside the one it was made from (still on the board, or the picture alone),
// the two related.
export function withRecolour(doc: BoardDoc, fromId: string, item: BoardItem): BoardDoc {
  const next = withItems(doc, [item]);
  if (!doc.items.some((it) => it.id === fromId)) return next;
  return { ...next, edges: [...next.edges, { id: newId(), from: item.id, to: fromId, label: RECOLOUR_OF }] };
}

export const withItems = (doc: BoardDoc, items: ReadonlyArray<BoardItem>): BoardDoc => ({ ...doc, items: regroup([...doc.items, ...items]) });

// The board without these things and the relations to them.
export const without = (doc: BoardDoc, ids: ReadonlySet<string>): BoardDoc => ({
  items: regroup(doc.items.filter((it) => !ids.has(it.id))),
  edges: doc.edges.filter((e) => !ids.has(e.from) && !ids.has(e.to)),
});

// The group gone, what it held kept where it is.
export const ungrouped = (doc: BoardDoc, id: string): BoardDoc => ({
  ...doc,
  items: doc.items.filter((it) => it.id !== id).map((it) => {
    if (it.group !== id) return it;
    const { group: _was, ...rest } = it;
    return rest;
  }),
  edges: doc.edges.filter((e) => e.from !== id && e.to !== id),
});

export const reversed = (doc: BoardDoc, id: string): BoardDoc =>
  ({ ...doc, edges: doc.edges.map((e) => (e.id === id ? { ...e, from: e.to, to: e.from } : e)) });

// The thing drawn over the rest, or under them.
export function toFront(doc: BoardDoc, id: string): BoardDoc {
  const it = doc.items.find((x) => x.id === id) as BoardItem; // the menu that asks names a thing on the board
  return { ...doc, items: [...doc.items.filter((x) => x.id !== id), it] };
}
export function toBack(doc: BoardDoc, id: string): BoardDoc {
  const it = doc.items.find((x) => x.id === id) as BoardItem; // the menu that asks names a thing on the board
  return { ...doc, items: [it, ...doc.items.filter((x) => x.id !== id)] };
}

// Where a thing put into a group from the list goes: into its frame, under what it holds (the
// group grows to take it); out of its group: to the right of everything on the board, at the same height.
function placeIn(doc: BoardDoc, it: BoardItem, groupId: string | null): { at: Point; grown: BoardItem | null } | null {
  if (!groupId) {
    const all = bounds(doc.items.filter((x) => x.id !== it.id));
    return { at: { x: all ? all.x + all.w + 40 : it.x, y: it.y }, grown: null };
  }
  const group = doc.items.find((x) => x.id === groupId);
  if (!group) return null;
  const held = bounds(doc.items.filter((x) => x.group === groupId && x.id !== it.id));
  const at = { x: group.x + GROUP_PAD, y: held ? held.y + held.h + GROUP_PAD : group.y + GROUP_HEAD };
  return { at, grown: { ...group, w: Math.max(group.w, at.x + it.w + GROUP_PAD - group.x), h: Math.max(group.h, at.y + it.h + GROUP_PAD - group.y) } };
}

export function movedInto(doc: BoardDoc, id: string, groupId: string | null): BoardDoc {
  const it = doc.items.find((x) => x.id === id);
  if (!it || isContainer(it) || (it.group || null) === groupId) return doc;
  const place = placeIn(doc, it, groupId);
  if (!place) return doc;
  const { at, grown } = place;
  const items = doc.items.map((x) => (x.id === id ? { ...x, x: Math.round(at.x), y: Math.round(at.y) } : grown && x.id === grown.id ? grown : x));
  return { ...doc, items: regroup(items) };
}

// The things a make was kept on, each with the made link (the last 12 kept).
export function withMade(doc: BoardDoc, owners: ReadonlyArray<BoardItem>, link: MadeLink): BoardDoc {
  const ids = new Set(owners.map((owner) => owner.id));
  return { ...doc, items: doc.items.map((it) => (ids.has(it.id) ? { ...it, made: [...(it.made || []), link].slice(-12) } : it)) };
}

// "describe the pictures": what the describe pipeline said of each, as a note under it.
export const describedNotes = (pictures: ReadonlyArray<BoardItem>, said: Record<string, string>): BoardItem[] =>
  pictures.filter((p) => said[p.id])
    .map((p) => KINDS.note.create({ x: p.x, y: p.y + p.h + 28 }, { w: Math.max(220, p.w), h: 140, text: said[p.id] }));

// What leaves with a board's export, as far as the page knows it: "13 things · 3 groups · 6
// relations · 5 pictures" (a part there is none of is left out; "empty" for a board with nothing).
export function leavesLine(doc: BoardDoc): string {
  const groups = doc.items.filter(isContainer).length;
  const pictures = doc.items.filter((it) => kindFor(it).reads === "pictures").length;
  const parts = [
    doc.items.length - groups && tn(doc.items.length - groups, "{n} thing", "{n} things"),
    groups && tn(groups, "{n} group", "{n} groups"),
    doc.edges.length && tn(doc.edges.length, "{n} relation", "{n} relations"),
    pictures && tn(pictures, "{n} picture", "{n} pictures"),
  ].filter(Boolean);
  return parts.join(" · ") || t("empty");
}

// A thing's prompt makes, each label ("6 prompts · tab 2") with how many times the thing has it.
function promptMakes(item: BoardItem): Map<string, number> {
  const times = new Map<string, number>();
  for (const link of item.made || []) if (link.kind === "prompts") times.set(link.label, (times.get(link.label) || 0) + 1);
  return times;
}

// The prompts the board itself made that wait in generate (handoff.tsx): how many, and the
// things they were made from. A make kept on several things (a selection's, the whole board's)
// is one make: a label is counted as many times as the thing that has it most has it, not once
// for every thing it is kept on.
export function waitingOf(doc: BoardDoc): { prompts: number; things: BoardItem[] } {
  const most = new Map<string, number>();
  const things = doc.items.filter((it) => {
    const mine = promptMakes(it);
    for (const [label, times] of mine) most.set(label, Math.max(most.get(label) || 0, times));
    return mine.size > 0;
  });
  const prompts = [...most].reduce((n, [label, times]) => n + (parseInt(label, 10) || 0) * times, 0);
  return { prompts, things };
}

// The page open in its drawer, while it is still a page on this board (undo or "make it a note"
// closes it), and the swatch open in its sheet.
export const openPageOf = (doc: BoardDoc, id: string | null): NoteItem | undefined =>
  (id ? doc.items.find((it): it is NoteItem => it.id === id && isPage(it)) : undefined);
