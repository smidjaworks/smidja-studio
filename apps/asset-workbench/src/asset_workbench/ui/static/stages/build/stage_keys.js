"use strict";

// The build stages' keys and knobs, declared in one light module (keymap.js, knobs.js) so that
// settings lists them before a stage was ever opened: the app loads this at start, while a
// stage's own module loads the first time it is shown (stages/build/build.js). Each stage
// imports it too, so a stage served on its own still has its keys.
//
// Edit's tools' shortcuts are the `edit.tools` scope, in the rail's order; a tool's own keys
// while it is in hand (the pencil's [ ] sizes, the arrows nudging a selection or a mark, the
// anchors' Enter, Backspace, Delete and ctrl+D, in tools/*.js onKey) are listed there as fixed.

import { defineKeys } from "../../lib/keymap.js";
import { defineKnobs } from "../../lib/knobs.js";
import { UNDO_ACTIONS } from "../../lib/history.js";

defineKeys("pick", {
  move: { keys: ["arrowleft", "arrowright", "arrowup", "arrowdown"], label: "move", fixed: true },
  pick: { keys: ["space", "enter"], label: "pick the frame", fixed: true },
  enlarge: { keys: ["l"], label: "enlarge" },
  close: { keys: ["escape"], label: "close the enlarged frame", fixed: true },
  ...UNDO_ACTIONS,
});

defineKeys("edit", {
  undo: { keys: ["ctrl+z"], label: "undo" },
  redo: { keys: ["ctrl+shift+z", "ctrl+y"], label: "redo", hint: false },
  checkAll: { keys: ["ctrl+a"], label: "check every frame" },
  cancel: { keys: ["escape"], label: "cancel the sampler, leave compare, deselect", fixed: true },
  pan: { keys: ["space"], label: "pan", fixed: true },
  altMode: { keys: ["alt"], label: "the tool's alt mode", fixed: true },
  erase: { keys: ["delete", "backspace"], label: "erase the selection" },
  deselect: { keys: ["ctrl+d"], label: "deselect" },
  invert: { keys: ["ctrl+shift+i"], label: "invert the selection" },
  layerBelow: { keys: ["alt+["], label: "paint on the layer below" },
  layerAbove: { keys: ["alt+]"], label: "paint on the layer above" },
  newLayer: { keys: ["shift+n"], label: "new paint layer above" },
  duplicateLayer: { keys: ["ctrl+j"], label: "duplicate the layer" },
  mergeDown: { keys: ["ctrl+e"], label: "merge the layer down" },
  toggleLayer: { keys: ["/"], label: "hide or show the layer" },
  renameLayer: { keys: ["f2"], label: "rename the layer" },
  brushSmaller: { keys: ["["], label: "brush smaller" },
  brushBigger: { keys: ["]"], label: "brush bigger" },
  zoomIn: { keys: ["+", "="], label: "zoom in" },
  zoomOut: { keys: ["-"], label: "zoom out" },
  fit: { keys: ["0"], label: "fit" },
  actualSize: { keys: ["1"], label: "real size" },
  pixelGrid: { keys: ["#"], label: "pixel grid" },
  // With any tool in hand (transforming.js byKey): Aseprite's shift+H and shift+V, since H is the hand.
  flipAcross: { keys: ["shift+h"], label: "flip across" },
  flipDown: { keys: ["shift+v"], label: "flip down" },
  turnLeft: { keys: ["ctrl+["], label: "turn left 90°" },
  turnRight: { keys: ["ctrl+]"], label: "turn right 90°" },
  prevFrame: { keys: ["arrowleft"], label: "previous frame", fixed: true },
  nextFrame: { keys: ["arrowright"], label: "next frame", fixed: true },
});

defineKeys("edit.tools", {
  "tool.hand": { keys: ["h"], label: "hand" },
  "tool.restore": { keys: ["b"], label: "restore brush" },
  "tool.eraser": { keys: ["e"], label: "eraser" },
  "tool.colour": { keys: ["c"], label: "colour brush" },
  "tool.wand": { keys: ["w"], label: "magic wand" },
  "tool.lasso": { keys: ["l"], label: "lasso" },
  "tool.pencil": { keys: ["p"], label: "pencil" },
  "tool.picker": { keys: ["i"], label: "picker" },
  "tool.anchors": { keys: ["a"], label: "anchors" },
  "tool.transform": { keys: ["t"], label: "transform" },
  pencilSize: { keys: ["[", "]"], label: "pencil: the next size", fixed: true, hint: false },
  nudge: { keys: ["arrowleft", "arrowright", "arrowup", "arrowdown"], label: "nudge the selection or a mark (shift: 8 px)", fixed: true, hint: false },
  anchorDraft: { keys: ["enter", "backspace", "escape"], label: "anchors: close the shape, drop a corner, drop the draft; transform: apply the turn, drop it", fixed: true, hint: false },
  anchorDelete: { keys: ["delete"], label: "anchors: delete the mark", fixed: true, hint: false },
  anchorCopy: { keys: ["ctrl+d"], label: "anchors: copy the previous frame's marks", fixed: true, hint: false },
});

defineKeys("compose", {
  hold: { keys: ["h"], label: "hold the frame twice as long" },
  release: { keys: ["shift+h"], label: "let the frame play as the base does" },
  nudge: { keys: ["arrowleft", "arrowright", "arrowup", "arrowdown"], label: "nudge the layer (shift: 5 px)", fixed: true },
  clearKey: { keys: ["delete"], label: "let the layer follow the hand again" },
  copyPrevious: { keys: ["ctrl+d"], label: "copy the previous frame's placement" },
  renameLayer: { keys: ["f2"], label: "rename the layer" },
  duplicateLayer: { keys: ["ctrl+j"], label: "duplicate the layer" },
  // shift+] as the keyboard names it.
  toFront: { keys: ["}"], label: "bring the layer to the front" },
  play: { keys: ["space"], label: "play or pause" },
  ...UNDO_ACTIONS,
});

defineKeys("animate", {
  play: { keys: ["space"], label: "play or pause" },
  letGo: { keys: ["escape"], label: "let go of the frames picked or the run chosen", fixed: true },
  ...UNDO_ACTIONS,
});

defineKnobs("edit", {
  zoom_step: { default: 1.5, label: "zoom step", hint: "what + and - zoom by", kind: "number", min: 1.1, max: 3, step: 0.1, unit: "×" },
  brush_step: { default: 10, label: "brush size step", hint: "what [ and ] change the size by", kind: "number", min: 1, max: 100, step: 1, unit: "%" },
  nudge_shift: { default: 8, label: "nudge with shift", hint: "the arrows move a selection or a mark this far with shift held", kind: "number", min: 2, max: 64, step: 1, unit: "px" },
});

defineKnobs("compose", {
  nudge_shift: { default: 5, label: "nudge with shift", hint: "the arrows move the layer this far with shift held", kind: "number", min: 2, max: 64, step: 1, unit: "px" },
});
