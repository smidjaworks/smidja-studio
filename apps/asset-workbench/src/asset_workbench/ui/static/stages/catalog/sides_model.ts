// The sides' layout, worked out from the catalog and the decoded animations: what each side shows
// of one animation, where it stands on the layout's grid, how big every side's cell is, and what
// its readout says. sides.tsx draws it.

import { fitZoom, standsOf } from "../../shared/anim_play.js";
import type { Anim, AnimState, Zoom } from "../../shared/anim_play.js";
import { MIRROR } from "../../shared/assign_dialog.js";
import { directionText } from "../../shared/catalog_status.js";
import type { Layout } from "../../shared/game_view.js";
import { t } from "../../lib/i18n.js";
import { playsOf, slotOf } from "./slot_player.js";
import type { AnimType, CatalogAnimation, CatalogData, Character, CoverageMatrix } from "./state.js";

const ROOM = 120; // px the tallest sprite may stand at "fit"
export const SAY = 40; // px under a side's floor: its name and readout
export const LOW = 96; // px a side stands high at the least, an empty slot's box too
const NARROW = 128; // px a side's cell is at the least (an empty slot and its button fit)

type GridPlace = Record<string, [column: number, row: number]>;

// Where each side stands, as [column, row] of the layout's grid: a square is 3 by 3 seen from above,
// up away from the camera; isometric is a diamond on a 5 by 5 grid, the diagonals along its edges.
const SQUARE: GridPlace = { up: [2, 1], up_right: [3, 1], right: [3, 2], down_right: [3, 3], down: [2, 3], down_left: [1, 3], left: [1, 2], up_left: [1, 1] };
const DIAMOND: GridPlace = { up: [3, 1], up_right: [4, 2], right: [5, 3], down_right: [4, 4], down: [3, 5], down_left: [2, 4], left: [1, 3], up_left: [2, 2] };
const CROSS: GridPlace = { up: [2, 1], right: [3, 2], down: [2, 3], left: [1, 2] };

// A base's row or a variation's sub-row: only its cells are read.
type CoverageRow = Pick<CoverageMatrix["rows"][number], "cells">;

// One side: its own file, the opposite one mirrored, or an empty slot.
export type Side =
  | { direction: string; slot?: CatalogAnimation; url: string; from: string; isMirrored?: boolean; isEmpty?: false }
  | { direction: string; slot: CatalogAnimation | undefined; isEmpty: true; isRequired: boolean };

// What each side shows of the animation.
export function sidesOf(data: CatalogData, character: Character, row: CoverageRow, type: AnimType, names: string[], isMirroring: boolean): Side[] {
  return names.map((side): Side => {
    const slot = slotOf(data, character, type.id, side);
    const own = playsOf(slot);
    if (own) return { direction: side, slot, url: own, from: side };
    const twin = isMirroring && MIRROR[side] ? playsOf(slotOf(data, character, type.id, MIRROR[side])) : null;
    if (twin) return { direction: side, url: twin, from: MIRROR[side], isMirrored: true };
    return { direction: side, slot, isEmpty: true, isRequired: !!row.cells[type.id].required };
  });
}

export type SidesSize = { zoom: number; high: number; wide: number };

// The zoom, and every side as high and as wide as the largest (and a little air), so the layout's
// grid is even.
export function sizeOf(known: Anim[], zoomChosen: Zoom): SidesSize {
  const zoom = fitZoom(zoomChosen, Math.max(0, ...known.map((a) => a.height)), ROOM);
  const high = Math.max(LOW, ...known.map((a) => (a.box ? (a.box.bottom + 1) * zoom : a.height * zoom))) + 8;
  const wide = Math.max(NARROW, ...known.map((a) => a.width * zoom + 16));
  return { zoom, high, wide };
}

// Where a side stands on the layout's grid; nothing on a floor.
export function placeOf(direction: string, layout: Layout, count: number): { gridColumn?: string; gridRow?: string } {
  if (layout === "floor") return {};
  const grid = count === 4 ? CROSS : layout === "diamond" ? DIAMOND : SQUARE;
  const at = grid[direction];
  return at ? { gridColumn: String(at[0]), gridRow: String(at[1]) } : {};
}

// "32 px · 12 fps": where an animation stands and how fast it plays; "" while it is read.
export const animReadout = (anim: AnimState): string =>
  (anim ? `${standsOf(anim) ? standsOf(anim) + " px · " : ""}${anim.fps} fps` : "");

// What a side's cell says under it.
export function readoutOf(side: Side, anim: AnimState): string {
  if (side.isEmpty) return side.isRequired ? t("required") : t("no file");
  if (side.isMirrored) return t("{side}, mirrored", { side: directionText(side.from) });
  return animReadout(anim);
}

// What the list beside says of a side.
export function listedOf(side: Side): string {
  if (side.isEmpty) return side.isRequired ? t("missing") : t("no file");
  return side.isMirrored ? t("{side}, mirrored", { side: directionText(side.from) }) : t("made");
}

export const sideName = (direction: string): string => directionText(direction) || t("one direction");
