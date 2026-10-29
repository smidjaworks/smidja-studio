// @ts-check
"use strict";

// The eight sides a character is seen from, and how an edit pipeline is asked for each: rotate's
// directions (gallery and catalog) and the catalog's missing directions, which name them in its
// own words (up is the back, down the front), share them so the two never ask differently.

/** @typedef {"front" | "front_right" | "right" | "back_right" | "back" | "back_left" | "left" | "front_left"} Side */

// In turnaround order: from the front, turning to the right.
/** @type {ReadonlyArray<{id: Side, label: string, catalog: string}>} */
export const SIDES = [
  { id: "front", label: "front", catalog: "down" },
  { id: "front_right", label: "front-right", catalog: "down_right" },
  { id: "right", label: "right", catalog: "right" },
  { id: "back_right", label: "back-right", catalog: "up_right" },
  { id: "back", label: "back", catalog: "up" },
  { id: "back_left", label: "back-left", catalog: "up_left" },
  { id: "left", label: "left", catalog: "left" },
  { id: "front_left", label: "front-left", catalog: "down_left" },
];

/** @type {Record<Side, string>} */
const VIEW = {
  front: "seen from the front",
  front_right: "in a three-quarter view from the front, turned to face right",
  right: "seen from the side, facing right",
  back_right: "in a three-quarter view from behind, turned to face right",
  back: "seen from behind",
  back_left: "in a three-quarter view from behind, turned to face left",
  left: "seen from the side, facing left",
  front_left: "in a three-quarter view from the front, turned to face left",
};

/** @param {string} id a side, or a catalog direction (up, down_left, ...) */
export const sideOf = (id) => SIDES.find((s) => s.id === id || s.catalog === id);

/** How the character is seen from a side (or a catalog direction): "seen from behind".
 * @param {string} id */
export const viewOf = (id) => {
  const side = sideOf(id);
  return side ? VIEW[side.id] : "";
};

/** The instruction for one view: `view` is viewOf's phrase or one written by hand; `keep` says what
 * stays as it was besides the pose and the outfit; `camera` how the game is seen (cameraOf).
 * @param {string} view
 * @param {string} [keep]
 * @param {string} [camera] */
export const viewText = (view, keep = "colours and proportions", camera = "") =>
  `the same character ${view}${camera ? ", " + camera : ""}, same pose, same outfit, ${keep}, plain white background`;
