// A row of count tiles that filter what is under them (TODO canvas 2026-12-19, jobs page JD/JG):
// each tile a dot in its state's colour, its count and what it counts. A click picks a tile, so
// the list under it shows only that; a click on the tile picked lets it go again (`null`). The
// tiles say how many, whatever is picked; the place says what each one is.

import type { JSX } from "preact";
import { classes } from "../lib/format.js";

// A tile: its id, the count, its words, and its dot's tone (a class on `.stat-dot`).
export type StatTile<T extends string> = { id: T; count: number; label: string; tone: string };

type StatTilesProps<T extends string> = {
  label: string;
  tiles: ReadonlyArray<StatTile<T>>;
  value: T | null;
  onChange: (value: T | null) => void;
  className?: string;
};

export function StatTiles<T extends string>({ label, tiles, value, onChange, className = "" }: StatTilesProps<T>): JSX.Element {
  return (
    <div class={classes("stat-tiles", className)} role="group" aria-label={label}>
      {tiles.map((tile) => {
        const isOn = tile.id === value;
        return (
          <button key={tile.id} type="button" class={isOn ? "on" : ""} aria-pressed={isOn}
            onClick={() => onChange(isOn ? null : tile.id)}>
            <span class={"stat-dot " + tile.tone} aria-hidden="true"></span>
            <b class="mono">{tile.count}</b>
            <span class="stat-label">{tile.label}</span>
          </button>
        );
      })}
    </div>
  );
}
