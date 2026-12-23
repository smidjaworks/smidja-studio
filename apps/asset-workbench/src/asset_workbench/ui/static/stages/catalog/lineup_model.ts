// The line-up's rules, apart from its drawing (lineup.tsx, lineup_check.tsx, lineup_every.tsx):
// which slot of a character shows facing a way, the middle pace, what is off, the cast's order,
// and the measured lines and rows the two views draw.

import { standsOf, standsOff } from "../../shared/anim_play.js";
import type { Anim, AnimState } from "../../shared/anim_play.js";
import { MIRROR, directionsOf } from "../../shared/assign_dialog.js";
import { ROLES } from "../../shared/catalog_status.js";
import { playsOf, slotOf } from "./slot_player.js";
import type { AnimType, CatalogData, Character, CoverageMatrix } from "./state.js";

export const FACINGS = ["right", "left", "down", "up"]; // named as the directions are everywhere (directionLabel)
export const ORDERS = ["height", "name", "role"];
export const VIEWS = ["one", "every"];
export const FLOOR = 30; // px under the floor line, for the feet's shadow of room
export const ROW_FLOOR = 14; // the same under each floor of "every animation"
export const ROOM = 300; // px the tallest file may stand at "fit"
export const ROW_ROOM = 110; // the same in a floor of "every animation"
export const HEAD = 120; // px of a floor's head in "every animation"
// The least room, in px, an empty cast still gets: a floor's height and a character's column.
export const FLOOR_HIGH = 160;
export const FLOOR_WIDE = 130;
export const ROW_HIGH = 84; // the same in "every animation"
export const ROW_WIDE = 110;

export const isOneOf = (choices: string[]) => (value: unknown): boolean => typeof value === "string" && choices.includes(value);

// The slot shown: the direction it faces, whether mirrored, its file, and whether it is only
// the way it is drawn (none faces the way asked).
export type Pick = { direction: string; mirrored: boolean; ref: string; asDrawn?: boolean };
export type Cell = CoverageMatrix["rows"][number]["cells"][string];
// A character in "one animation", or in a floor of "every animation".
export type Member = { character: Character; shows: Pick | null; cell?: Cell };
export type GridRow = { type: AnimType; cells: Member[] };

// Which slot of a character shows for an anim type facing a way: that way, else the opposite one
// mirrored, else any way it has (as drawn). {slot, direction, mirrored} or null.
export function pick(data: CatalogData, character: Character, typeId: string, facing: string): Pick | null {
  const names = directionsOf(character.directions);
  const has = (side: string) => playsOf(slotOf(data, character, typeId, side));
  const shown = (side: string, isMirrored: boolean, asDrawn?: boolean): Pick | null => {
    const ref = has(side);
    if (!ref) return null;
    return asDrawn ? { direction: side, mirrored: isMirrored, ref, asDrawn } : { direction: side, mirrored: isMirrored, ref };
  };
  if (names.length === 1) return shown(names[0], false);
  if (has(facing)) return shown(facing, false);
  if (MIRROR[facing] && has(MIRROR[facing])) return shown(MIRROR[facing], true);
  const any = names.find(has);
  return any !== undefined ? shown(any, false, true) : null;
}

// The middle pace: of an even count, halfway between the two middle ones, so of two characters at
// 8 and 12 neither is said to be off, rather than always the slower one.
const median = (values: number[]): number | null => {
  const sorted = [...values].sort((a, b) => a - b);
  const half = Math.floor(sorted.length / 2);
  if (!sorted.length) return null;
  return sorted.length % 2 ? sorted[half] : (sorted[half - 1] + sorted[half]) / 2;
};

// The middle pace of a cast doing one animation.
export const middleFps = (cast: Member[], animOf: (member: Member) => AnimState): number | null =>
  median(cast.map(animOf).filter((anim): anim is Anim => !!anim).map((a) => a.fps));

// Off by the line-up's two rules: a set standing height more than a tenth from the measured one
// (`standsOff`), and an fps 2 or more from the middle one.
const fpsOff = (fps: number | null | undefined, middle: number | null): boolean => !!(fps && middle && Math.abs(fps - middle) >= 2);
// A signed difference in px, with a real minus.
export const signed = (n: number): string => (n > 0 ? `+${n}` : n < 0 ? `−${-n}` : "0");

// The cast in the chosen order: tallest first (those with nothing measured last), by name, or by
// role in the catalog's order and then by name.
export function ordered<Entry extends { character: Character }>(cast: Entry[], order: string, heightOf: (entry: Entry) => number | null | undefined): Entry[] {
  const byName = (a: Entry, b: Entry) => a.character.name.localeCompare(b.character.name);
  const role = (entry: Entry) => { const i = ROLES.indexOf(entry.character.role); return i < 0 ? ROLES.length : i; };
  return [...cast].sort((a, b) => {
    if (order === "height") return (heightOf(b) || 0) - (heightOf(a) || 0) || byName(a, b);
    if (order === "role") return role(a) - role(b) || byName(a, b);
    return byName(a, b);
  });
}

// A character's line in the height check: what it shows, how tall it stands and is set, and what is off.
export type Line = Member & { anim: AnimState; stands: number | null; set: number | null; isTall: boolean; isQuick: boolean };

export function linesOf(cast: Member[], type: AnimType | undefined, animOf: (member: Member) => AnimState): Line[] {
  const fpsMiddle = middleFps(cast, animOf);
  return cast.map((member) => {
    const anim = animOf(member);
    const stands = standsOf(anim);
    const set = member.character.standing_height || null;
    return { ...member, anim, stands, set, isTall: !!(type && type.loops) && standsOff(anim, set), isQuick: fpsOff(anim && anim.fps, fpsMiddle) };
  });
}

// A character's cell in a floor of "every animation", measured.
export type EveryCell = Member & { anim: AnimState; stands: number | null; isOff: boolean };
export type EveryRow = { type: AnimType; cells: EveryCell[] };

export function everyRowsOf(grid: GridRow[], members: Character[], animOf: (member: Member) => AnimState): EveryRow[] {
  const columnOf = new Map(members.map((character, i) => [character.id, i]));
  return grid.map((row) => {
    const cells = [...row.cells].sort((a, b) => (columnOf.get(a.character.id) ?? 0) - (columnOf.get(b.character.id) ?? 0));
    const middle = middleFps(cells, animOf);
    return {
      ...row,
      cells: cells.map((member) => {
        const anim = animOf(member);
        const stands = standsOf(anim);
        // A standing height is how tall a character stands, so only a looping type (idle, walk, run) is
        // held to it: a jump's arc, a raised attack or a death is meant to be taller or shorter.
        const isTall = row.type.loops && standsOff(anim, member.character.standing_height);
        return { ...member, anim, stands, isOff: isTall || fpsOff(anim && anim.fps, middle) };
      }),
    };
  });
}
