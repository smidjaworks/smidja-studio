// A tile layer's arithmetic (tiles.tsx draws it): the cells as a map, the paint tools, and the edge
// check.
//
// A cell is [x, y, tile x, tile y], in tiles. A stamp is the block of the tileset picked in the
// palette ({tx, ty, w, h}); the brush prints it, a box repeats it, a fill repeats it over the run of
// cells that were alike. The edge check compares the pixels two painted neighbours touch with: a step
// there that is much bigger than the steps inside either tile is a seam the eye catches, so it is
// outlined amber on the level and counted in the inspector.

import type { Cell, Stamp } from "./model.js";
import { w } from "../../lib/i18n.js";

// The tools by id; their keys are the level scope's actions of the same ids (editor.tsx).
export const TILE_TOOLS = [["brush", w("brush")], ["box", w("box")], ["fill", w("fill")], ["erase", w("erase")]] as const;
export type TileTool = (typeof TILE_TOOLS)[number][0];
export const COLLISIONS: [TileCollision, string][] = [["solid", w("solid")], ["one_way", w("one way")], ["none", w("none")]];
export type TileCollision = Schema<"LevelTileLayer">["collision"];
// How much bigger than the steps inside the two tiles the step across their edge may be.
const SEAM = 28;
const FILL_MAX = 20000;

export type CellMap = Map<string, Cell>;
// The level's grid, in tiles.
export type Bounds = { columns: number; rows: number };
// A tileset's picture and its pixels, cut into `src` px tiles.
export type Tileset = { img: HTMLImageElement; pixels: ImageData | null; w: number; h: number; src: number; columns: number; rows: number };
// An edge that does not meet: on the cell's right, or else under it.
export type Seam = { x: number; y: number; right: boolean };

export const at = (x: number, y: number): string => `${x},${y}`;
const mod = (n: number, m: number): number => ((n % m) + m) % m;

export const cellMap = (cells: Cell[]): CellMap => new Map(cells.map((cell) => [at(cell[0], cell[1]), cell]));
export const cellList = (map: CellMap): Cell[] => [...map.values()];

// The mean step between two strips of `len` pixels: from `a` and from `b`, each walking `by`.
// Pixels clear in both are skipped; a step in alpha counts like one in colour.
function strip(pixels: ImageData, a: [number, number], b: [number, number], by: [number, number], len: number): number {
  const { data, width } = pixels;
  let sum = 0;
  let count = 0;
  for (let i = 0; i < len; i++) {
    const p = ((a[1] + i * by[1]) * width + a[0] + i * by[0]) * 4;
    const q = ((b[1] + i * by[1]) * width + b[0] + i * by[0]) * 4;
    if (data[p + 3] < 32 && data[q + 3] < 32) continue;
    const red = data[p] - data[q];
    const green = data[p + 1] - data[q + 1];
    const blue = data[p + 2] - data[q + 2];
    sum += Math.sqrt(red * red + green * green + blue * blue) + Math.abs(data[p + 3] - data[q + 3]);
    count++;
  }
  return count ? sum / count : 0;
}

// The step across the edge from tile `a` to tile `b` (b to the right of a, or below it), less the
// biggest step just inside either.
function edgeStep(pixels: ImageData, s: number, a: number[], b: number[], isRight: boolean): number {
  const [ax, ay, bx, by] = [a[0] * s, a[1] * s, b[0] * s, b[1] * s];
  if (isRight) {
    const across = strip(pixels, [ax + s - 1, ay], [bx, by], [0, 1], s);
    return across - Math.max(strip(pixels, [ax + s - 2, ay], [ax + s - 1, ay], [0, 1], s), strip(pixels, [bx, by], [bx + 1, by], [0, 1], s));
  }
  const across = strip(pixels, [ax, ay + s - 1], [bx, by], [1, 0], s);
  return across - Math.max(strip(pixels, [ax, ay + s - 2], [ax, ay + s - 1], [1, 0], s), strip(pixels, [bx, by], [bx, by + 1], [1, 0], s));
}

// Whether tile `a` and tile `b` make a seam, each pair measured once.
function seamBetween(set: Tileset & { pixels: ImageData }, memo: Map<string, boolean>, a: number[], b: number[], isRight: boolean): boolean {
  const id = `${a[0]},${a[1]}${isRight ? ">" : "v"}${b[0]},${b[1]}`;
  if (memo.has(id)) return memo.get(id) as boolean; // just asked
  const found = set.src >= 2 && edgeStep(set.pixels, set.src, a, b, isRight) > SEAM;
  memo.set(id, found);
  return found;
}

// The edges between painted neighbours that do not meet. Empty while the tileset's pixels are not known.
export function seams(cells: Cell[], set: Tileset | null): Seam[] {
  if (!set?.pixels) return [];
  const known = set as Tileset & { pixels: ImageData }; // its pixels were just asked for
  const memo = new Map<string, boolean>();
  const map = cellMap(cells);
  const inSet = (cell: Cell | undefined): cell is Cell => !!cell && cell[2] < set.columns && cell[3] < set.rows;
  const out: Seam[] = [];
  for (const cell of cells) {
    if (!inSet(cell)) continue;
    const right = map.get(at(cell[0] + 1, cell[1]));
    if (inSet(right) && seamBetween(known, memo, [cell[2], cell[3]], [right[2], right[3]], true)) out.push({ x: cell[0], y: cell[1], right: true });
    const below = map.get(at(cell[0], cell[1] + 1));
    if (inSet(below) && seamBetween(known, memo, [cell[2], cell[3]], [below[2], below[3]], false)) out.push({ x: cell[0], y: cell[1], right: false });
  }
  return out;
}

// ---- the paint tools: each changes a Map of cells in place -----------------------------------------

const inBounds = (bounds: Bounds, x: number, y: number): boolean => x >= 0 && y >= 0 && x < bounds.columns && y < bounds.rows;

function put(map: CellMap, bounds: Bounds, x: number, y: number, tx: number, ty: number): void {
  if (inBounds(bounds, x, y)) map.set(at(x, y), [x, y, tx, ty]);
}

// The brush: the stamp printed with its top-left tile on (x, y).
export function stampAt(map: CellMap, bounds: Bounds, stamp: Stamp, x: number, y: number): void {
  for (let dy = 0; dy < stamp.h; dy++) for (let dx = 0; dx < stamp.w; dx++) put(map, bounds, x + dx, y + dy, stamp.tx + dx, stamp.ty + dy);
}

// The cells a box from (x0, y0) to (x1, y1) covers, the stamp repeated from its first corner.
export function boxOf(map: CellMap, bounds: Bounds, stamp: Stamp, x0: number, y0: number, x1: number, y1: number): void {
  const [left, right] = [Math.min(x0, x1), Math.max(x0, x1)];
  const [top, bottom] = [Math.min(y0, y1), Math.max(y0, y1)];
  for (let y = top; y <= bottom; y++) {
    for (let x = left; x <= right; x++) put(map, bounds, x, y, stamp.tx + mod(x - x0, stamp.w), stamp.ty + mod(y - y0, stamp.h));
  }
}

// The run of cells joined to (x, y) that hold the same tile (or are empty, as it is); at most FILL_MAX.
function runFrom(map: CellMap, bounds: Bounds, x: number, y: number): [number, number][] {
  const tileAt = (cx: number, cy: number): string => { const cell = map.get(at(cx, cy)); return cell ? `${cell[2]},${cell[3]}` : ""; };
  const target = tileAt(x, y);
  const seen = new Set([at(x, y)]);
  const todo: [number, number][] = [[x, y]];
  const run: [number, number][] = [];
  while (todo.length && run.length < FILL_MAX) {
    const [cx, cy] = todo.pop() as [number, number]; // the loop holds while there is one
    run.push([cx, cy]);
    for (const [nx, ny] of [[cx + 1, cy], [cx - 1, cy], [cx, cy + 1], [cx, cy - 1]]) {
      const id = at(nx, ny);
      if (!inBounds(bounds, nx, ny) || seen.has(id) || tileAt(nx, ny) !== target) continue;
      seen.add(id);
      todo.push([nx, ny]);
    }
  }
  return run;
}

// A fill from (x, y): the run there takes the stamp, repeated from (x, y). Answers how many were filled.
export function fillFrom(map: CellMap, bounds: Bounds, stamp: Stamp, x: number, y: number): number {
  if (!inBounds(bounds, x, y)) return 0;
  const run = runFrom(map, bounds, x, y);
  for (const [cx, cy] of run) put(map, bounds, cx, cy, stamp.tx + mod(cx - x, stamp.w), stamp.ty + mod(cy - y, stamp.h));
  return run.length;
}

export function eraseAt(map: CellMap, x: number, y: number): void {
  map.delete(at(x, y));
}

// The cells a stroke passes from (x0, y0) to (x1, y1), so a quick drag leaves no gaps.
export function cellsBetween(x0: number, y0: number, x1: number, y1: number): [number, number][] {
  const steps = Math.max(Math.abs(x1 - x0), Math.abs(y1 - y0));
  const out: [number, number][] = [];
  for (let i = 1; i <= steps; i++) out.push([Math.round(x0 + ((x1 - x0) * i) / steps), Math.round(y0 + ((y1 - y0) * i) / steps)]);
  return out;
}
