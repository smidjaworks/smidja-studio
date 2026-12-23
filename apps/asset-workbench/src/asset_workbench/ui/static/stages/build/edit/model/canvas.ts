// The canvas made larger or cut by hand (the canvas tool): the arithmetic, over plain numbers and
// arrays. What waits is what each side gains (`Sides`, in the frame's pixels; below nothing cuts),
// so the same change lands on every frame of the set, whichever is on show.

import { clamp } from "../../../../lib/format.js";
import type { Handle } from "../../../../shared/crop_drag.js";
import type { Geometry } from "./transform.js";
import type { Frame, Pixels, Rect, Size } from "./types.js";

export type Sides = { left: number; right: number; top: number; bottom: number };
export type Side = keyof Sides;
export type Axis = "x" | "y";
export type CanvasGrip = Handle | "move";
// What new room holds: nothing, or the colour at the frame's edge.
export type Room = "clear" | "backdrop";

export const NO_SIDES: Sides = { left: 0, right: 0, top: 0, bottom: 0 };
export const LONGEST = 4096;
const FAR: Record<Side, Side> = { left: "right", right: "left", top: "bottom", bottom: "top" };
const NEAR: Record<Axis, Side> = { x: "left", y: "top" };

export const isChanged = (sides: Sides): boolean => Object.values(sides).some((n) => n !== 0);
export const canvasSize = (frame: Size, sides: Sides): Size =>
  ({ width: frame.width + sides.left + sides.right, height: frame.height + sides.top + sides.bottom });

const lengthOf = (frame: Size, side: Side): number => (side === "left" || side === "right" ? frame.width : frame.height);

// The least and the most one side may gain: the canvas keeps a pixel of the frame and is never
// longer than LONGEST (a frame that already is may stay so).
export function sideLimits(frame: Size, sides: Sides, side: Side): { min: number; max: number } {
  const length = lengthOf(frame, side);
  const far = sides[FAR[side]];
  return { min: 1 - length - Math.min(0, far), max: Math.max(0, Math.max(LONGEST, length) - length - far) };
}

// `side` gaining `gain`, inside its limits.
export function withSide(frame: Size, sides: Sides, side: Side, gain: number): Sides {
  const { min, max } = sideLimits(frame, sides, side);
  return { ...sides, [side]: clamp(Math.round(gain), min, max) };
}

// The canvas `length` long on `axis`: what that adds or takes is shared out by `hold`, where the
// frame stays put (0 the left or top, 0.5 the middle, 1 the right or bottom).
export function withLength(frame: Size, sides: Sides, axis: Axis, length: number, hold: number): Sides {
  const near = NEAR[axis];
  const far = FAR[near];
  const change = Math.round(length) - (lengthOf(frame, near) + sides[near] + sides[far]);
  const first = Math.floor(change * hold);
  return withSide(frame, withSide(frame, sides, near, sides[near] + first), far, sides[far] + change - first);
}

export function allRound(frame: Size, sides: Sides, by: number): Sides {
  return (Object.keys(NO_SIDES) as Side[]).reduce((now, side) => withSide(frame, now, side, now[side] + by), sides);
}

// The shorter side as long as the longer.
export function madeSquare(frame: Size, sides: Sides, holdX: number, holdY: number): Sides {
  const { width, height } = canvasSize(frame, sides);
  return width < height ? withLength(frame, sides, "x", height, holdX) : withLength(frame, sides, "y", width, holdY);
}

// One edge pulled out by `by` pixels, the whole side landing on a multiple of `snap` (0: any
// pixel); `both` pulls the opposite edge as far.
function pulled(frame: Size, sides: Sides, side: Side, by: number, snap: number, both: boolean): Sides {
  const far = FAR[side];
  const was = lengthOf(frame, side) + sides[side] + sides[far];
  const wanted = was + by * (both ? 2 : 1);
  const gain = (snap ? Math.max(snap, Math.round(wanted / snap) * snap) : Math.round(wanted)) - was;
  if (!both) return withSide(frame, sides, side, sides[side] + gain);
  const half = Math.floor(gain / 2);
  return withSide(frame, withSide(frame, sides, side, sides[side] + half), far, sides[far] + gain - half);
}

// The canvas moved over the frame by (dx, dy), its size kept.
function moved(frame: Size, sides: Sides, dx: number, dy: number): Sides {
  const x = clamp(Math.round(dx), 1 - frame.width - sides.right, frame.width - 1 + sides.left);
  const y = clamp(Math.round(dy), 1 - frame.height - sides.bottom, frame.height - 1 + sides.top);
  return { left: sides.left - x, right: sides.right + x, top: sides.top - y, bottom: sides.bottom + y };
}

// What a drag by (dx, dy) holding `grip` makes of `from`, the sides at the press.
export function draggedSides(frame: Size, from: Sides, grip: CanvasGrip, dx: number, dy: number, snap = 0, both = false): Sides {
  if (grip === "move") return moved(frame, from, dx, dy);
  let sides = from;
  if (grip.includes("w")) sides = pulled(frame, sides, "left", -dx, snap, both);
  if (grip.includes("e")) sides = pulled(frame, sides, "right", dx, snap, both);
  if (grip.includes("n")) sides = pulled(frame, sides, "top", -dy, snap, both);
  if (grip.includes("s")) sides = pulled(frame, sides, "bottom", dy, snap, both);
  return sides;
}

// What a press at (x, y), in the frame's pixels, takes hold of: an edge or a corner within `reach`,
// the canvas inside them, or nothing.
export function gripAt(frame: Size, sides: Sides, x: number, y: number, reach: number): CanvasGrip | null {
  const [left, top] = [-sides.left, -sides.top];
  const { width, height } = canvasSize(frame, sides);
  const [right, bottom] = [left + width, top + height];
  if (x < left - reach || x > right + reach || y < top - reach || y > bottom + reach) return null;
  const nearest = (at: number, low: number, high: number, names: [string, string]): string => {
    const [toLow, toHigh] = [Math.abs(at - low), Math.abs(at - high)];
    if (Math.min(toLow, toHigh) > reach) return "";
    return toLow < toHigh ? names[0] : names[1];
  };
  const held = nearest(y, top, bottom, ["n", "s"]) + nearest(x, left, right, ["w", "e"]);
  return (held || "move") as CanvasGrip; // the names above make only the compass's points
}

// How a frame lands on the canvas: whole pixels moved, nothing resampled.
export function canvasGeometry(frame: Size, sides: Sides): Geometry {
  const { width, height } = canvasSize(frame, sides);
  return { w: frame.width, h: frame.height, W: width, H: height, cx: 0, cy: 0, ox: sides.left, oy: sides.top, cos: 1, sin: 0, fx: false, fy: false, exact: true };
}

// Whether the canvas leaves out part of `box`.
export const isCut = (frame: Size, sides: Sides, box: Rect): boolean =>
  box.x < -sides.left || box.y < -sides.top || box.x + box.w > frame.width + sides.right || box.y + box.h > frame.height + sides.bottom;

// The colour a picture has most of along its edge; null when most of its edge is see-through.
export function backdropOf(data: Pixels, { width, height }: Size): number[] | null {
  const counts = new Map<number, number>();
  let [solid, total] = [0, 0];
  const read = (x: number, y: number): void => {
    const j = (y * width + x) * 4;
    total++;
    if (data[j + 3] < 250) return;
    solid++;
    const colour = (data[j] << 16) | (data[j + 1] << 8) | data[j + 2];
    counts.set(colour, (counts.get(colour) || 0) + 1);
  };
  for (let x = 0; x < width; x++) { read(x, 0); read(x, height - 1); }
  for (let y = 1; y < height - 1; y++) { read(0, y); read(width - 1, y); }
  if (solid * 2 <= total) return null;
  const [most] = [...counts].reduce((best, one) => (one[1] > best[1] ? one : best));
  return [(most >> 16) & 255, (most >> 8) & 255, most & 255];
}

// The room `g` made round the frame filled with `colour`, in its source, and kept by its masks.
export function fillRoom(frame: Frame, g: Geometry, colour: number[]): void {
  const masks = frame.layers.filter((layer) => layer.kind === "mask");
  for (let y = 0; y < g.H; y++) {
    for (let x = 0; x < g.W; x++) {
      if (x >= g.ox && x < g.ox + g.w && y >= g.oy && y < g.oy + g.h) continue;
      const i = y * g.W + x;
      frame.source.set([...colour, 255], i * 4);
      for (const layer of masks) layer.data[i] = 255;
    }
  }
}
