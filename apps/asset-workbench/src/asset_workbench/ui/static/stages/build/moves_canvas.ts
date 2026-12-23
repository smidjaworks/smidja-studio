// The clip's canvas of make moves (TODO canvas 2026-11-16, P2): the picture at its own size on
// a canvas the clip is rendered at, so a move that reaches or jumps has room. What the first step
// (moves_picture.tsx) sets and shows; the server places the picture (features/make/clip_canvas.py).

import { w } from "../../lib/i18n.js";
import { number } from "../../ui/fields.js";

export type CanvasPreset = "picture" | "square" | "wide" | "own";
type CanvasAnchor = NonNullable<Schema<"ClipCanvas">["anchor"]>;
export type CanvasFill = NonNullable<Schema<"ClipCanvas">["fill"]>;
// A size in pixels.
export type Size = { w: number; h: number };
// The canvas as the dialog holds it: the preset, the width and height typed under own (as typed),
// where the picture sits and what is round it.
export type ClipCanvas = { preset: CanvasPreset; own: { w: string; h: string }; anchor: CanvasAnchor; fill: CanvasFill };

// The largest side a canvas may have (the server's clip_canvas.MOST).
export const MOST_SIDE = 4096;

// Its corner's colour round it, so the picture and the room beside it are one background.
export const newCanvas = (): ClipCanvas => ({ preset: "picture", own: { w: "", h: "" }, anchor: "bottom-center", fill: "corner" });

export const PRESETS: ReadonlyArray<{ value: CanvasPreset; label: string; title: string }> = [
  { value: "picture", label: w("as the picture"), title: w("the clip is the picture's size, nothing round it") },
  { value: "square", label: w("square"), title: w("its longer side, both ways") },
  { value: "wide", label: "16:9", title: w("the smallest 16:9 the picture fits in") },
  { value: "own", label: w("own"), title: w("a width and height of your own") },
];

export const FILLS: ReadonlyArray<{ value: CanvasFill; label: string; title?: string }> = [
  { value: "white", label: w("white") },
  { value: "corner", label: w("its corner colour"), title: w("the colour of the picture's top-left pixel") },
  { value: "transparent", label: w("transparent"), title: w("most clip pipelines see it as black") },
];

// The nine places, row by row, as the anchor grid's cells; and where each puts the picture, as a
// share of the room left across and down.
const ANCHORS: ReadonlyArray<{ value: CanvasAnchor; label: string; words: string; at: [number, number] }> = [
  { value: "top-left", label: w("top left"), words: w("in the top left corner"), at: [0, 0] },
  { value: "top-center", label: w("top middle"), words: w("head on the top edge"), at: [0.5, 0] },
  { value: "top-right", label: w("top right"), words: w("in the top right corner"), at: [1, 0] },
  { value: "middle-left", label: w("middle left"), words: w("on the left edge"), at: [0, 0.5] },
  { value: "center", label: w("middle"), words: w("in the middle"), at: [0.5, 0.5] },
  { value: "middle-right", label: w("middle right"), words: w("on the right edge"), at: [1, 0.5] },
  { value: "bottom-left", label: w("bottom left"), words: w("in the bottom left corner"), at: [0, 1] },
  { value: "bottom-center", label: w("bottom middle"), words: w("feet on the bottom edge"), at: [0.5, 1] },
  { value: "bottom-right", label: w("bottom right"), words: w("in the bottom right corner"), at: [1, 1] },
];

export const ANCHOR_CELLS: Record<number, { value: CanvasAnchor; label: string }> =
  Object.fromEntries(ANCHORS.map((anchor, cell) => [cell, { value: anchor.value, label: anchor.label }]));

const anchorOf = (value: CanvasAnchor) => ANCHORS.find((anchor) => anchor.value === value) || ANCHORS[7];

/** Where the picture sits, in words: "feet on the bottom edge". */
export const anchorWords = (value: CanvasAnchor): string => anchorOf(value).words;
export const fillWords = (value: CanvasFill): string => (FILLS.find((fill) => fill.value === value) || FILLS[0]).label;

// A typed side: at least the picture's, at most the most a canvas takes.
const sideOf = (typed: string, least: number): number => Math.min(MOST_SIDE, Math.max(least, Math.round(number(typed) ?? least)));

/** The canvas's size for a picture: the picture's own, its longer side both ways, the smallest
 * 16:9 it fits in, or the typed one (never smaller than the picture). */
export function canvasSize(canvas: ClipCanvas, picture: Size): Size {
  if (canvas.preset === "square") return { w: Math.max(picture.w, picture.h), h: Math.max(picture.w, picture.h) };
  if (canvas.preset === "wide") {
    const h = Math.max(picture.h, Math.ceil((picture.w * 9) / 16));
    return { w: Math.max(picture.w, Math.round((h * 16) / 9)), h };
  }
  if (canvas.preset === "own") return { w: sideOf(canvas.own.w, picture.w), h: sideOf(canvas.own.h, picture.h) };
  return picture;
}

/** Where the picture's top-left corner lands on a canvas of `size` (as the server works it out). */
export function placeOf(anchor: CanvasAnchor, size: Size, picture: Size): { x: number; y: number } {
  const [across, down] = anchorOf(anchor).at;
  return { x: Math.floor((size.w - picture.w) * across), y: Math.floor((size.h - picture.h) * down) };
}

/** What the render is sent: none as the picture (it goes as it is), else the canvas. */
export function canvasBody(canvas: ClipCanvas, picture: Size | null): Schema<"ClipCanvas"> | null {
  if (canvas.preset === "picture" || !picture) return null;
  const size = canvasSize(canvas, picture);
  return { w: size.w, h: size.h, anchor: canvas.anchor, fill: canvas.fill };
}

// A canvas read back from the game's setup: anything not a canvas reads as a new one.
export function keptCanvas(value: unknown): ClipCanvas {
  const kept = (value || {}) as Partial<ClipCanvas>;
  const fresh = newCanvas();
  return {
    preset: PRESETS.some((preset) => preset.value === kept.preset) ? kept.preset! : fresh.preset,
    own: { w: String(kept.own?.w ?? ""), h: String(kept.own?.h ?? "") },
    anchor: ANCHORS.some((anchor) => anchor.value === kept.anchor) ? kept.anchor! : fresh.anchor,
    fill: FILLS.some((fill) => fill.value === kept.fill) ? kept.fill! : fresh.fill,
  };
}
