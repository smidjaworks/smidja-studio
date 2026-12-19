// The reel's layout, worked out from the catalog and the decoded animations: what each direction's
// strip shows, how high the strips stand and how wide each anim type's column is, and what stands
// off its set height. reel.tsx draws it.

import { fitZoom, standsOf, standsOff } from "../../shared/anim_play.js";
import type { AnimState, Zoom } from "../../shared/anim_play.js";
import { MIRROR } from "../../shared/assign_dialog.js";
import { t } from "../../lib/i18n.js";
import { playsOf, slotOf } from "./slot_player.js";
import type { CatalogAnimation, CatalogData, Character, CoverageMatrix } from "./state.js";

export const ROOM = 160; // px the tallest sprite may stand at "fit"
export const FLOOR = 64; // px under the floor line: the name, the readout and *open in the scene →*
export const EMPTY = 112; // px an empty slot stands at most
const NARROW = 124; // px a column is at the least (an empty slot and its button fit)

// A base's row or a variation's sub-row: only its cells are read.
type CoverageRow = Pick<CoverageMatrix["rows"][number], "cells">;
type CoverageType = CoverageMatrix["anim_types"][number];

// One column of a strip: a file that plays (its own, or the opposite side's mirrored), or an empty slot.
export type Shown =
  | { type: CoverageType; slot: CatalogAnimation | undefined; url: string; from: string; isMirrored?: boolean; isEmpty?: false }
  | { type: CoverageType; slot: CatalogAnimation | undefined; isEmpty: true; isRequired: boolean };
export type Played = Extract<Shown, { url: string }>;
export type Strip = { direction: string; shows: Shown[] };

// What one direction's strip shows of an anim type: its own file, the opposite one mirrored, an
// empty slot (required, or a slot with no file), or nothing.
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

export function stripsOf(data: CatalogData, character: Character, row: CoverageRow, types: CoverageType[], names: string[], isMirroring: boolean): Strip[] {
  return names.map((side) => ({
    direction: side,
    shows: types.map((type) => shownOf(data, character, row, type, side, isMirroring)).filter((x): x is Shown => x !== null),
  }));
}

export const playedOf = (strips: Strip[]): Played[] => strips.flatMap((strip) => strip.shows.filter((x): x is Played => !x.isEmpty));

export type ReelLayout = { zoom: number; high: number; wide: Record<string, number> };

// The zoom, every strip as high as the tallest sprite (and the standing line), so the strips line
// up, and an anim type's column as wide in every strip, so a type stands above itself.
export function layoutOf(strips: Strip[], types: CoverageType[], anims: Record<string, AnimState>, zoomChosen: Zoom, standing: number | null): ReelLayout {
  const played = playedOf(strips);
  const known = [...new Set(played.map((x) => x.url))].map((url) => anims[url]).filter((anim) => !!anim);
  const zoom = fitZoom(zoomChosen, Math.max(standing || 0, ...known.map((a) => a.height)), ROOM);
  const high = Math.max(EMPTY + 8, (standing || 0) * zoom + 22, ...known.map((a) => (a.box ? (a.box.bottom + 1) * zoom : a.height * zoom))) + 12;
  const widthOf = (url: string) => (anims[url]?.width ?? 0) * zoom + 16;
  const wide = Object.fromEntries(types.map((type) => [type.id, Math.max(NARROW, ...played
    .filter((x) => x.type.id === type.id && anims[x.url]).map((x) => widthOf(x.url)))]));
  return { zoom, high, wide };
}

// What stands off its set height, once per anim type: "run stands 46 px". Only a looping type
// (idle, walk, run) is held to it: a jump's arc, a raised attack or a death is meant to differ.
export function offOf(strips: Strip[], types: CoverageType[], anims: Record<string, AnimState>, standing: number | null): string[] {
  const played = playedOf(strips);
  const off: string[] = [];
  for (const type of types.filter((one) => one.loops)) {
    const shown = played.find((x) => x.type.id === type.id && standsOff(anims[x.url], standing));
    if (shown) off.push(t("{type} stands {n} px", { type: type.name, n: standsOf(anims[shown.url]) }));
  }
  return off;
}

