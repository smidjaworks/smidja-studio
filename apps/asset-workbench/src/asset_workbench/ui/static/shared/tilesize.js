"use strict";

// How big a grid's tiles are drawn: S, M or L, remembered per place (the gallery, the
// library). The size is only a class on an element around the grids (`tiles-s` ...), which
// style.css turns into the column width; at S a tile is its picture alone. `-` and `=` step
// it from the keyboard, through `tileSizeKey` in the page's grid keys.

import { html } from "../lib/html.js";
import { usePref } from "../lib/prefs.js";
import { Segmented } from "../ui/components.js";
import { clamp } from "../lib/format.js";

const SIZES = [["s", "S"], ["m", "M"], ["l", "L"]];
const ORDER = SIZES.map(([id]) => id);

export const TILE_SIZE_KEYS = ["- =", "tile size"];

// [size, setSize]; `scope` as usePref takes it ("global" for a place outside a project).
export function useTileSize(place, scope) {
  return usePref(`${place}.tiles`, "m", { valid: (s) => ORDER.includes(s), scope });
}

export const tileClass = (size) => `tiles-${size}`;

// For a grid's onKey: steps the size on `-` / `=` (or `+`) and says whether it took the key.
export function tileSizeKey(event, size, setSize) {
  const step = { "-": -1, "=": 1, "+": 1 }[event.key];
  if (step === undefined) return false;
  event.preventDefault();
  setSize(ORDER[clamp(ORDER.indexOf(size) + step, 0, ORDER.length - 1)]);
  return true;
}

export function TileSize({ value, onChange }) {
  return html`<${Segmented} label="tile size" value=${value} onChange=${onChange} options=${SIZES} className="tile-size" />`;
}
