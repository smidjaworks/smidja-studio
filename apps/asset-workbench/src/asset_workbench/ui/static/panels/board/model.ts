// The board's document and what can be worked out from it, with no drawing: which group an item
// falls in, the frames of a selection, where a relation's line meets two frames, and the colours
// of a picture. The board place (board.tsx) holds the document; the
// canvas (canvas.tsx) draws it.
//
// A document is {items, edges}, as the server keeps it (board.py). Items are drawn in their order,
// containers (groups) always behind the rest. What each kind of item is lives in kinds.tsx.

import { hexOf } from "../../shared/colour_math.js";
import { loadImage } from "../../lib/load_image.js";
import * as api from "../../lib/api.js";
import type { Point } from "../../lib/pointer.js";
import { inside, overlaps } from "../../shared/plane_geometry.js";
import { isContainer } from "./kinds.js";

export type { Point };

// How long the board's words may be: a note's text, a relation's note and name, a thing's name, a
// board's name. The server holds the same (board.py).
export const TEXT_MAX = 20000;
export const EDGE_NOTE_MAX = 4000;
export const RELATION_MAX = 80;
export const NAME_MAX = 120;
export const BOARD_NAME_MAX = 60;

// What a new note and a new page measure until settings › behaviour says otherwise, [w, h].
export const NOTE_SIZE: [number, number] = [220, 140];
export const PAGE_SIZE: [number, number] = [520, 420];

// A group's frame round what it holds: its sides and foot, and its head, where its name is.
export const GROUP_PAD = 24;
export const GROUP_HEAD = 44;

export type Frame = Point & { w: number; h: number };

// What a thing was made into (make.tsx); `name` is what the page says of it, not kept.
export type MadeLink = Schema<"BoardMade"> & { name?: string };
export type Stroke = Schema<"BoardStroke">;
export type Pen = Stroke["pen"];
export type PictureSource = Schema<"BoardSource">;

type ItemBase = Frame & { id: string; group?: string; made?: MadeLink[] };
export type NoteItem = ItemBase & { kind: "note"; text: string; page?: true };
export type PictureItem = ItemBase & { kind: "picture"; source: PictureSource; name: string; file?: string };
export type SwatchItem = ItemBase & { kind: "swatch"; colours: string[]; names?: string[] };
export type InkItem = ItemBase & { kind: "ink"; vw: number; vh: number; strokes: Stroke[] };
export type GroupItem = ItemBase & { kind: "group"; name: string };
// A library track, pointed at: its `source` is always a library entry (sound.tsx).
export type SoundItem = ItemBase & { kind: "sound"; source: PictureSource; name: string };
// A catalog character's card: `ref` its id there, `name` its name as last seen (character.tsx).
export type CharacterItem = ItemBase & { kind: "character"; ref: string; name: string };
export type BoardItem = NoteItem | PictureItem | SwatchItem | InkItem | GroupItem | SoundItem | CharacterItem;
export type BoardEdge = Schema<"BoardEdge">;
export type BoardDoc = { items: BoardItem[]; edges: BoardEdge[] };

// A change to one item: any of the fields of its own kind (a field set to undefined goes).
type Fields<I> = Partial<Omit<I, "kind" | "id">>;
export type ItemPatch = Fields<NoteItem> & Fields<PictureItem> & Fields<SwatchItem> & Fields<InkItem> & Fields<GroupItem> & Fields<SoundItem> & Fields<CharacterItem>;
// `loose: false` makes it firm again (patchedEdge drops it).
export type EdgePatch = Partial<Omit<BoardEdge, "id" | "loose">> & { loose?: boolean };
// `history: false`: the change is not a step of undo (a note's text while it is written). `key`:
// changes of the same key in quick succession (a name typed, a picker's drag) are one step.
export type ChangeOptions = { history?: boolean; key?: string };

export const newId = (): string => Math.random().toString(36).slice(2, 10);

// A page is a note that reads as a document.
export const isPage = (item: BoardItem | null | undefined): item is NoteItem => item?.kind === "note" && !!item.page;
// A thing's own name (a picture's, a group's), "" for a kind with none.
export const ownName = (item: BoardItem): string => ("name" in item ? item.name : "");
// A note's words, "" for the rest.
export const textOf = (item: BoardItem): string => (item.kind === "note" ? item.text : "");

// Where a picture is shown from: a library entry's image (its thumbnail `thumb` wide), or the board's own file.
export function pictureUrl(item: PictureItem, thumb = 0): string {
  const { kind, ref } = item.source;
  if (kind === "library") return thumb ? api.library.thumbUrl(ref, thumb) : api.library.imageUrl(ref);
  return api.board.pictureUrl(ref);
}

// Whether a picture moves: a library animation file, or a sheet playing one of its animations
// (live.tsx draws it).
export const isMoving = (item: PictureItem): boolean => item.source.kind === "library" && !!item.source.media;

export const RELATIONS = ["wields", "wears", "lives in", "enemy of", "friend of", "variant of", "favourite weapon", "made from", "recolour of"];
// What relates a picture recoloured from the board to the one it was made from.
export const RECOLOUR_OF = "recolour of";

const centre = (frame: Frame): Point => ({ x: frame.x + frame.w / 2, y: frame.y + frame.h / 2 });

// Whether a point is in a frame, and two frames overlap: the shared plane's.
export { inside, overlaps };

// The smallest container (a group) whose frame holds the item's centre, or null.
export function groupAt(items: ReadonlyArray<BoardItem>, item: BoardItem): BoardItem | null {
  const middle = centre(item);
  const holding = items.filter((group) => isContainer(group) && group.id !== item.id && inside(middle, group));
  holding.sort((a, b) => a.w * a.h - b.w * b.h);
  return holding[0] || null;
}

// The items of a group, by their `group` field.
export const membersOf = (items: ReadonlyArray<BoardItem>, groupId: string): BoardItem[] => items.filter((it) => it.group === groupId);

// The frame round a list of items, or null for none.
export function bounds(items: ReadonlyArray<Frame>): Frame | null {
  if (!items.length) return null;
  const x = Math.min(...items.map((i) => i.x));
  const y = Math.min(...items.map((i) => i.y));
  return { x, y, w: Math.max(...items.map((i) => i.x + i.w)) - x, h: Math.max(...items.map((i) => i.y + i.h)) - y };
}

// The space kept between things placed, the server's too (board_tools/place.py, GAP).
export const GAP = 40;
// How far from where it was asked for a free spot is looked for, in steps of GAP.
const REACH = 40;

// The steps from an asked spot out to REACH, nearest first; of two as near, the one beside it
// before the one above or below.
function stepsOut(): Point[] {
  const steps: Point[] = [];
  for (let x = -REACH; x <= REACH; x++) for (let y = -REACH; y <= REACH; y++) steps.push({ x, y });
  const far = (step: Point) => step.x * step.x + step.y * step.y;
  return steps.sort((a, b) => far(a) - far(b) || Math.abs(a.y) - Math.abs(b.y) || b.x - a.x || b.y - a.y);
}
const STEPS = stepsOut();

// A frame `size` wide and high with `point` in its middle.
export const about = (point: Point, size: { w: number; h: number }): Frame =>
  ({ x: Math.round(point.x - size.w / 2), y: Math.round(point.y - size.h / 2), w: size.w, h: size.h });

// Where a thing put on the board without a point goes (the dock, a key, a paste): the spot nearest
// `wanted` that keeps half a GAP clear of everything there. A group's frame counts as a thing, so
// it lands in no group, as a thing the server places for a model does (board_tools/place.py:
// `beside` steps by GAP until it overlaps nothing; `below`, under everything, is what is left when
// there is no room within reach).
export function freeSpot(items: ReadonlyArray<Frame>, wanted: Frame): Frame {
  const clear = GAP / 2;
  const isFree = (at: Frame) =>
    !items.some((it) => overlaps({ x: at.x - clear, y: at.y - clear, w: at.w + GAP, h: at.h + GAP }, it));
  for (const step of STEPS) {
    const at = { x: wanted.x + step.x * GAP, y: wanted.y + step.y * GAP, w: wanted.w, h: wanted.h };
    if (isFree(at)) return at;
  }
  const all = bounds(items) as Frame; // with nothing on the board the first step is free
  return { x: all.x, y: all.y + all.h + GAP, w: wanted.w, h: wanted.h };
}

// Where the line from a frame's centre towards `to` leaves the frame.
function edgePoint(frame: Frame, to: Point): Point {
  const middle = centre(frame);
  const dx = to.x - middle.x;
  const dy = to.y - middle.y;
  if (!dx && !dy) return middle;
  const sx = dx ? (frame.w / 2) / Math.abs(dx) : Infinity;
  const sy = dy ? (frame.h / 2) / Math.abs(dy) : Infinity;
  const scale = Math.min(sx, sy);
  return { x: middle.x + dx * scale, y: middle.y + dy * scale };
}

export type EdgeLine = { x1: number; y1: number; x2: number; y2: number; mx: number; my: number };

// A relation's line: from the edge of one frame to the edge of the other, and its middle.
export function edgeLine(a: Frame, b: Frame): EdgeLine {
  const p = edgePoint(a, centre(b));
  const q = edgePoint(b, centre(a));
  return { x1: p.x, y1: p.y, x2: q.x, y2: q.y, mx: (p.x + q.x) / 2, my: (p.y + q.y) / 2 };
}

// A frame `w` × `h` no bigger than `max` on its long side.
function fitted(w: number, h: number, max = 240): { w: number; h: number } {
  const scale = Math.min(1, max / Math.max(w, h, 1));
  return { w: Math.max(16, Math.round(w * scale)), h: Math.max(16, Math.round(h * scale)) };
}

// A moving picture's long side is at least this on the board (board_tools/media.py, MOVING_SIDE).
const MOVING_SIDE = 96;

// The frame a picture `w` × `h` is put on the board with: fitted, and one that moves (pixel art,
// often a few dozen px) grown by a whole number, so its pixels stay square, until it can be seen.
export function frameOf(w: number, h: number, moves: boolean): { w: number; h: number } {
  const long = Math.max(w, h);
  if (!moves || long < 1 || long >= MOVING_SIDE) return fitted(w, h);
  const times = Math.ceil(MOVING_SIDE / long);
  return { w: w * times, h: h * times };
}

type Rgb = [number, number, number];
type Bin = { n: number; r: number; g: number; b: number };

// The pixels of a picture by a coarse colour (transparent ones left out), most common first, each
// as its bin's average.
function rankedColours(img: HTMLImageElement): Rgb[] {
  const side = 64;
  const canvas = document.createElement("canvas");
  const scale = Math.min(1, side / Math.max(img.width, img.height));
  canvas.width = Math.max(1, Math.round(img.width * scale));
  canvas.height = Math.max(1, Math.round(img.height * scale));
  const ctx = canvas.getContext("2d") as CanvasRenderingContext2D; // a 2d context is always there for a fresh canvas
  ctx.drawImage(img, 0, 0, canvas.width, canvas.height);
  const { data } = ctx.getImageData(0, 0, canvas.width, canvas.height);
  const bins = new Map<number, Bin>();
  for (let i = 0; i < data.length; i += 4) {
    if (data[i + 3] < 128) continue;
    const key = ((data[i] >> 4) << 8) | ((data[i + 1] >> 4) << 4) | (data[i + 2] >> 4);
    const bin = bins.get(key) || { n: 0, r: 0, g: 0, b: 0 };
    bin.n++; bin.r += data[i]; bin.g += data[i + 1]; bin.b += data[i + 2];
    bins.set(key, bin);
  }
  return [...bins.values()].sort((a, b) => b.n - a.n)
    .map((bin): Rgb => [Math.round(bin.r / bin.n), Math.round(bin.g / bin.n), Math.round(bin.b / bin.n)]);
}

// The first `count` of `ranked`, near repeats skipped, as hexes.
function distinct(ranked: Rgb[], count: number): string[] {
  const picked: Rgb[] = [];
  for (const colour of ranked) {
    if (picked.every((p) => Math.abs(p[0] - colour[0]) + Math.abs(p[1] - colour[1]) + Math.abs(p[2] - colour[2]) > 60)) picked.push(colour);
    if (picked.length >= count) break;
  }
  return picked.map(([r, g, b]) => hexOf(r, g, b));
}

// The `count` colours a picture is mostly made of, by a coarse count of its pixels (transparent
// ones left out), most common first, near repeats skipped.
function coloursOf(url: string, count = 5): Promise<string[]> {
  return loadImage(url).then((img) => distinct(rankedColours(img), count));
}

// A picture on the board's colours, counted on a thumbnail this wide.
const COUNTED_WIDTH = 200;
export const pictureColours = (picture: PictureItem): Promise<string[]> => coloursOf(pictureUrl(picture, COUNTED_WIDTH));
