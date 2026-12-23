// What the sheet page sends and draws, without a component or a hook: pack-sprites' knobs and
// the body the server reads from them, the sets joining the open one, the engines an export may
// be for, the cell sizes the frames suggest and the grid drawn over the preview. pack.tsx and its
// parts (pack_*.tsx) draw from it; the clip lane reuses DEFAULTS and payload.

import { t, w } from "../../../lib/i18n.js";

export const DEFAULTS = {
  mode: "grid",
  columns: "" as number | string,
  rows: "" as number | string,
  cell: "",
  padding: 0 as number | string,
  margin: 0 as number | string,
  max_width: 2048 as number | string,
  trim: false,
  pot: false,
  square: false,
  background: "none",
  exports: [] as string[],
  pixel_snap: false,
  pixel_size: "" as number | string,
  colors: "" as number | string,
  keep_size: false,
  frame_data: false,
};
export type PackKnobs = typeof DEFAULTS;
export type SetKnob = <N extends keyof PackKnobs>(name: N, value: PackKnobs[N]) => void;

// What each engine export writes beside the sheet, as pack-sprites names it.
export const ENGINES: [string, string, string, string][] = [
  ["godot", "Godot", ".tres", w("a Godot 4 SpriteFrames: AtlasTexture regions of the sheet, one entry per animation")],
  ["aseprite", "Aseprite", ".aseprite.json", w("Aseprite's JSON export, which most engine loaders read; one tag per animation")],
  ["unity", "Unity", ".png.meta", w("Unity's importer settings: the sheet as named sprites")],
];

// A set's tint on the sheet preview and its row, by its place on the sheet (the open set's
// first): the identity colours, in an order that keeps neighbours apart (0 and 1 are both warm).
const TINTS = [0, 3, 2, 4, 5, 1];
export const tint = (at: number): string => `--tint: var(--id-${TINTS[at % TINTS.length]}, var(--text-tertiary))`;

// A set joining the open one on the sheet (a picture's row names its picture instead of a set).
export type JoinedRow = { set: string; picture?: string; animation: string; count: number };
// The sets on the sheet as the page keeps them: the joined rows, the open set's own animation
// name, where its frames sit among theirs, each set's frames in the order dragged, and the frames
// taken off the sheet (each set's by file name; they stay in their set).
export type Joining = {
  joined: JoinedRow[]; own: string; ownAt: number; order: Record<string, string[]>; leftOut: Record<string, string[]>;
};

// The sets joining the open one as the server takes them: a name left empty is the set's own (a
// picture's row names its picture instead of a set); `ownAt` is where the open set's frames sit
// among theirs (first unless dragged, canvas O1); `order` each set's frames in the order dragged
// on the sheet (F2a), by file name.
export const joinedBody = ({ joined, own, ownAt = 0, order = {}, leftOut = {} }: Joining) => ({
  sets: joined.map((row) => ({
    ...(row.picture ? { picture: row.picture } : { set: row.set }),
    ...(row.animation.trim() ? { animation: row.animation.trim() } : {}),
  })),
  ...(joined.length && own.trim() ? { own_animation: own.trim() } : {}),
  ...(joined.length && ownAt ? { own_at: Math.min(ownAt, joined.length) } : {}),
  ...(Object.keys(order).length ? { frame_order: order } : {}),
  ...(Object.keys(leftOut).length ? { left_out: leftOut } : {}),
});
// The sets menu's last item: one picture, not a set.
export const A_PICTURE = "+picture";
// A row's own name: a set's, or a picture's.
export const rowName = (row: JoinedRow): string => row.picture || row.set;

// The layout the server answers for the knobs (as much of it as the page reads).
type Source = { w: number; h: number; offset_x: number; offset_y: number };
// With frame data on, a frame's name and anchors, and the frames whose height stands off the set's.
export type LayoutFrame = {
  index: number; file: string; x: number; y: number; w: number; h: number; source: Source;
  name?: string; data?: Schema<"FrameAnchors">;
};
export type LayoutDrift = { median: number; flag: number; off: { index: number; name: string; height: number; median: number }[] };
export type LayoutSheet = {
  width: number; height: number; layout: string; columns: number; rows: number; cell: { width: number; height: number };
};
export type PixelSnap = { size: number; detected: boolean; from: number[]; to: number[]; palette: string[] };
export type Layout = {
  sheet: LayoutSheet;
  frames: LayoutFrame[];
  sets?: { set: string | null; first: number; count: number; order?: string[]; left_out?: string[] }[];
  occupancy: number;
  source: { count: number };
  pixel_snap?: PixelSnap | null;
  drift?: LayoutDrift;
};

// The cell sizes the frames suggest (sheet grid + section loops canvas, G1): their own canvas
// (what an empty cell knob packs to), square, a power of two each way, and a fifth more room,
// each once; any other is typed ("a size of mine…"). The packer refuses a cell a frame does not fit.
export const MINE = "+mine";
const pow2 = (n: number) => 2 ** Math.ceil(Math.log2(Math.max(1, n)));
const up8 = (n: number) => Math.ceil(n / 8) * 8;
export type CellSize = { value: string; label: string; detail: string };
export function cellSizes(frames: LayoutFrame[] | null | undefined): CellSize[] {
  if (!frames || !frames.length) return [{ value: "", label: t("the frames' size"), detail: t("the largest frame's canvas") }];
  const w = Math.max(...frames.map((f) => f.source.w));
  const h = Math.max(...frames.map((f) => f.source.h));
  const s = Math.max(w, h);
  const sizes: [string | null, number, number, string, string][] = [
    ["", w, h, t("the frames"), t("the largest frame's canvas; nothing to spare")],
    [null, s, s, t("square"), t("the longer side both ways")],
    [null, pow2(w), pow2(h), t("power of two"), t("for engines and GPUs that want 2ⁿ")],
    [null, up8(w * 1.2), up8(h * 1.2), t("with room"), t("a fifth more, for frames that grow later")],
  ];
  const seen = new Set<string>();
  return sizes.filter(([, a, b]) => !seen.has(`${a}x${b}`) && seen.add(`${a}x${b}`))
    .map(([value, a, b, what, detail]) => ({ value: value ?? `${a}x${b}`, label: `${a}×${b} · ${what}`, detail }));
}

export type GridCell = { n: number; x: number; y: number; w: number; h: number };

// The grid's cells over the sheet preview, in its own pixels, numbered from 1 as the frames are.
export function gridCells(sheet: LayoutSheet | null | undefined, knobs: PackKnobs): GridCell[] {
  if (!sheet || sheet.layout !== "grid" || !sheet.cell) return [];
  const margin = Number(knobs.margin) || 0;
  const padding = Number(knobs.padding) || 0;
  const { width: cw, height: ch } = sheet.cell;
  return Array.from({ length: sheet.columns * sheet.rows }, (_, i) => ({
    n: i + 1,
    x: margin + (i % sheet.columns) * (cw + padding),
    y: margin + Math.floor(i / sheet.columns) * (ch + padding),
    w: cw,
    h: ch,
  }));
}

// A grid of more columns than this draws no numbers on its cells: they would not fit.
export const NUMBERED_COLUMNS = 16;

// A box over the sheet preview, as percentages of the sheet, so it scales with the picture.
export const boxStyle = (box: { x: number; y: number; w: number; h: number }, sheet: { width: number; height: number }): string =>
  `left: ${(box.x / sheet.width) * 100}%; top: ${(box.y / sheet.height) * 100}%; ` +
  `width: ${(box.w / sheet.width) * 100}%; height: ${(box.h / sheet.height) * 100}%`;

// animation, fps and loop were the one exported animation's, before a sheet carried its own;
// knobs remembered from then are dropped.
export function payload({ animation, fps, loop, ...knobs }: PackKnobs & { animation?: unknown; fps?: unknown; loop?: unknown }) {
  return {
    ...knobs,
    columns: knobs.columns === "" ? null : Number(knobs.columns),
    rows: knobs.rows === "" ? null : Number(knobs.rows),
    padding: Number(knobs.padding),
    margin: Number(knobs.margin),
    max_width: Number(knobs.max_width),
    pixel_size: knobs.pixel_size === "" || knobs.pixel_size === "auto" ? "auto" : Number(knobs.pixel_size),
    colors: knobs.colors === "" ? null : Number(knobs.colors),
  };
}
