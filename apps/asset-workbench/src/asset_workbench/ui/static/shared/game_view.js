// @ts-check
"use strict";

// How the game is seen (game › about, kept in its catalog as `game.view`): side view, top-down or
// isometric. It says which direction counts fit a character, and how the sides page lays one out.

/** @typedef {"side" | "top_down" | "isometric"} View */
/** @typedef {"floor" | "square" | "diamond"} Layout */

/** @type {Record<View, number[]>} */
const COUNTS = { side: [1, 2], top_down: [1, 4, 8], isometric: [1, 4, 8] };

/**
 * The direction counts a character of this game is offered; `current` stays one, so a character
 * made before the view was set keeps its own.
 * @param {View | null | undefined} view
 * @param {number} [current]
 * @returns {number[]}
 */
export function countsFor(view, current) {
  const fit = view ? COUNTS[view] : [1, 2, 4, 8];
  return current && !fit.includes(current) ? [...fit, current].sort((a, b) => a - b) : fit;
}

/**
 * How the sides page lays out a character's directions: one floor (left and right), a square seen
 * from above, or an isometric diamond. With no view set, the count says it: two is a side view.
 * @param {View | null | undefined} view
 * @param {number} count
 * @returns {Layout}
 */
export function layoutOf(view, count) {
  if (count <= 2) return "floor";
  if (view === "isometric") return "diamond";
  return "square";
}
