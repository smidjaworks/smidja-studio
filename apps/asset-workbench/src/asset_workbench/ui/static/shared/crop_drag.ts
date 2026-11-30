// What a drag does to a crop box over a picture (CropVeil in turn_strip.tsx): a new box drawn from
// where the press was, the box moved whole, or one of its eight handles moved. A box is fractions
// of the picture (0..1) and stays inside it.

import { clamp } from "../lib/format.js";
import type { CropBox } from "./turn_model.js";

// What the press took hold of: the picture (a new box), the box, or a handle by its compass point.
export type Grip = "draw" | "move" | "n" | "ne" | "e" | "se" | "s" | "sw" | "w" | "nw";
export type Handle = Exclude<Grip, "draw" | "move">;
export const HANDLES: ReadonlyArray<Handle> = ["nw", "n", "ne", "e", "se", "s", "sw", "w"];

type At = { x: number; y: number };

// The box's edges moved by a handle: the sides its compass point names follow the pointer.
function resized(start: CropBox, handle: Handle, dx: number, dy: number): CropBox {
  let [left, top, right, bottom] = [start.x, start.y, start.x + start.w, start.y + start.h];
  if (handle.includes("w")) left = clamp(left + dx, 0, 1);
  if (handle.includes("e")) right = clamp(right + dx, 0, 1);
  if (handle.includes("n")) top = clamp(top + dy, 0, 1);
  if (handle.includes("s")) bottom = clamp(bottom + dy, 0, 1);
  return { x: Math.min(left, right), y: Math.min(top, bottom), w: Math.abs(right - left), h: Math.abs(bottom - top) };
}

// The box after the pointer went `from` → `to` holding `grip`; `start` is the box at the press.
export function dragged(start: CropBox, grip: Grip, from: At, to: At): CropBox {
  if (grip === "draw") return { x: Math.min(from.x, to.x), y: Math.min(from.y, to.y), w: Math.abs(to.x - from.x), h: Math.abs(to.y - from.y) };
  const dx = to.x - from.x;
  const dy = to.y - from.y;
  if (grip === "move") return { ...start, x: clamp(start.x + dx, 0, 1 - start.w), y: clamp(start.y + dy, 0, 1 - start.h) };
  return resized(start, grip, dx, dy);
}

// A box as the CSS that places it over the picture.
export const boxStyle = (box: CropBox): Record<string, string> =>
  ({ left: `${box.x * 100}%`, top: `${box.y * 100}%`, width: `${box.w * 100}%`, height: `${box.h * 100}%` });
