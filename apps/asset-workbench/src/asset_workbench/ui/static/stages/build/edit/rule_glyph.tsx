// A selection rule's picture, for its tile in the selection tab (as background's method tiles show
// the frame keyed): a small pixel sprite with the pixels the rule takes lit, worked out by
// select.ts's own `distances` at a width of 1, so the picture is the rule. The sprite has a pale
// fringe on two edges, which only mismatch takes.

import type { JSX } from "preact";
import { distances } from "./select.js";

// "#" the sprite, "o" its fringe (edge pixels unlike the ones further in), "." see-through.
const SPRITE = [
  "..........",
  "...oo##...",
  "..o#####..",
  "..######..",
  ".#######o.",
  ".#######o.",
  "..######..",
  "..##..##..",
  "..##..##..",
  "..........",
];
const SIZE = SPRITE.length;
const CELLS = SPRITE.join("");
const OPAQUE = Array.from(CELLS, (c) => (c === "." ? 0 : 1));

// The cells each rule takes, at a width of 1.
function takenBy(mode: string): boolean[] {
  if (mode === "mismatch") return Array.from(CELLS, (c) => c === "o");
  const isOutside = mode === "outside";
  const inside = isOutside ? OPAQUE.map((v) => 1 - v) : OPAQUE;
  return Array.from(distances(SIZE, SIZE, inside, !isOutside), (d) => d === 1);
}

const TAKEN: Record<string, boolean[]> = Object.fromEntries(["band", "mismatch", "outside"].map((mode) => [mode, takenBy(mode)]));

const cellClass = (cell: string, taken: boolean): string => (taken ? "rg-taken" : cell === "o" ? "rg-fringe" : "rg-sprite");

export function RuleGlyph({ mode }: { mode: string }): JSX.Element {
  const taken = TAKEN[mode] || TAKEN.band;
  return (
    <svg class="rule-glyph" viewBox={`0 0 ${SIZE} ${SIZE}`} aria-hidden="true" shape-rendering="crispEdges">
      {Array.from(CELLS, (cell, i) => (cell === "." && !taken[i]
        ? null
        : <rect key={i} x={i % SIZE} y={Math.floor(i / SIZE)} width="1" height="1" class={cellClass(cell, taken[i])} />))}
    </svg>
  );
}
