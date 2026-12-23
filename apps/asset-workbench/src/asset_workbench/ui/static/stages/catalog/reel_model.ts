// The reel, worked out from the catalog and the decoded animations: what each direction shows,
// which direction and animation are on the stage, the zooms, and how an animation's height differs.
// reel.tsx draws it.

import { standsOf, standsOff, viewScale } from "../../shared/anim_play.js";
import type { Anim, AnimState, Zoom } from "../../shared/anim_play.js";
import { MIRROR } from "../../shared/assign_dialog.js";
import { directionText } from "../../shared/catalog_status.js";
import { joined } from "../../lib/format.js";
import { t, tn } from "../../lib/i18n.js";
import { animReadout } from "./sides_model.js";
import { playsOf, slotOf } from "./slot_player.js";
import type { CatalogAnimation, CatalogData, Character, CoverageMatrix } from "./state.js";

const TILE = [92, 72]; // px a tile's picture may fill
const ROUND = 16; // px kept clear beside and over a figure on the stage

// A base's row or a variation's sub-row: only its cells are read.
type CoverageRow = Pick<CoverageMatrix["rows"][number], "cells">;
type CoverageType = CoverageMatrix["anim_types"][number];

// One anim type in a direction: a file that plays (its own, or the opposite side's mirrored), or an empty slot.
export type Shown =
  | { type: CoverageType; slot: CatalogAnimation | undefined; url: string; from: string; isMirrored?: boolean; isEmpty?: false }
  | { type: CoverageType; slot: CatalogAnimation | undefined; isEmpty: true; isRequired: boolean };
export type Played = Extract<Shown, { url: string }>;
export type Facing = { direction: string; shows: Shown[] };

// What one direction shows of an anim type: its own file, the opposite one mirrored, an empty slot
// (required, or a slot with no file), or nothing.
function shownOf(data: CatalogData, character: Character, row: CoverageRow, type: CoverageType, side: string, isMirroring: boolean): Shown | null {
  const slot = slotOf(data, character, type.id, side);
  const own = playsOf(slot);
  if (own) return { type, slot, url: own, from: side };
  const twinSlot = isMirroring && MIRROR[side] ? slotOf(data, character, type.id, MIRROR[side]) : undefined;
  const twin = playsOf(twinSlot);
  if (twin) return { type, slot: twinSlot, url: twin, from: MIRROR[side], isMirrored: true };
  const cell = row.cells[type.id];
  if (cell.required || slot) return { type, slot, isEmpty: true, isRequired: !!cell.required };
  return null;
}

export function facingsOf(data: CatalogData, character: Character, row: CoverageRow, types: CoverageType[], names: string[], isMirroring: boolean): Facing[] {
  return names.map((side) => ({
    direction: side,
    shows: types.map((type) => shownOf(data, character, row, type, side, isMirroring)).filter((x): x is Shown => x !== null),
  }));
}

export const playedOf = (facings: Facing[]): Played[] => facings.flatMap((facing) => facing.shows.filter((x): x is Played => !x.isEmpty));

const isIdle = (shown: Played): boolean => shown.type.name.trim().toLowerCase() === "idle";

export type OnStage = { facing: Facing | undefined; chosen: Played | undefined; idle: Played | undefined };

// The direction and the animation on the stage: the ones picked, else the first direction with a
// file of its own, and its idle, else the first that plays.
export function onStageOf(facings: Facing[], direction: string | null, typeId: string | null): OnStage {
  const facing = facings.find((one) => one.direction === direction)
    ?? facings.find((one) => playedOf([one]).some((shown) => !shown.isMirrored)) ?? facings[0];
  const played = facing ? playedOf([facing]) : [];
  const idle = played.find(isIdle);
  return { facing, idle, chosen: played.find((shown) => shown.type.id === typeId) ?? idle ?? played[0] };
}

export type Extent = { wide: number; tall: number };

// The room figures standing on one spot need, in file pixels: `tall` over the floor (the standing
// line's too), `wide` twice the farthest opaque pixel from the middle, for a file stands by its middle.
export function extentOf(anims: AnimState[], standing: number | null = null): Extent {
  const known = anims.filter((anim): anim is Anim => !!anim);
  const reachOf = ({ box, width }: Anim) => (box ? 2 * Math.max(width / 2 - box.left, box.right + 1 - width / 2) : width);
  return {
    wide: Math.max(1, ...known.map(reachOf)),
    tall: Math.max(1, standing || 0, ...known.map((anim) => standsOf(anim) ?? anim.height)),
  };
}

// One zoom for every tile, so their sizes compare.
export const tileZoomOf = ({ wide, tall }: Extent): number => viewScale("fit", [wide, tall], TILE[0], TILE[1]);

// The stage's zoom: at "fit" the biggest whole one every animation of the direction fits at (less
// than one only when a file is bigger than the stage), so a choice never changes the scale.
export const stageZoomOf = (zoom: Zoom, { wide, tall }: Extent, width: number, height: number): number =>
  viewScale(zoom, [wide, tall], Math.max(1, width - ROUND), Math.max(1, height - ROUND));

// How big the ground must be to hold the figures at `zoom`; past the stage, it scrolls.
export const groundOf = ({ wide, tall }: Extent, zoom: number) =>
  ({ width: Math.ceil(wide * zoom) + ROUND, height: Math.ceil(tall * zoom) + ROUND });

// "6 px under idle": against the set standing height, or the idle when none is set; "" when level.
function differsOf(shown: Played, anim: AnimState, idle: Played | undefined, idleAnim: AnimState, standing: number | null): string {
  const stands = standsOf(anim);
  const against = standing ?? (idle && idle !== shown ? standsOf(idleAnim) : null);
  if (!stands || !against || stands === against) return "";
  const n = Math.abs(stands - against);
  if (standing) return stands < against ? t("{n} px under its set height", { n }) : t("{n} px over its set height", { n });
  const type = idle?.type.name ?? "";
  return stands < against ? t("{n} px under {type}", { n, type }) : t("{n} px over {type}", { n, type });
}

// What the stage says under the animation: "145 px · 15 fps · 10 frames · 6 px under idle".
export function stageReadout(shown: Played, anims: Record<string, AnimState>, idle: Played | undefined, standing: number | null): string {
  const anim = anims[shown.url];
  return joined(
    animReadout(anim),
    anim ? tn(anim.frames.length, "{n} frame", "{n} frames") : "",
    differsOf(shown, anim, idle, idle && anims[idle.url], standing),
    shown.isMirrored ? t("{side}, mirrored", { side: directionText(shown.from) }) : "",
  );
}

// Whether an animation is marked: only a looping type (idle, walk, run) is held to the set height,
// as a jump's arc, a raised attack or a death is meant to differ.
export const isOff = (shown: Played, anim: AnimState, standing: number | null): boolean =>
  !!shown.type.loops && standsOff(anim, standing);

// What stands off its set height, once per anim type: "run stands 46 px".
export function offOf(facings: Facing[], types: CoverageType[], anims: Record<string, AnimState>, standing: number | null): string[] {
  const played = playedOf(facings);
  const off: string[] = [];
  for (const type of types) {
    const shown = played.find((x) => x.type.id === type.id && isOff(x, anims[x.url], standing));
    if (shown) off.push(t("{type} stands {n} px", { type: type.name, n: standsOf(anims[shown.url]) }));
  }
  return off;
}
