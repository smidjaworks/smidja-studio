// Recolour's arithmetic, the same as sprite-packer's recolour.py so the canvas shows what the
// server will write: a colour belongs to the group of the shade nearest to it in OKLab (the first
// in the table's order when two are as near), and a move takes it to a target colour first (the
// target's hue and chroma, each shade keeping its own step in lightness; `flat` is the target
// itself), then turns its hue, scales its chroma and shifts its lightness.

import { toHex } from "../ui/color_model.js";

export type Table = Schema<"GroupTable">;
export type Group = Schema<"ColourGroup">;
export type Move = Schema<"Move">;
export type Moves = Record<string, Move>;
type Triple = [number, number, number];

// "#rrggbb" as its three bytes.
export function hexToRgb(hex: string): Triple {
  const n = parseInt(hex.slice(1), 16);
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
}

// recolour.py NEUTRAL_CHROMA: under it a group is a grey, and takes a target's chroma as it is.
export const NEUTRAL_CHROMA = 0.035;

const LINEAR = Float64Array.from({ length: 256 }, (_, byte) => {
  const part = byte / 255;
  return part <= 0.04045 ? part / 12.92 : ((part + 0.055) / 1.055) ** 2.4;
});

// sRGB bytes as OKLab (L 0-1).
export function oklab(r: number, g: number, b: number): Triple {
  const [lr, lg, lb] = [LINEAR[r], LINEAR[g], LINEAR[b]];
  const l = Math.cbrt(0.4122214708 * lr + 0.5363325363 * lg + 0.0514459929 * lb);
  const m = Math.cbrt(0.2119034982 * lr + 0.6806995451 * lg + 0.1073969566 * lb);
  const s = Math.cbrt(0.0883024619 * lr + 0.2817188376 * lg + 0.6299787005 * lb);
  return [
    0.2104542553 * l + 0.793617785 * m - 0.0040720468 * s,
    1.9779984951 * l - 2.428592205 * m + 0.4505937099 * s,
    0.0259040371 * l + 0.7827717662 * m - 0.808675766 * s,
  ];
}

// Its own, not lib/format's clamp: it runs for every pixel.
const clip = (value: number): number => Math.min(1, Math.max(0, value));

function byteOf(linear: number): number {
  const part = clip(linear);
  const curved = part <= 0.0031308 ? part * 12.92 : 1.055 * part ** (1 / 2.4) - 0.055;
  return Math.floor(clip(curved) * 255 + 0.5);
}

// OKLab as sRGB bytes; a colour outside sRGB is clipped a channel at a time.
export function srgb(lightness: number, a: number, b: number): Triple {
  const l = (lightness + 0.3963377774 * a + 0.2158037573 * b) ** 3;
  const m = (lightness - 0.1055613458 * a - 0.0638541728 * b) ** 3;
  const s = (lightness - 0.0894841775 * a - 1.291485548 * b) ** 3;
  return [
    byteOf(4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s),
    byteOf(-1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s),
    byteOf(-0.0041960863 * l - 0.7034186147 * m + 1.707614701 * s),
  ];
}

// Lightness, chroma and hue in degrees (0-360) of sRGB bytes.
export function lch(r: number, g: number, b: number): Triple {
  const [lightness, a, bb] = oklab(r, g, b);
  const hue = ((Math.atan2(bb, a) * 180) / Math.PI + 360) % 360;
  return [lightness, Math.hypot(a, bb), hue];
}

export const lchOf = (hex: string): Triple => lch(...hexToRgb(hex));
export const packed = (r: number, g: number, b: number): number => (r << 16) | (g << 8) | b;

// The place in `table.groups` of a colour's group, -1 when the table has none.
export type Sorter = (r: number, g: number, b: number) => number;

export function sorterOf(table: Table): Sorter {
  const shades = table.groups.flatMap((group, place) => group.shades.map((shade) => ({ lab: oklab(...hexToRgb(shade.colour)), place })));
  const seen = new Map<number, number>();
  const nearest = (lab: Triple): number => {
    let best = -1;
    let least = Infinity;
    for (const shade of shades) {
      const far = (lab[0] - shade.lab[0]) ** 2 + (lab[1] - shade.lab[1]) ** 2 + (lab[2] - shade.lab[2]) ** 2;
      if (far < least) [best, least] = [shade.place, far];
    }
    return best;
  };
  return (r, g, b) => {
    const key = packed(r, g, b);
    let place = seen.get(key);
    if (place === undefined) seen.set(key, (place = nearest(oklab(r, g, b))));
    return place;
  };
}

const slidersRest = (move: Move): boolean => !move.hue && (move.saturation ?? 1) === 1 && !move.lightness;
// Whether a move changes nothing.
export const isStill = (move: Move | undefined): boolean => !move || (move.target == null && slidersRest(move));

// A colour (as lch) taken to the move's target.
function towards(own: Triple, group: Group, target: string, flat: boolean): Triple {
  const goal = lchOf(target);
  if (flat) return goal;
  const groups = lchOf(group.colour);
  return [clip(goal[0] + (own[0] - groups[0])), groups[1] < NEUTRAL_CHROMA ? goal[1] : own[1] * (goal[1] / groups[1]), goal[2]];
}

// A colour of `group` as `move` leaves it.
export function movedColour(r: number, g: number, b: number, group: Group, move: Move): Triple {
  if (isStill(move)) return [r, g, b];
  if (move.flat && move.target != null && slidersRest(move)) return hexToRgb(move.target);
  let own = lch(r, g, b);
  if (move.target != null) own = towards(own, group, move.target, !!move.flat);
  const lightness = clip(own[0] + (move.lightness ?? 0) / 100);
  const chroma = own[1] * (move.saturation ?? 1);
  const angle = ((own[2] + (move.hue ?? 0)) * Math.PI) / 180;
  return srgb(lightness, chroma * Math.cos(angle), chroma * Math.sin(angle));
}

// A colour as the look leaves it, packed (`packed`), or -1 when it stays as it is.
export type Recolourer = (r: number, g: number, b: number) => number;

// What `moves` do to the colours of `table`; null when they move nothing. A locked group stays.
export function recolourerOf(table: Table, moves: Moves, sorter: Sorter): Recolourer | null {
  const moving = table.groups.map((group) => (!group.locked && !isStill(moves[group.id]) ? moves[group.id] : null));
  if (!moving.some(Boolean)) return null;
  const seen = new Map<number, number>();
  return (r, g, b) => {
    const key = packed(r, g, b);
    let after = seen.get(key);
    if (after === undefined) {
      const place = sorter(r, g, b);
      const move = place < 0 ? null : moving[place];
      after = move ? packed(...movedColour(r, g, b, table.groups[place], move)) : -1;
      seen.set(key, after === key ? -1 : after);
    }
    return seen.get(key)!; // set just above when it was not there
  };
}

// "#rrggbb" of three bytes (rounded), as ColorBox writes one.
export const hexOf = (r: number, g: number, b: number): string => toHex({ r, g, b });
