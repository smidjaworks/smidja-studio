// How the game is seen (game › about, kept in its catalog as `game.view`): side view, top-down or
// isometric. It says which direction counts fit a character, how the sides page lays one out, and
// what camera rotate asks an edit pipeline for.

import { useAnswer } from "../lib/hooks.js";
import * as api from "../lib/api.js";

export type View = "side" | "top_down" | "isometric";
export type Layout = "floor" | "square" | "diamond";

// The camera a picture of the game is drawn from, for an edit pipeline's instruction (rotate,
// the catalog's missing directions). Nothing set says nothing.
const CAMERA: Record<View, string> = {
  side: "in a flat side view, the camera level with the character",
  top_down: "in a top-down view, the camera high above looking down",
  isometric: "in an isometric view, the camera above at a 30 degree angle",
};

export const cameraOf = (view: View | null | undefined): string => (view ? CAMERA[view] : "");

// The open game's view, read from its catalog: undefined until it is known, then a View or null.
export function useGameView(): View | null | undefined {
  const [catalog] = useAnswer(() => api.catalog.read(), []);
  return catalog ? (catalog.game.view as View | null) : undefined;
}

const COUNTS: Record<View, number[]> = { side: [1, 2], top_down: [1, 4, 8], isometric: [1, 4, 8] };

// The direction counts a character of this game is offered; `current` stays one, so a character
// made before the view was set keeps its own.
export function countsFor(view: View | null | undefined, current?: number): number[] {
  const fit = view ? COUNTS[view] : [1, 2, 4, 8];
  return current && !fit.includes(current) ? [...fit, current].sort((a, b) => a - b) : fit;
}

// How the sides page lays out a character's directions: one floor (left and right), a square seen
// from above, or an isometric diamond. With no view set, the count says it: two is a side view.
export function layoutOf(view: View | null | undefined, count: number): Layout {
  if (count <= 2) return "floor";
  if (view === "isometric") return "diamond";
  return "square";
}
