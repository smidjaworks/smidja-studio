// The board's right-click menus (board.tsx): a relation's, a thing's (what a picture can become,
// which is the make list's, shared/make_list.tsx; then its kind's own entries, what can be made
// of it, the board's verbs), several things', and the plane's (the adds and fit); the make
// section a thing's or a selection's menu opens with. The menus' entries are worked out here;
// what a pick does is board_actions.ts's.

import { keyOf } from "../../lib/keymap.js";
import { t, tw } from "../../lib/i18n.js";
import * as api from "../../lib/api.js";
import { makeItems as pictureMakes } from "../../shared/make_list.js";
import type { MakeSubject } from "../../shared/make_list.js";
import { isMoving, ownName, pictureUrl } from "./model.js";
import type { BoardDoc, BoardItem, PictureItem, Point } from "./model.js";
import { ADDS, kindFor, nameOf, reading } from "./kinds.js";
import { scopeOf } from "./making.js";
import type { Scope } from "./making.js";
import type { CastRead } from "./cast.js";

// The menu open: on the plane, a thing (from the board or the list) or a relation; `point` the
// board point it was opened at (the plane's adds go there), `at` where on screen.
export type BoardMenu = { kind: "board" | "item" | "edge"; id: string | null; at: Point; point?: Point; fromList?: boolean };

// The make section of a thing's or a selection's menu, for what the scope holds (a character's
// card as the board's catalog `cast` has it).
export function makeItems(scope: Scope, cast: CastRead | null): MenuItem[] {
  const has = (what: "pictures" | "notes" | "colours") => reading(scope.things, what, cast).length > 0;
  const hasWords = has("notes") || has("pictures") || !!(scope.group && ownName(scope.group));
  const items: MenuItem[] = [
    ...(has("pictures") ? [{ id: "make-catalog", label: t("add to the catalog…"), desc: t("a character first, for its sides and moves; an asset or a background") }] : []),
    ...(hasWords ? [{ id: "make-prompts", label: t("prompts…"), desc: t("written from it into a generate tab") }] : []),
    ...(has("colours") || has("pictures") ? [{ id: "make-palette", label: t("palette for generate"), desc: t("the active tab's, switched on") }] : []),
    ...(has("colours") ? [{ id: "make-saved-palette", label: t("save as palette…"), desc: t("its swatches' colours, kept for every game") }] : []),
    ...(has("pictures") ? [{ id: "describe", label: t("describe the pictures"), desc: t("a note under each") }] : []),
  ];
  return items.length ? [...items, "divider"] : [];
}

// A board picture as the make list reads it: one from assets as its entry there, the board's own
// kept in assets first (the list calls `keep` when an entry is started).
export function pictureSubject(it: PictureItem): MakeSubject {
  const { kind, ref } = it.source;
  const base = { name: it.name || t("picture"), thumb: pictureUrl(it, 320), seed: null, isPicture: !isMoving(it) };
  if (kind === "library") return { ...base, key: "library:" + ref, library: ref };
  return { ...base, key: "board:" + ref, keep: () => api.library.keepBoardPictures([ref]).then((answer) => answer.ids[0]) };
}

// What a picture can become, under its head (text rows, as the board's menus are); `told`: each
// says what it makes (the bar's make, a menu of nothing else).
export function becomes(it: BoardItem, told = false): MenuItem[] {
  if (it.kind !== "picture") return [];
  return pictureMakes([pictureSubject(it)], { told, plain: true }).map((row) => (row === "divider" ? row : { ...row, icon: undefined }));
}

// The same above the picture's own lines, in its menu.
function pictureMakeItems(it: BoardItem): MenuItem[] {
  const rows = becomes(it);
  return rows.length ? [...rows, "divider"] : [];
}

function edgeItems(doc: BoardDoc, id: string | null): MenuItem[] {
  const edge = doc.edges.find((x) => x.id === id);
  return [
    { id: "name", label: t("name it…") },
    { id: "note", label: edge?.note ? t("edit the note…") : t("write a note…"), desc: t("why the two are related, in markdown") },
    { id: "loose", label: edge?.loose ? t("make it firm") : t("loose (dashed): reminds me of") },
    { id: "reverse", label: t("reverse it") },
    "divider",
    { id: "remove", label: t("remove the line"), key: keyOf("board", "remove"), danger: true },
  ];
}

function manyItems(doc: BoardDoc, selection: ReadonlySet<string>, cast: CastRead | null): MenuItem[] {
  return [
    ...makeItems(scopeOf(doc.items, selection), cast),
    { id: "group", label: t("group them"), key: keyOf("board", "group") },
    ...(selection.size === 2 ? [{ id: "relate", label: t("relate them"), key: keyOf("board", "relate") }] : []),
    { id: "move", label: t("move to board…") },
    { id: "copy", label: t("copy to board…") },
    "divider",
    { id: "remove", label: t("remove {n}", { n: selection.size }), key: keyOf("board", "remove"), danger: true },
  ];
}

// The entries a thing's kind gives it: write or open, colours…, name it…, its own.
function kindItems(it: BoardItem): MenuItem[] {
  const kind = kindFor(it);
  return [
    ...(kind.writes ? [{ id: "edit", label: it.kind === "note" && it.page ? t("open") : t("write"), key: keyOf("board", "write") }] : []),
    ...(kind.opens ? [{ id: "edit", label: t("colours…"), key: keyOf("board", "write") }] : []),
    ...(kind.named && !kind.nameFixed ? [{ id: "rename", label: t("name it…") }] : []),
    ...(kind.menu ? kind.menu(it) : []),
  ];
}

function itemItems(doc: BoardDoc, it: BoardItem, isFromList: boolean, cast: CastRead | null): MenuItem[] {
  const kind = kindFor(it);
  const group = it.group && doc.items.find((x) => x.id === it.group);
  return [
    ...(isFromList ? [{ id: "show", label: t("show on the board"), key: "dbl-click" }] : []),
    ...pictureMakeItems(it),
    ...makeItems(scopeOf(doc.items, new Set([it.id])), cast),
    ...kindItems(it),
    ...(kind.container ? [{ id: "ungroup", label: t("ungroup"), key: keyOf("board", "ungroup") }]
      : [{ id: "front", label: t("bring to front") }, { id: "back", label: t("send to back") }]),
    ...(group ? [{ id: "out", label: t("take out of {name}", { name: nameOf(group) }) }] : []),
    { id: "move", label: t("move to board…") },
    { id: "copy", label: t("copy to board…") },
    "divider",
    { id: "remove", label: kind.container ? t("remove the {kind}, keep what is in it", { kind: tw(kind.label) }) : t("remove from the board"), key: keyOf("board", "remove"), danger: true },
  ];
}

// The open menu's entries.
export function menuItems(menu: BoardMenu | null, doc: BoardDoc, selection: ReadonlySet<string>, cast: CastRead | null): MenuItem[] {
  if (!menu) return [];
  if (menu.kind === "edge") return edgeItems(doc, menu.id);
  if (menu.kind === "item") {
    const it = doc.items.find((x) => x.id === menu.id);
    if (!it) return [];
    return selection.size > 1 ? manyItems(doc, selection, cast) : itemItems(doc, it, !!menu.fromList, cast);
  }
  return [
    ...ADDS.map((add) => ({ id: add.id, label: tw(add.here), ...(add.key ? { key: add.key } : {}) })),
    "divider",
    { id: "fit", label: t("fit the board"), key: keyOf("board", "fit"), disabled: !doc.items.length },
  ];
}
