// The outlines of the anchors' boxes (anchors.ts): what shape a box is, the rectangle round it, and
// a polygon made from clicked or drawn corners, thinned, kept from crossing itself, or taken as its
// convex hull. Pure functions over [x, y] pairs in the frame's pixels.

import { clamp } from "../../../lib/format.js";
import type { MarkBox } from "./anchors.js";

export const MAX_CORNERS = 64;

export type Polygon = { shape: "polygon"; points: number[][] };

export const shapeOf = (value: MarkBox): string => (Array.isArray(value) ? "rect" : value.shape);

// The rectangle around a box of any shape: [x, y, w, h].
export function boundsOf(value: MarkBox): number[] {
  if (Array.isArray(value)) return value;
  if ("box" in value) return value.box;
  const xs = value.points.map((p) => p[0]);
  const ys = value.points.map((p) => p[1]);
  const x = Math.min(...xs);
  const y = Math.min(...ys);
  return [x, y, Math.max(...xs) - x, Math.max(...ys) - y];
}

// A dragged-out box as the chosen shape; a rectangle keeps its short form.
export const withShape = (shape: string, box: number[]): MarkBox =>
  shape === "ellipse" || shape === "capsule" ? { shape, box } : box;

const cross = (o: number[], a: number[], b: number[]): number => (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0]);

// One half of a hull: the corners of `list` that turn one way.
function halfHull(list: number[][]): number[][] {
  const out: number[][] = [];
  for (const p of list) {
    while (out.length >= 2 && cross(out[out.length - 2], out[out.length - 1], p) <= 0) out.pop();
    out.push(p);
  }
  out.pop();
  return out;
}

// The convex hull of some pixels (Andrew's monotone chain), counter-clockwise on screen.
export function hull(points: number[][]): number[][] {
  const pts = [...new Map(points.map((p) => [p[0] + "," + p[1], p])).values()].sort((a, b) => a[0] - b[0] || a[1] - b[1]);
  if (pts.length < 3) return pts;
  return [...halfHull(pts), ...halfHull([...pts].reverse())];
}

// An outline thinned to at most `max` corners by dropping the corner that adds the least area, so a
// notch that matters stays and a wobble goes.
export function thin(corners: number[][], max: number): number[][] {
  const out = [...corners];
  while (out.length > Math.max(3, max)) {
    let least = 0;
    let area = Infinity;
    out.forEach((p, i) => {
      const a = Math.abs(cross(out[(i + out.length - 1) % out.length], p, out[(i + 1) % out.length]));
      if (a < area) {
        area = a;
        least = i;
      }
    });
    out.splice(least, 1);
  }
  return out;
}

export function isConvex(points: number[][]): boolean {
  if (points.length < 3) return false;
  let sign = 0;
  for (let i = 0; i < points.length; i++) {
    const turn = cross(points[i], points[(i + 1) % points.length], points[(i + 2) % points.length]);
    if (turn) {
      if (sign && Math.sign(turn) !== sign) return false;
      sign = Math.sign(turn);
    }
  }
  return sign !== 0;
}

const meets = (a: number[], b: number[], c: number[], d: number[]): boolean => {
  const side = (p: number[], q: number[], r: number[]) => Math.sign(cross(p, q, r));
  const within = (p: number[], q: number[], r: number[]) =>
    Math.min(p[0], q[0]) <= r[0] && r[0] <= Math.max(p[0], q[0]) && Math.min(p[1], q[1]) <= r[1] && r[1] <= Math.max(p[1], q[1]);
  const d1 = side(c, d, a);
  const d2 = side(c, d, b);
  const d3 = side(a, b, c);
  const d4 = side(a, b, d);
  if (d1 !== d2 && d3 !== d4) return true;
  return (d1 === 0 && within(c, d, a)) || (d2 === 0 && within(c, d, b)) || (d3 === 0 && within(a, b, c)) || (d4 === 0 && within(a, b, d));
};

// Whether an edge of the outline touches an edge it is not next to (the server refuses it too).
export function selfIntersects(points: number[][]): boolean {
  const n = points.length;
  for (let i = 0; i < n; i++) {
    for (let j = i + 1; j < n; j++) {
      if (j === i + 1 || (i === 0 && j === n - 1)) continue;
      if (meets(points[i], points[(i + 1) % n], points[j], points[(j + 1) % n])) return true;
    }
  }
  return false;
}

// An outline from clicked or drawn pixels, as drawn: inside the frame, repeats and straight-through
// corners dropped, thinned to `max` corners. `convex` takes the hull instead. A loop that crosses
// itself falls back to its hull (a figure of eight has no outline); null when there is no area.
export function polygonFrom(points: number[][], size: { width: number; height: number }, max = MAX_CORNERS, convex = false): Polygon | null {
  const inside = points.map((p) => [clamp(Math.round(p[0]), 0, size.width), clamp(Math.round(p[1]), 0, size.height)]);
  const apart = inside.filter((p, i) => i === 0 || p[0] !== inside[i - 1][0] || p[1] !== inside[i - 1][1]);
  while (apart.length > 1 && apart[0][0] === apart[apart.length - 1][0] && apart[0][1] === apart[apart.length - 1][1]) apart.pop();
  const bent = apart.filter((p, i) => cross(apart[(i + apart.length - 1) % apart.length], p, apart[(i + 1) % apart.length]) !== 0);
  let corners = convex || selfIntersects(bent) ? thin(hull(inside), max) : thin(bent, max);
  if (!convex && corners.length >= 3 && selfIntersects(corners)) corners = thin(hull(inside), max);
  return corners.length >= 3 ? { shape: "polygon", points: corners } : null;
}

// A polygon replaced by its convex hull, for an engine or a physics body that wants one.
export const convexOf = (value: Polygon): Polygon | null =>
  polygonFrom(value.points, { width: Infinity, height: Infinity }, MAX_CORNERS, true);
