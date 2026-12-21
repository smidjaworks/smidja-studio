// The build stages' keys and knobs, declared in one light module (keymap.js, knobs.js) so that
// settings lists them before a stage was ever opened: the app loads this at start, while a
// stage's own module loads the first time it is shown (stages/build/build_host.tsx). Each stage
// imports it too, so a stage served on its own still has its keys.
//
// Edit's tools' shortcuts are the `edit.tools` scope, in the rail's order; a tool's own keys
// while it is in hand (the pencil's [ ] sizes, the arrows nudging a selection or a mark, the
// anchors' Enter, Backspace, Delete and ctrl+D, in tools/*.js onKey) are listed there as fixed.

import { defineKeys } from "../../lib/keymap.js";
import { defineKnobs } from "../../lib/knobs.js";
import { UNDO_ACTIONS } from "../../lib/history.js";
import { w } from "../../lib/i18n.js";

defineKeys("pick", {
  move: { keys: ["arrowleft", "arrowright", "arrowup", "arrowdown"], label: w("move"), fixed: true },
  pick: { keys: ["space", "enter"], label: w("pick the frame"), fixed: true },
  enlarge: { keys: ["l"], label: w("enlarge") },
  pickAll: { keys: ["ctrl+a"], label: w("pick every frame shown") },
  close: { keys: ["escape"], label: w("close the enlarged frame"), fixed: true },
  ...UNDO_ACTIONS,
});

defineKeys("edit", {
  undo: { keys: ["ctrl+z"], label: w("undo") },
  redo: { keys: ["ctrl+shift+z", "ctrl+y"], label: w("redo"), hint: false },
  checkAll: { keys: ["ctrl+a"], label: w("check every frame") },
  cancel: { keys: ["escape"], label: w("cancel the sampler, leave compare, clear the selection"), fixed: true },
  pan: { keys: ["space"], label: w("pan"), fixed: true },
  altMode: { keys: ["alt"], label: w("the tool's alt mode"), fixed: true },
  erase: { keys: ["delete", "backspace"], label: w("erase the selection") },
  deselect: { keys: ["ctrl+d"], label: w("clear the selection") },
  invert: { keys: ["ctrl+shift+i"], label: w("invert the selection") },
  layerBelow: { keys: ["alt+["], label: w("paint on the layer below") },
  layerAbove: { keys: ["alt+]"], label: w("paint on the layer above") },
  newLayer: { keys: ["shift+n"], label: w("new paint layer above") },
  duplicateLayer: { keys: ["ctrl+j"], label: w("duplicate the layer") },
  mergeDown: { keys: ["ctrl+e"], label: w("merge the layer down") },
  toggleLayer: { keys: ["/"], label: w("hide or show the layer") },
  renameLayer: { keys: ["f2"], label: w("rename the layer") },
  brushSmaller: { keys: ["["], label: w("brush smaller") },
  brushBigger: { keys: ["]"], label: w("brush bigger") },
  zoomIn: { keys: ["+", "="], label: w("zoom in") },
  zoomOut: { keys: ["-"], label: w("zoom out") },
  fit: { keys: ["0"], label: w("fit") },
  actualSize: { keys: ["1"], label: w("real size") },
  pixelGrid: { keys: ["#"], label: w("pixel grid") },
  showOriginal: { keys: ["o"], label: w("the frame without the recolour, while held") },
  // P is the pencil: the background preview takes shift+P.
  bgPreview: { keys: ["shift+p"], label: w("preview what the background removal takes") },
  // Space pans: the frames play on K, as in a video editor.
  playFrames: { keys: ["k"], label: w("play or pause the frames") },
  // With any tool in hand (transforming.js byKey): Aseprite's shift+H and shift+V, since H is the hand.
  flipAcross: { keys: ["shift+h"], label: w("flip across") },
  flipDown: { keys: ["shift+v"], label: w("flip down") },
  turnLeft: { keys: ["ctrl+["], label: w("turn left 90°") },
  turnRight: { keys: ["ctrl+]"], label: w("turn right 90°") },
  prevFrame: { keys: ["arrowleft"], label: w("previous frame"), fixed: true },
  nextFrame: { keys: ["arrowright"], label: w("next frame"), fixed: true },
});

defineKeys("edit.tools", {
  "tool.hand": { keys: ["h"], label: w("hand") },
  "tool.restore": { keys: ["b"], label: w("restore brush") },
  "tool.eraser": { keys: ["e"], label: w("eraser") },
  "tool.colour": { keys: ["c"], label: w("colour brush") },
  "tool.wand": { keys: ["w"], label: w("magic wand") },
  "tool.lasso": { keys: ["l"], label: w("lasso") },
  "tool.pencil": { keys: ["p"], label: w("pencil") },
  "tool.picker": { keys: ["i"], label: w("picker") },
  "tool.anchors": { keys: ["a"], label: w("anchors") },
  "tool.transform": { keys: ["t"], label: w("transform") },
  pencilSize: { keys: ["[", "]"], label: w("pencil: the next size"), fixed: true, hint: false },
  nudge: { keys: ["arrowleft", "arrowright", "arrowup", "arrowdown"], label: w("nudge the selection or a mark (shift: 8 px)"), fixed: true, hint: false },
  anchorDraft: { keys: ["enter", "backspace", "escape"], label: w("anchors: close the shape, drop a corner, drop the draft; transform: apply the turn, drop it"), fixed: true, hint: false },
  anchorDelete: { keys: ["delete"], label: w("anchors: remove the mark"), fixed: true, hint: false },
  anchorCopy: { keys: ["ctrl+d"], label: w("anchors: copy the previous frame's marks"), fixed: true, hint: false },
});

// Heard while the filmstrip has the focus, before the editor's own (where Delete erases).
defineKeys("edit.filmstrip", {
  removeFrames: { keys: ["delete"], label: w("remove the frame, or the checked frames…"), when: w("the filmstrip has the focus") },
});

defineKeys("compose", {
  hold: { keys: ["h"], label: w("hold the frame twice as long") },
  release: { keys: ["shift+h"], label: w("let the frame play as the base does") },
  nudge: { keys: ["arrowleft", "arrowright", "arrowup", "arrowdown"], label: w("nudge the layer (shift: 5 px)"), fixed: true },
  clearKey: { keys: ["delete"], label: w("let the layer follow the hand again") },
  copyPrevious: { keys: ["ctrl+d"], label: w("copy the previous frame's placement") },
  renameLayer: { keys: ["f2"], label: w("rename the layer") },
  duplicateLayer: { keys: ["ctrl+j"], label: w("duplicate the layer") },
  // shift+] as the keyboard names it.
  toFront: { keys: ["}"], label: w("bring the layer to the front") },
  play: { keys: ["space"], label: w("play or pause") },
  ...UNDO_ACTIONS,
});

defineKeys("animate", {
  play: { keys: ["space"], label: w("play or pause") },
  hold: { keys: ["h"], label: w("hold the position twice as long") },
  release: { keys: ["shift+h"], label: w("let the position play as the timing says") },
  letGo: { keys: ["escape"], label: w("let go of the frames picked or the run chosen"), fixed: true },
  ...UNDO_ACTIONS,
});

defineKnobs("edit", {
  zoom_step: { default: 1.5, label: w("zoom step"), hint: w("what + and - zoom by"), kind: "number", min: 1.1, max: 3, step: 0.1, unit: "×" },
  brush_step: { default: 10, label: w("brush size step"), hint: w("what [ and ] change the size by"), kind: "number", min: 1, max: 100, step: 1, unit: "%" },
  nudge_shift: { default: 8, label: w("nudge with shift"), hint: w("the arrows move a selection or a mark this far with shift held"), kind: "number", min: 2, max: 64, step: 1, unit: "px" },
});

defineKnobs("compose", {
  nudge_shift: { default: 5, label: w("nudge with shift"), hint: w("the arrows move the layer this far with shift held"), kind: "number", min: 2, max: 64, step: 1, unit: "px" },
});
