// The eight sides a character is seen from, and how an edit pipeline is asked for each: rotate's
// directions (gallery and catalog) and the catalog's missing directions, which name them in its
// own words (up is the back, down the front), share them so the two never ask differently.

import { modelPrompt } from "../lib/model_prompts.js";
import { tc } from "../lib/i18n.js";

export type Side = "front" | "front_right" | "right" | "back_right" | "back" | "back_left" | "left" | "front_left";

// `label` is the English a job's name and tags keep; `text` the word the page draws.
export type SideInfo = { id: Side; label: string; text: string; catalog: string };

// In turnaround order: from the front, turning to the right.
export const SIDES: ReadonlyArray<SideInfo> = [
  { id: "front", label: "front", text: tc("side", "front"), catalog: "down" },
  { id: "front_right", label: "front-right", text: tc("side", "front-right"), catalog: "down_right" },
  { id: "right", label: "right", text: tc("side", "right"), catalog: "right" },
  { id: "back_right", label: "back-right", text: tc("side", "back-right"), catalog: "up_right" },
  { id: "back", label: "back", text: tc("side", "back"), catalog: "up" },
  { id: "back_left", label: "back-left", text: tc("side", "back-left"), catalog: "up_left" },
  { id: "left", label: "left", text: tc("side", "left"), catalog: "left" },
  { id: "front_left", label: "front-left", text: tc("side", "front-left"), catalog: "down_left" },
];

// How each side is seen, in the words an edit pipeline reads (model prompts view.*).
const VIEW: Record<Side, string> = {
  front: "view.front",
  front_right: "view.front_right",
  right: "view.right",
  back_right: "view.back_right",
  back: "view.back",
  back_left: "view.back_left",
  left: "view.left",
  front_left: "view.front_left",
};

// `id` is a side, or a catalog direction (up, down_left, ...).
export const sideOf = (id: string): SideInfo | undefined => SIDES.find((side) => side.id === id || side.catalog === id);

// How the character is seen from a side (or a catalog direction): "seen from behind".
export const viewOf = (id: string): string => {
  const side = sideOf(id);
  return side ? modelPrompt(VIEW[side.id]) : "";
};

// The instruction for one view (view.instruction): `view` is viewOf's phrase or one written by
// hand; `keep` says what stays as it was besides the pose and the outfit (view.keep when left
// out); `camera` how the game is seen (cameraOf).
export const viewText = (view: string, keep = modelPrompt("view.keep"), camera = ""): string =>
  modelPrompt("view.instruction", { view, keep, camera: camera ? ", " + camera : "" });

// What a clip's motion is drafted from: the picture's name, how it is seen and the game's camera.
export const stillText = (name: string, view: string, camera: string): string =>
  modelPrompt("rotate.still", { name, view, camera: camera ? ", " + camera : "" });
