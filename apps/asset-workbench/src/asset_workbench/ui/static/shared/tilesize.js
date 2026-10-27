"use strict";

// How big a grid's tiles are drawn: S, M or L, remembered per place (the gallery, the
// library). The size is only a class on an element around the grids (`tiles-s` ...), which
// style.css turns into the column width; at S a tile is its picture alone. `-` and `=` step
// it from the keyboard: the grid's keymap scope declares `TILE_SIZE_ACTIONS` and its cursor
// takes `tileSizeActions` among its handlers.

import { html } from "../lib/html.js";
import { usePref } from "../lib/prefs.js";
import { Segmented } from "../ui/components.js";
import { clamp } from "../lib/format.js";

const SIZES = [["s", "S"], ["m", "M"], ["l", "L"]];
const ORDER = SIZES.map(([id]) => id);

export const TILE_SIZE_ACTIONS = {
  tileSmaller: { keys: ["-"], label: "smaller tiles" },
  tileBigger: { keys: ["=", "+"], label: "bigger tiles" },
};

// [size, setSize]; `scope` as usePref takes it ("global" for a place outside a project).
export function useTileSize(place, scope) {
  return usePref(`${place}.tiles`, "m", { valid: (s) => ORDER.includes(s), scope });
}

export const tileClass = (size) => `tiles-${size}`;

// The handlers of TILE_SIZE_ACTIONS, for a grid cursor's `on`.
export function tileSizeActions(size, setSize) {
  const step = (by) => (event) => {
    event.preventDefault();
    setSize(ORDER[clamp(ORDER.indexOf(size) + by, 0, ORDER.length - 1)]);
  };
  return { tileSmaller: step(-1), tileBigger: step(1) };
}

export function TileSize({ value, onChange }) {
  return html`<${Segmented} label="tile size" value=${value} onChange=${onChange} options=${SIZES} className="tile-size" />`;
}
