// The selection: which pixels of a frame the selection section's actions and Del work on, and the
// only ones the brushes and the pencil paint while there is one (as in Photoshop). Pure functions
// over a frame record (store.ts) and a Uint8Array of 0/1 per pixel; the panel, the tools and
// index.tsx hold none of the arithmetic. A frame holds its selection as `selection`, with its
// `selectionCount` and the ants' `selectionPath` beside it (`hold`); `SelectionAnts`
// (select_ants.tsx) draws them over the frame, and what is done to the selected pixels is
// select_paint.ts's.
//
// The magic wand (a colour region) and the lasso (a loop) pick pixels by hand; each of those, and the
// section's rules, replaces the selection, adds to it (shift) or takes from it (alt): `combine`.
//
// A rule picks the pixels from the frame as it shows now (base, mask and paint composited):
//   band      the opaque pixels within `width` steps of see-through (4-neighbour), the edge
//   mismatch  the band pixels unlike every pixel one step further in (a Lab distance over
//             `tolerance`): a fringe or a halo left by the key. With `keepOutline` the band's
//             commonest colour is never taken, as a drawn outline is always unlike the fill
//   outside   the see-through pixels within `width` steps of the sprite, to draw an outline in
// The edge of the image is see-through for a band and nothing for the outside ring.

import { fullRect, lab } from "./pixels.js";
import { composite } from "./model/layers.js";
import { antsPath, combine, countOf, rectOf, shift } from "./model/mask.js";
import type { How } from "./model/mask.js";
import type { Frame, Pixels } from "./model/types.js";
import { w } from "../../../lib/i18n.js";
import type { GuideSection } from "../../../lib/guide_link.js";

export { antsPath, combine, countOf, rectOf, shift };
export type { How };
export { eraseSelected, fillSelected, recolourSelected, shadeSelected } from "./select_paint.js";

// A rule of the selection section (store.ts SETTINGS.select).
export type SelectRule = { mode: string; width: number; tolerance: number; keepOutline: boolean; shade: number; invert?: boolean };
export type Picked = { selection: Uint8Array; count: number; outline: string | null };

// The rules, as the selection tab's tiles offer them, each with its section of the guide: what a
// rule takes is that section's help line (the tile's hover card and the line under the tiles).
export const MODES: { value: string; label: string; guide: GuideSection }[] = [
  { value: "band", label: w("band"), guide: { page: "app-edit", anchor: "band" } },
  { value: "mismatch", label: w("mismatch"), guide: { page: "app-edit", anchor: "mismatch" } },
  { value: "outside", label: w("outside"), guide: { page: "app-edit", anchor: "outside" } },
];

// The frame's pixels as they show, RGBA.
export function shown(frame: Pick<Frame, "width" | "height" | "source" | "layers">): Pixels {
  const out = { data: new Uint8ClampedArray(frame.width * frame.height * 4) };
  composite(frame, out, fullRect(frame));
  return out.data;
}

// The pixels next to (x, y) inside the image, 4-neighbour.
function neighbours(x: number, y: number, width: number, height: number): number[] {
  const out: number[] = [];
  for (const [a, b] of [[x - 1, y], [x + 1, y], [x, y - 1], [x, y + 1]]) {
    if (a >= 0 && b >= 0 && a < width && b < height) out.push(b * width + a);
  }
  return out;
}

// Steps to the nearest pixel that is not `inside` (4-neighbour), 0 where not inside. With
// `border`, off the image counts as not inside.
export function distances(width: number, height: number, inside: ArrayLike<number>, border: boolean): Uint16Array {
  const d = new Uint16Array(width * height);
  const queue = new Int32Array(width * height);
  let head = 0;
  let tail = 0;
  const outsideAt = (x: number, y: number) => (x < 0 || y < 0 || x >= width || y >= height ? border : !inside[y * width + x]);
  for (let y = 0; y < height; y++) {
    for (let x = 0; x < width; x++) {
      const i = y * width + x;
      if (!inside[i]) continue;
      if (outsideAt(x - 1, y) || outsideAt(x + 1, y) || outsideAt(x, y - 1) || outsideAt(x, y + 1)) {
        d[i] = 1;
        queue[tail++] = i;
      }
    }
  }
  while (head < tail) {
    const i = queue[head++];
    const x = i % width;
    for (const j of neighbours(x, (i - x) / width, width, height)) {
      if (inside[j] && !d[j]) {
        d[j] = d[i] + 1;
        queue[tail++] = j;
      }
    }
  }
  return d;
}

const keyOf = (px: Pixels, j: number): number => (px[j] << 16) | (px[j + 1] << 8) | px[j + 2];

// The commonest colour of the band, as a key (r << 16 | g << 8 | b); -1 when the band is empty.
function commonest(px: Pixels, picked: Uint8Array): number {
  const counts = new Map<number, number>();
  let best = -1;
  let most = 0;
  for (let i = 0; i < picked.length; i++) {
    if (!picked[i]) continue;
    const k = keyOf(px, i * 4);
    const n = (counts.get(k) || 0) + 1;
    counts.set(k, n);
    if (n > most) {
      most = n;
      best = k;
    }
  }
  return best;
}

const labAt = (px: Pixels, i: number): number[] => lab(px[i * 4], px[i * 4 + 1], px[i * 4 + 2]);
const far = (a: number[], b: number[]): number => Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]);

// Whether band pixel `i` is unlike every pixel one step further in.
function unlikeInner(px: Pixels, d: Uint16Array, i: number, width: number, height: number, tolerance: number): boolean {
  const here = labAt(px, i);
  const x = i % width;
  let inner = 0;
  let unlike = 0;
  for (const j of neighbours(x, (i - x) / width, width, height)) {
    if (d[j] !== d[i] + 1) continue;
    inner++;
    if (far(here, labAt(px, j)) > tolerance) unlike++;
  }
  return inner > 0 && unlike === inner;
}

// The band pixels a mismatch takes, written into `selection`; the outline colour kept out, or null.
function mismatchOf(px: Pixels, d: Uint16Array, selection: Uint8Array, rule: SelectRule, width: number, height: number): string | null {
  const band = selection.slice();
  selection.fill(0);
  const kept = rule.keepOutline ? commonest(px, band) : -1;
  const keptLab = kept >= 0 ? lab(kept >> 16, (kept >> 8) & 255, kept & 255) : null;
  for (let i = 0; i < band.length; i++) {
    if (!band[i]) continue;
    if (keptLab && far(labAt(px, i), keptLab) <= rule.tolerance) continue;
    if (unlikeInner(px, d, i, width, height, rule.tolerance)) selection[i] = 1;
  }
  return kept >= 0 ? "#" + kept.toString(16).padStart(6, "0") : null;
}

// The pixels `rule` picks on `frame`: { selection, count, outline } where `outline` is the hex
// of the colour mismatch kept out (or null).
export function selectBy(frame: Frame, rule: SelectRule): Picked {
  return selectOn(shown(frame), frame.width, frame.height, rule);
}

// The pixels `rule` picks on RGBA pixels `px` of `width` × `height` (selectBy's arithmetic; the
// selection tab's tiles run it on the frame made small, rule_thumbs.ts).
export function selectOn(px: Pixels, width: number, height: number, rule: SelectRule): Picked {
  const opaque = new Uint8Array(width * height);
  for (let i = 0; i < opaque.length; i++) opaque[i] = px[i * 4 + 3] > 0 ? 1 : 0;
  const w = Math.max(1, Math.round(rule.width));
  const selection = new Uint8Array(width * height);
  let outline: string | null = null;
  const outside = rule.mode === "outside";
  const d = outside ? distances(width, height, opaque.map((v) => 1 - v), false) : distances(width, height, opaque, true);
  for (let i = 0; i < d.length; i++) if (d[i] && d[i] <= w) selection[i] = 1;
  if (!outside && rule.mode === "mismatch") outline = mismatchOf(px, d, selection, rule, width, height);
  if (rule.invert) for (let i = 0; i < selection.length; i++) selection[i] = 1 - selection[i];
  return { selection, count: countOf(selection), outline };
}

// How a press combines with the selection there is: shift adds, alt takes away, else what the
// options bar is set to.
export const howOf = (event: { shiftKey?: boolean; altKey?: boolean }, set: How = "replace"): How =>
  event.shiftKey ? "add" : event.altKey ? "take" : set;

// The options bar's choice, as the wand and the lasso offer it.
export const HOWS: [How, string][] = [["replace", "new"], ["add", "add shift"], ["take", "take alt"]];

// `selection` (or null) becomes the frame's, with its count and the ants' path.
export function hold(frame: Frame, selection: Uint8Array | null): void {
  frame.selection = selection && countOf(selection) ? selection : null;
  frame.selectionCount = countOf(frame.selection);
  frame.selectionPath = frame.selection ? antsPath(frame.selection, frame.width, frame.height) : "";
}

// Every pixel the frame shows with any alpha: the whole sprite (the frame menu's).
export function opaqueSelection(frame: Frame): Uint8Array {
  const px = shown(frame);
  const out = new Uint8Array(frame.width * frame.height);
  for (let i = 0; i < out.length; i++) out[i] = px[i * 4 + 3] > 0 ? 1 : 0;
  return out;
}

// The region of `matches` pixels joined to `start` (4-neighbour), into `out`.
function floodInto(out: Uint8Array, start: number, width: number, height: number, matches: (i: number) => boolean): void {
  const seen = new Uint8Array(out.length);
  const stack = [start];
  seen[start] = 1;
  while (stack.length) {
    const i = stack.pop()!; // the loop runs only while the stack holds something
    if (!matches(i)) continue;
    out[i] = 1;
    const cx = i % width;
    const cy = (i - cx) / width;
    for (const j of [cx > 0 ? i - 1 : -1, cx < width - 1 ? i + 1 : -1, cy > 0 ? i - width : -1, cy < height - 1 ? i + width : -1]) {
      if (j >= 0 && !seen[j]) {
        seen[j] = 1;
        stack.push(j);
      }
    }
  }
}

// The magic wand: the pixels the frame shows within `tolerance` (0-100, per channel) of the one at
// (x, y), flood-filled from it (4-neighbour) or anywhere when not `contiguous`. See-through pixels
// are never taken; a click on one picks nothing.
export function wandSelection(frame: Frame, x: number, y: number, tolerance: number, contiguous: boolean): Uint8Array {
  const { width, height } = frame;
  const px = shown(frame);
  const out = new Uint8Array(width * height);
  const start = y * width + x;
  if (x < 0 || y < 0 || x >= width || y >= height || !px[start * 4 + 3]) return out;
  const limit = tolerance * 2.55;
  const [r0, g0, b0] = [px[start * 4], px[start * 4 + 1], px[start * 4 + 2]];
  const matches = (i: number) =>
    px[i * 4 + 3] > 0 &&
    Math.abs(px[i * 4] - r0) <= limit &&
    Math.abs(px[i * 4 + 1] - g0) <= limit &&
    Math.abs(px[i * 4 + 2] - b0) <= limit;
  if (contiguous) {
    floodInto(out, start, width, height, matches);
    return out;
  }
  for (let i = 0; i < out.length; i++) if (matches(i)) out[i] = 1;
  return out;
}

// Whether the loop `points` encloses (cx, cy), even-odd.
function encloses(points: number[][], cx: number, cy: number): boolean {
  let inside = false;
  for (let i = 0, j = points.length - 1; i < points.length; j = i++) {
    const [xi, yi] = points[i];
    const [xj, yj] = points[j];
    if (yi > cy !== yj > cy && cx < ((xj - xi) * (cy - yi)) / (yj - yi) + xi) inside = !inside;
  }
  return inside;
}

// The lasso: every pixel whose centre the loop `points` ([x, y] in frame pixels) encloses, even-odd.
export function loopSelection(points: number[][], width: number, height: number): Uint8Array {
  const out = new Uint8Array(width * height);
  if (points.length < 3) return out;
  const xs = points.map((q) => q[0]);
  const ys = points.map((q) => q[1]);
  const x0 = Math.max(0, Math.floor(Math.min(...xs)));
  const x1 = Math.min(width - 1, Math.ceil(Math.max(...xs)));
  const y0 = Math.max(0, Math.floor(Math.min(...ys)));
  const y1 = Math.min(height - 1, Math.ceil(Math.max(...ys)));
  for (let y = y0; y <= y1; y++) {
    for (let x = x0; x <= x1; x++) {
      if (encloses(points, x + 0.5, y + 0.5)) out[y * width + x] = 1;
    }
  }
  return out;
}
