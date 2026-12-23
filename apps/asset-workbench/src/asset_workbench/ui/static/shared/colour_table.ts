// A set's colour groups changed by hand: a group named, locked, joined with another or split in
// two. Each answers a new table; the server reads it again (its shades dark to light, its colour,
// tone and count worked out), so what a change leaves of those is only a stand-in.

import { lchOf, NEUTRAL_CHROMA } from "./colour_math.js";
import type { Group, Table } from "./colour_math.js";
import { tw, w } from "../lib/i18n.js";

type Shade = Group["shades"][number];

const TONES: Record<Group["tone"], string> = {
  black: w("black"), grey: w("grey"), white: w("white"), brown: w("brown"), pink: w("pink"), red: w("red"),
  orange: w("orange"), yellow: w("yellow"), green: w("green"), teal: w("teal"), blue: w("blue"), purple: w("purple"),
};

// What a group is called: the name it was given, else what its hue is called.
export const nameOf = (group: Group): string => group.name || tw(TONES[group.tone]);

const changed = (table: Table, id: string, change: (group: Group) => Group): Table =>
  ({ ...table, groups: table.groups.map((group) => (group.id === id ? change(group) : group)) });

// The longest name a colour group takes.
export const GROUP_NAME_MAX = 40;

export function renamed(table: Table, id: string, name: string): Table {
  return changed(table, id, ({ name: _was, ...rest }) => (name.trim() ? { ...rest, name: name.trim().slice(0, GROUP_NAME_MAX) } : rest));
}

export function locked(table: Table, id: string, isLocked: boolean): Table {
  return changed(table, id, ({ locked: _was, ...rest }) => (isLocked ? { ...rest, locked: true } : rest));
}

const counted = (shades: Shade[]): number => shades.reduce((sum, shade) => sum + shade.count, 0);

// `gone`'s shades in `into`, which keeps its name and its lock.
export function joined(table: Table, into: string, gone: string): Table {
  const left = table.groups.find((group) => group.id === gone);
  if (!left || into === gone) return table;
  const rest = { ...table, groups: table.groups.filter((group) => group.id !== gone) };
  return changed(rest, into, (group) => ({ ...group, shades: [...group.shades, ...left.shades], count: group.count + left.count }));
}

// Where a list in rising order steps furthest: the place after the step, and the step.
function widestStep(values: number[]): { at: number; step: number } {
  let best = { at: 1, step: -1 };
  for (let at = 1; at < values.length; at++) {
    if (values[at] - values[at - 1] > best.step) best = { at, step: values[at] - values[at - 1] };
  }
  return best;
}

// recolour.py HUE_GAP: hues further apart than this are not one run.
const HUE_GAP = 12;

// The shades in two by hue, when they are coloured and their hues have a gap; else null.
function halvesByHue(shades: Shade[]): Shade[][] | null {
  const hued = shades.map((shade) => ({ shade, lch: lchOf(shade.colour) }));
  if (hued.some((each) => each.lch[1] < NEUTRAL_CHROMA)) return null;
  hued.sort((a, b) => a.lch[2] - b.lch[2]);
  const hues = hued.map((each) => each.lch[2]);
  // Round the circle: start after the widest gap, so no half is cut by where 0 degrees is.
  const round = widestStep([...hues, hues[0] + 360]);
  const turned = [...hued.slice(round.at % hued.length), ...hued.slice(0, round.at % hued.length)];
  const along = turned.map((each) => (each.lch[2] - turned[0].lch[2] + 360) % 360);
  const cut = widestStep(along);
  if (cut.step < HUE_GAP) return null;
  return [turned.slice(0, cut.at).map((each) => each.shade), turned.slice(cut.at).map((each) => each.shade)];
}

// The shades in two where their lightness steps furthest (they come dark to light).
function halvesByLightness(shades: Shade[]): Shade[][] {
  const cut = widestStep(shades.map((shade) => lchOf(shade.colour)[0]));
  return [shades.slice(0, cut.at), shades.slice(cut.at)];
}

function freeId(table: Table): string {
  const taken = new Set(table.groups.map((group) => group.id));
  let place = 1;
  while (taken.has(`g${place}`)) place++;
  return `g${place}`;
}

export const canSplit = (group: Group): boolean => group.shades.length > 1;

// A group in two: by hue when its shades have a gap in hue, else where its lightness steps
// furthest. The first half keeps the id, the name and the lock; the other is a new group after it.
export function split(table: Table, id: string): Table {
  const group = table.groups.find((each) => each.id === id);
  if (!group || !canSplit(group)) return table;
  const [kept, cut] = halvesByHue(group.shades) || halvesByLightness(group.shades);
  const other: Group = { id: freeId(table), tone: group.tone, colour: cut[0].colour, count: counted(cut), shades: cut };
  const groups = table.groups.flatMap((each) => (each.id === id ? [{ ...each, shades: kept, count: counted(kept) }, other] : [each]));
  return { ...table, groups };
}
