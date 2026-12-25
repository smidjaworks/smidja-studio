// What each kind of thing on a board is: one entry per kind, holding all that the place (board.tsx),
// the canvas (canvas.tsx) and make… (make.tsx) need to know of it. A new kind is an
// entry here and a `@kind` cleaner in board.py; only code about one kind alone (a drawing's strokes,
// a character's card, a swatch's colours) still tests `kind`.
//
// An entry has:
//   label       what the bar calls it
//   container   holds the things whose centre is in its frame, drawn behind them, taken by its
//               title; making from it takes what it holds (a group)
//   named       has a name: a double-click or "name it…" puts the bar's name field on it, and a
//               note's [[name]] can point at it; `namePlaceholder` is that field's
//   nameFixed   its name is not the board's to change (a character's is the catalog's): no name
//               field, no "name it…"
//   plays       whether it plays on the board's clock (a moving picture, a character's card), so
//               the head's *animate* switch is drawn (live.tsx)
//   writes      has markdown text: a double-click or Enter writes it (a page: opens it); [[name]]
//               can point at it
//   opens       is changed in a sheet of its own: a double-click, Enter or "colours…" opens it (a
//               swatch's colours, swatch.tsx)
//   draws       is drawn with the pen: a double-click, Enter or "draw into" picks the pen up to
//               draw into it (a drawing, ink.tsx)
//   keepsShape  a resize keeps its shape unless shift is held
//   tall(item, cast)  how high it is, when its height is its content's and not the person's (a
//               character's card: what the board's catalog `cast` has of it); null while that is
//               not known.
//               Its `h` follows (board_state.ts) and its handle changes its width only
//   reads       what make… reads of it: "pictures" (its `source`), "notes" (its `text`) or
//               "colours" (its `colours`)
//   readsAs(item, cast)  the things make… reads in its place, each read by its own kind's `reads`
//               (a character's card: its portrait and references as pictures, its words as a
//               note, from the board's catalog `cast`)
//   create(at, fields)  a new one: `at` the board point it goes at (a picture's centre; for a
//                       container, the frame of what it is to hold)
//   nameOf(item)        what it is called in a list, a relation or a [[link]]
//   Body                what is drawn in its frame: {item, zoom, editing, mdOpts, onText, onDone}
//   bar(item, ctx)      the bar's controls while it alone is selected
//   menu(item)          the entries of its own in its right-click menu; act(id, item, ctx) does one
//   adds                its entries in the board's dock, the empty board and the board's menu:
//                       {id, label, here, icon, key?, desc, put(point, ctx), kept?}; one that is
//                       `kept` is chosen on the shelf (`ctx.shelf(tab, point)`), and in the dock and
//                       on the empty board they are all the one *add…* (DOCK_ADDS)
//   icon(item)          its icon in the board's list (list.tsx), drawn in its thumbnail's place
//   line(item)          what the list says under its name (a note's words, a drawing's strokes)
//   thumb(item)         its thumbnail in the list, when it is more than its icon (a picture, a swatch)
//
// `ctx` is the place's: patch(patch, opts), edit(), draw() (the pen, into it), remove(), coloursFrom(), count(id) (what a container holds),
// nameField (the bar's), add(item, {write?}), shelf(tab, point) (the shelf, its first thing for there),
// pictures (the board's), colours(picture) (a picture's colours), boardColours (the swatches'),
// things (everything on the board), put(items) (several things at once, one step of undo),
// makes and make(id) (the make… entries for it and a pick of one), openCatalog(kind, id).
// The bodies, bars and thumbnails drawn are kind_parts.tsx's.

import type { ComponentChildren, ComponentType, JSX } from "preact";
import { countsOf, titleOf } from "../../lib/markdown.js";
import type { MarkdownOptions } from "../../lib/markdown.js";
import { IconImage, IconNote, IconPage, IconPalette, IconPencil, IconPlus, IconRectDashed, IconUser, IconVolume } from "../../ui/icons.js";
import type { IconProps } from "../../ui/icons.js";
import { t, tn, w } from "../../lib/i18n.js";
import { GROUP_HEAD, GROUP_PAD, frameOf, isMoving, newId } from "./model.js";
import type {
  BoardItem, ChangeOptions, CharacterItem, Frame, GroupItem, InkItem, ItemPatch, NoteItem, PictureItem, PictureSource, Point, SoundItem, SwatchItem,
} from "./model.js";
import { SoundBar, SoundBody } from "./sound.js";
import { createCharacter, heightOf, readingsOf } from "./cast.js";
import type { CastRead } from "./cast.js";
import { CharacterBar, CharacterBody } from "./character.js";
import { Ink } from "./ink.js";
import { FIRST_COLOUR, swatchWidth } from "./swatch_model.js";
import {
  GroupBar, InkBar, NoteBar, NoteBody, PictureBar, PictureBody, PictureThumb, SwatchBar, SwatchBody, SwatchThumb, asPage, sizeOf,
} from "./kind_parts.js";

// What the server answers for a picture or a sound put on the board.
export type BoardPicture = Answer<"chooseBoardPicture">;
// The shelf's tabs (shelf.tsx).
export type ShelfTab = "pictures" | "animations" | "sounds" | "characters";

type Reads = "pictures" | "notes" | "colours";

// What a thing's bar and menu are handed by the place (selection_bar.tsx, board.tsx).
export type KindContext = {
  patch: (patch: ItemPatch, opts?: ChangeOptions) => void;
  edit: () => void;
  draw: () => void;
  remove: () => void;
  coloursFrom: () => void;
  count: (id: string) => number;
  nameField: ComponentChildren;
  pictures: PictureItem[];
  colours: (picture: PictureItem) => Promise<string[]>;
  boardColours: string[];
  things: ReadonlyArray<BoardItem>;
  put: (items: BoardItem[]) => void;
  makes: MenuItem[];
  // What a still picture can become (the make list, each entry saying what it makes); `make` takes these too.
  becomes: MenuItem[];
  make: (id: string) => void;
  openCatalog: OnCatalog | null;
};
// A character, asset or background shown in the catalog; a character on one of its views
// (`view`: sides, moves).
export type OnCatalog = (kind: string, id: string, view?: "sides" | "moves") => void;
type MenuContext = Pick<KindContext, "patch" | "coloursFrom" | "draw" | "openCatalog">;
// What an add is handed: `add` puts a thing on the board (`write`: written at once), `shelf` opens
// the shelf on a tab (null: the last one) for a point, `draw` picks the pen up.
type AddContext = { add: (item: BoardItem, opts?: { write?: boolean }) => void; shelf: (tab: ShelfTab | null, point: Point) => void; draw: () => void };
export type BodyProps<I> = {
  item: I;
  zoom: number;
  editing: boolean;
  mdOpts: MarkdownOptions | null;
  onText: (text: string) => void;
  onDone: () => void;
};

export type KindAdd = {
  id: string;
  label: string;
  here: string;
  icon: ComponentType<IconProps>;
  key?: string;
  desc: string;
  put: (point: Point, ctx: AddContext) => void;
  kept?: boolean;
};

// A kind's entry, for items of the kind `I`. Its functions are written as methods so an entry for
// one kind serves where any kind's is asked for (kindFor), each called with its own kind's items.
type Kind<I extends BoardItem = BoardItem> = {
  label: string;
  container?: boolean;
  named?: boolean;
  namePlaceholder?: string;
  nameFixed?: boolean;
  writes?: boolean;
  opens?: boolean;
  draws?: boolean;
  keepsShape?: boolean;
  reads?: Reads;
  readsAs?(item: I, cast: CastRead | null): BoardItem[];
  tall?(item: I, cast: CastRead | null): number | null;
  plays?(item: I): boolean;
  nameOf(item: I): string;
  icon(item: I): ComponentType<IconProps>;
  line(item: I): string;
  thumb?(item: I): JSX.Element;
  Body?(props: BodyProps<I>): JSX.Element;
  bar?(item: I, ctx: KindContext): JSX.Element;
  menu?(item: I): MenuItem[];
  act?(id: string, item: I, ctx: MenuContext): boolean;
  adds?: KindAdd[];
  // Each kind's own maker, with its own fields; KINDS keeps its type (`KINDS.note.create`).
  create?(...args: never[]): I;
};

type NoteFields = { page?: boolean; text?: string; w?: number; h?: number };
type PictureFields = { source: PictureSource; name?: string; file?: string; w: number; h: number };

const createNote = (at: Point, { page = false, text = "", w, h }: NoteFields = {}): NoteItem => ({
  id: newId(), kind: "note", x: Math.round(at.x), y: Math.round(at.y),
  w: w ?? sizeOf(page)[0], h: h ?? sizeOf(page)[1], text, ...(page ? { page: true } : {}),
});
// `at` is its centre; `w` and `h` its frame, already fitted.
// `file` is the name it came with (fox girl.PNG), kept for the board file whatever it is renamed.
const createPicture = (at: Point, { source, name = "", file, w, h }: PictureFields): PictureItem => ({
  id: newId(), kind: "picture", x: Math.round(at.x - w / 2), y: Math.round(at.y - h / 2),
  w, h, source, name, ...(file ? { file } : {}),
});
const createSwatch = (at: Point, { colours = [] }: { colours?: string[] } = {}): SwatchItem => ({
  id: newId(), kind: "swatch", x: Math.round(at.x), y: Math.round(at.y), w: swatchWidth(colours.length), h: 46, colours,
});
// A sound's card, its middle at `at`; `w` and `h` as the server answers them for a track.
type SoundFields = { source: PictureSource; name?: string; w: number; h: number };
const createSound = (at: Point, { source, name = "", w, h }: SoundFields): SoundItem => ({
  id: newId(), kind: "sound", x: Math.round(at.x - w / 2), y: Math.round(at.y - h / 2), w, h, source, name,
});
// What the server answered for a choice (`POST /board/picture`), as a thing at `at`: a library
// track is a sound, the rest a picture, one that moves sized so it can be seen.
export function pickedItem(answer: BoardPicture, at: Point): BoardItem {
  if (answer.kind === "sound") return createSound(at, { source: answer.source, name: answer.name, w: answer.w, h: answer.h });
  return createPicture(at, { ...frameOf(answer.w, answer.h, !!answer.source.media), source: answer.source, name: answer.name || "", file: answer.file });
}
// `at` is the frame of what it holds; the title sits above it.
const createGroup = (at: Frame): GroupItem => ({ id: newId(), kind: "group", x: at.x - GROUP_PAD, y: at.y - GROUP_HEAD, w: at.w + 2 * GROUP_PAD, h: at.h + GROUP_HEAD + GROUP_PAD, name: "" });

// A note's line in the list: a page's to-dos, else its words.
function noteLine(item: NoteItem): string {
  const counts = countsOf(item.text || "");
  if (item.page && counts.todos > 0) return `${t("page")} · ${t("{done} / {all} to-dos", { done: counts.done, all: counts.todos })}`;
  return `${item.page ? t("page") : t("note")} · ${tn(counts.words, "{n} word", "{n} words")}`;
}

// A picture's line in the list: what it is when it moves (a sheet with the animation it shows).
function pictureLine(item: PictureItem): string {
  if (!isMoving(item)) return t("picture");
  if (item.source.media !== "sheet") return t("animation");
  return item.source.anim ? `${t("sheet")} · ${item.source.anim}` : t("sheet");
}

// Each kind's own lines on the board's right-click menu: words, as the board's menus are. They stand
// apart from KINDS, whose add entries wear icons, since they are another menu.
const noteMenu = (it: NoteItem): MenuItem[] => [{ id: "page", label: it.page ? t("make it a note") : t("make it a page") }];
const pictureMenu = (): MenuItem[] => [{ id: "colours", label: t("its colours, as a swatch") }];
// Its sides and its moves are made on its page in the catalog.
const characterMenu = (): MenuItem[] => [
  { id: "sides", label: t("sides…"), desc: t("on its page in the catalog") },
  { id: "moves", label: t("moves…"), desc: t("on its page in the catalog") },
];
const inkMenu = (): MenuItem[] => [{ id: "draw", label: t("draw into") }];

// Each kind's entry, checked against Kind for its own items (`satisfies` keeps each one's `create`).
export const KINDS = {
  note: {
    label: w("note"),
    writes: true,
    reads: "notes",
    create: createNote,
    nameOf: (it) => titleOf(it.text) || (it.page ? t("untitled page") : t("note")),
    icon: (it) => (it.page ? IconPage : IconNote),
    line: noteLine,
    Body: NoteBody,
    bar: (it, ctx) => <NoteBar item={it} ctx={ctx} />,
    menu: noteMenu,
    act: (id, it, ctx) => {
      if (id !== "page") return false;
      ctx.patch(asPage(it, !it.page));
      return true;
    },
    adds: [
      { id: "note", label: w("note"), here: w("note here"), icon: IconNote, key: "dbl-click", desc: w("a short sticky: a thought or a comment; double-click the board"),
        put: (p, ctx) => ctx.add(createNote(p), { write: true }) },
      { id: "page", label: w("page"), here: w("page here"), icon: IconPage, desc: w("a document: long or formatted text, opened to read and write"),
        put: (p, ctx) => ctx.add(createNote(p, { page: true }), { write: true }) },
    ],
  },
  picture: {
    label: w("picture"),
    named: true,
    keepsShape: true,
    reads: "pictures",
    plays: (it) => isMoving(it), // not the function itself: model.ts and this module import each other
    create: createPicture,
    nameOf: (it) => it.name || t("picture"),
    icon: () => IconImage,
    line: pictureLine,
    thumb: (it) => <PictureThumb item={it} />,
    Body: PictureBody,
    bar: (it, ctx) => <PictureBar item={it} ctx={ctx} />,
    menu: pictureMenu,
    act: (id, _it, ctx) => {
      if (id !== "colours") return false;
      ctx.coloursFrom();
      return true;
    },
    adds: [
      { id: "pictures", label: w("pictures…"), here: w("pictures here…"), icon: IconImage, desc: w("renders, assets or a file; or drop or paste them"),
        kept: true, put: (p, ctx) => ctx.shelf("pictures", p) },
    ],
  },
  sound: {
    label: w("sound"),
    named: true,
    create: createSound,
    nameOf: (it) => it.name || t("sound"),
    icon: () => IconVolume,
    line: () => t("sound"),
    Body: SoundBody,
    bar: (it, ctx) => <SoundBar item={it} ctx={ctx} />,
    adds: [
      { id: "sounds", label: w("sound…"), here: w("sound here…"), icon: IconVolume, desc: w("a track kept in assets, to play on the board"),
        kept: true, put: (p, ctx) => ctx.shelf("sounds", p) },
    ],
  },
  character: {
    label: w("character"),
    named: true,
    nameFixed: true,
    plays: () => true,
    readsAs: readingsOf,
    tall: heightOf,
    create: createCharacter,
    nameOf: (it) => it.name || t("character"),
    icon: () => IconUser,
    line: () => t("character"),
    Body: CharacterBody,
    bar: (it, ctx) => <CharacterBar item={it} ctx={ctx} />,
    menu: characterMenu,
    act: (id, it, ctx) => {
      if (id !== "sides" && id !== "moves") return false;
      ctx.openCatalog?.("character", it.ref, id);
      return true;
    },
    adds: [
      { id: "characters", label: w("character…"), here: w("character here…"), icon: IconUser, desc: w("a character of the catalog, as a card that shows it as it is now"),
        kept: true, put: (p, ctx) => ctx.shelf("characters", p) },
    ],
  },
  swatch: {
    label: w("colours"),
    reads: "colours",
    create: createSwatch,
    nameOf: (it) => tn(it.colours?.length || 0, "{n} colour", "{n} colours"),
    icon: () => IconPalette,
    // Its colours' names, else its first hexes.
    line: (it) => (it.names || []).filter(Boolean).join(", ") || (it.colours || []).slice(0, 3).join(" "),
    thumb: (it) => <SwatchThumb item={it} />,
    Body: SwatchBody,
    opens: true,
    bar: (it, ctx) => <SwatchBar item={it} ctx={ctx} />,
    adds: [
      { id: "swatch", label: w("colours"), here: w("colours here"), icon: IconPalette, desc: w("a swatch of colours"),
        put: (p, ctx) => ctx.add(createSwatch(p, { colours: [FIRST_COLOUR] })) },
    ],
  },
  ink: {
    label: w("drawing"),
    draws: true,
    keepsShape: true,
    nameOf: () => t("drawing"),
    icon: () => IconPencil,
    line: (it) => `${t("drawing")} · ${tn(it.strokes?.length || 0, "{n} stroke", "{n} strokes")}`,
    Body: ({ item }) => <Ink item={item} />,
    bar: (it, ctx) => <InkBar item={it} ctx={ctx} />,
    menu: inkMenu,
    act: (id, _it, ctx) => {
      if (id !== "draw") return false;
      ctx.draw();
      return true;
    },
    adds: [
      { id: "draw", label: w("draw"), here: w("draw here"), icon: IconPencil, desc: w("a pen, a marker or a highlighter, with the mouse or a touchpad"),
        put: (_p, ctx) => ctx.draw() },
    ],
  },
  group: {
    label: w("group"),
    container: true,
    named: true,
    namePlaceholder: w("name the group"),
    create: createGroup,
    nameOf: (it) => it.name || t("group"),
    icon: () => IconRectDashed,
    line: () => t("group"),
    bar: (it, ctx) => <GroupBar item={it} ctx={ctx} />,
  },
} satisfies {
  note: Kind<NoteItem>; picture: Kind<PictureItem>; sound: Kind<SoundItem>; character: Kind<CharacterItem>; swatch: Kind<SwatchItem>; ink: Kind<InkItem>; group: Kind<GroupItem>;
};

// A thing's entry; a kind the page does not know (a newer server's) is drawn as a bare frame.
const UNKNOWN: Kind = { label: w("thing"), nameOf: (it) => it.kind, icon: () => IconRectDashed, line: (it) => it.kind };
const BY_NAME: Record<string, Kind | undefined> = KINDS;
export const kindFor = (item: BoardItem | null | undefined): Kind => (item && BY_NAME[item.kind]) || UNKNOWN;

export const isContainer = (item: BoardItem | null | undefined): boolean => !!kindFor(item).container;

// What an item is called in a list or a relation.
export const nameOf = (item: BoardItem | null | undefined): string => (item ? kindFor(item).nameOf(item) : "?");

// What make… reads of each, by what it is: "pictures", "notes" or "colours". A kind that gives
// readings of its own (`readsAs`) is read as those in its place, from the board's catalog `cast`.
export function reading(items: ReadonlyArray<BoardItem>, what: "pictures", cast: CastRead | null): PictureItem[];
export function reading(items: ReadonlyArray<BoardItem>, what: "notes", cast: CastRead | null): NoteItem[];
export function reading(items: ReadonlyArray<BoardItem>, what: "colours", cast: CastRead | null): SwatchItem[];
export function reading(items: ReadonlyArray<BoardItem>, what: Reads, cast: CastRead | null): BoardItem[];
export function reading(items: ReadonlyArray<BoardItem>, what: Reads, cast: CastRead | null): BoardItem[] {
  const read = items.flatMap((it) => { const kind = kindFor(it); return kind.readsAs ? kind.readsAs(it, cast) : [it]; });
  return read.filter((it) => kindFor(it).reads === what);
}

// Every kind's add entries, in the order of KINDS.
export const ADDS: KindAdd[] = Object.values(BY_NAME).flatMap((kind) => kind?.adds || []);

// The one way to what is kept, in the dock and on the empty board: the shelf, on the tab last open.
export const ADD_KEPT: KindAdd = {
  id: "kept", label: w("add…"), here: w("add…"), icon: IconPlus, desc: w("pictures, animations, sounds and characters, on a shelf beside the board"),
  put: (p, ctx) => ctx.shelf(null, p),
};
const firstKept = ADDS.findIndex((add) => add.kept);
export const DOCK_ADDS: KindAdd[] = ADDS.flatMap((add, at) => (at === firstKept ? [ADD_KEPT] : add.kept ? [] : [add]));
