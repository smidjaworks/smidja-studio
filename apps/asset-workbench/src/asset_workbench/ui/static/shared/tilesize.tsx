// How big a grid's tiles are drawn: S, M or L, remembered per place (the gallery, the
// library). The size is only a class on an element around the grids (`tiles-s` ...), which
// style.css turns into the column width; at S a tile is its picture alone. `-` and `=` step
// it from the keyboard: the grid's keymap scope declares `TILE_SIZE_ACTIONS` and its cursor
// takes `tileSizeActions` among its handlers.

import type { JSX } from "preact";
import { usePref } from "../lib/prefs.js";
import type { PrefScope } from "../lib/prefs.js";
import { Segmented } from "../ui/toggles.js";
import { clamp } from "../lib/format.js";
import { t } from "../lib/i18n.js";

export type TileSizeName = "s" | "m" | "l";

const SIZES: [TileSizeName, string][] = [["s", "S"], ["m", "M"], ["l", "L"]];
const ORDER: string[] = SIZES.map(([id]) => id);

export const TILE_SIZE_ACTIONS = {
  tileSmaller: { keys: ["-"], label: t("smaller tiles") },
  tileBigger: { keys: ["=", "+"], label: t("bigger tiles") },
};

// [size, setSize]; `scope` as usePref takes it ("global" for a place outside a project).
export function useTileSize(place: string, scope?: PrefScope) {
  return usePref<TileSizeName>(`${place}.tiles`, "m", { valid: (size) => ORDER.includes(size as string), scope });
}

export const tileClass = (size: string): string => `tiles-${size}`;

// The handlers of TILE_SIZE_ACTIONS, for a grid cursor's `on`.
export function tileSizeActions(size: TileSizeName, setSize: (size: TileSizeName) => void) {
  const step = (by: number) => (event: KeyboardEvent) => {
    event.preventDefault();
    setSize(ORDER[clamp(ORDER.indexOf(size) + by, 0, ORDER.length - 1)] as TileSizeName);
  };
  return { tileSmaller: step(-1), tileBigger: step(1) };
}

type TileSizeProps = { value: TileSizeName; onChange: (size: TileSizeName) => void };

export function TileSize({ value, onChange }: TileSizeProps): JSX.Element {
  return <Segmented label={t("tile size")} value={value} onChange={onChange} options={SIZES} className="tile-size" />;
}
