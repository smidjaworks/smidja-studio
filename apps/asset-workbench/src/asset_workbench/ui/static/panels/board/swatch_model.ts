// What a swatch's colours are and how they change, with nothing drawn: a shade of a colour, the
// patch that gives a swatch new colours (and the names at their places), every colour on the
// board, and the + menu's entries and what each does. The sheet they are changed in is
// swatch.tsx; the swatch's entry in KINDS is kinds.tsx.

import type { BoardItem, ItemPatch, PictureItem, SwatchItem } from "./model.js";
import { t } from "../../lib/i18n.js";

export const MAX_COLOURS = 16;
export const FIRST_COLOUR = "#f08a4b";
// A swatch is as wide as its colours.
export const swatchWidth = (count: number): number => Math.max(120, count * 30 + 16);

export type BoardColour = { hex: string; name: string };

// `hex` moved toward white (by > 0) or black (by < 0), by that share of the way.
export function shade(hex: string, by: number): string {
  const n = parseInt(hex.slice(1), 16);
  const to = by > 0 ? 255 : 0;
  const channel = (value: number) => Math.round(value + (to - value) * Math.abs(by)).toString(16).padStart(2, "0");
  return "#" + channel(n >> 16) + channel((n >> 8) & 255) + channel(n & 255);
}

// The patch that gives a swatch these colours and names (a name per colour, "" for none).
export function withColours(item: SwatchItem, colours: ReadonlyArray<string>, names: ReadonlyArray<string>): ItemPatch {
  const kept = colours.slice(0, MAX_COLOURS);
  const named = names.slice(0, kept.length).map((name) => name || "");
  return { colours: kept, names: named.some(Boolean) ? named : undefined, w: Math.max(item.w, swatchWidth(kept.length)) };
}

export const namesOf = (item: SwatchItem): string[] => item.colours.map((_, i) => item.names?.[i] || "");

// Every swatch's colours on the board, each once, with the first name it was given: [{hex, name}].
export function boardColours(items: ReadonlyArray<BoardItem>): BoardColour[] {
  const seen = new Map<string, string>();
  for (const it of items) {
    if (it.kind !== "swatch") continue;
    it.colours.forEach((hex, i) => {
      const name = it.names?.[i] || "";
      if (!seen.has(hex)) seen.set(hex, name);
      else if (name && !seen.get(hex)) seen.set(hex, name);
    });
  }
  return [...seen].map(([hex, name]) => ({ hex, name }));
}

// + on a swatch (D3): its entries, and what each does. `pictures` are the board's; `chosen` the
// colour shades are made from.
export function addItems(item: SwatchItem, pictures: ReadonlyArray<PictureItem>, chosen = item.colours.length - 1): MenuItem[] {
  const isFull = item.colours.length >= MAX_COLOURS;
  return [
    { id: "new", label: t("a new colour…"), disabled: isFull },
    ...(pictures.length
      ? pictures.slice(0, 8).map((p) => ({ id: "picture:" + p.id, label: t("the colours of {name}", { name: p.name || t("a picture") }), disabled: isFull }))
      : [{ id: "", label: t("no picture on the board to take colours from"), disabled: true }]),
    { id: "shades", label: chosen >= 0 ? t("shades of colour {n}", { n: chosen + 1 }) : t("shades of the chosen"),
      desc: t("a darker and a lighter beside it"), disabled: isFull || chosen < 0 },
  ];
}

export type AddToOptions = {
  pictures: ReadonlyArray<PictureItem>;
  coloursOf: (picture: PictureItem) => Promise<string[]>;
  patch: (patch: ItemPatch) => void;
  chosen?: number;
};

// A darker and a lighter of the colour at `chosen`, beside it, each with no name.
function withShades(item: SwatchItem, chosen: number): ItemPatch {
  const colours = item.colours;
  const names = namesOf(item);
  const colour = colours[chosen];
  const next = [...colours.slice(0, chosen), shade(colour, -0.3), colour, shade(colour, 0.3), ...colours.slice(chosen + 1)];
  return withColours(item, next, [...names.slice(0, chosen), "", names[chosen], "", ...names.slice(chosen + 1)]);
}

// Does `id` (an addItems entry) to the swatch; answers the index of a new colour to open, or -1.
// `coloursOf(picture)` answers a picture's colours.
export async function addTo(id: string, item: SwatchItem, { pictures, coloursOf, patch, chosen = item.colours.length - 1 }: AddToOptions): Promise<number> {
  const colours = item.colours;
  const names = namesOf(item);
  if (id === "new") {
    const last = colours[colours.length - 1];
    patch(withColours(item, [...colours, last ? shade(last, 0.25) : FIRST_COLOUR], [...names, ""]));
    return colours.length;
  }
  if (id === "shades" && chosen >= 0) {
    patch(withShades(item, chosen));
    return -1;
  }
  if (id.startsWith("picture:")) {
    const picture = pictures.find((p) => "picture:" + p.id === id);
    if (!picture) return -1;
    const got = (await coloursOf(picture)).filter((colour) => !colours.includes(colour));
    patch(withColours(item, [...colours, ...got], [...names, ...got.map(() => "")]));
  }
  return -1;
}
