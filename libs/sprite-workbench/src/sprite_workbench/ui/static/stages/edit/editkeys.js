"use strict";

// The editor's keys: the tool in hand first (its onKey), then the editor's own (the `edit` scope
// of the keymap, keymap.js: undo, the selection, the layers, zoom, frames) and the tools'
// shortcuts (the `edit.tools` scope, one action per tool, its default the tool's `key`). A few of
// the editor's go before the tool: undo and redo, Escape for the sampler or compare, the held
// space, alt and the layer stepping. The tool's own keys ([ ] for the pencil's sizes, the arrows
// nudging a selection or a mark, the anchors' Enter, Backspace, Delete and ctrl+D) stay the
// tool's, listed in the tools scope as fixed. useKeys binds the handler once; what it reads is
// fresh through `live`.

import { TOOLS, toolById } from "./tools/index.js";
import { useKeys } from "../../keys.js";
import { actionOf, chordOf, defineKeys, handle } from "../../keymap.js";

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
  prevFrame: { keys: ["arrowleft"], label: "previous frame", fixed: true },
  nextFrame: { keys: ["arrowright"], label: "next frame", fixed: true },
});
defineKeys("edit.tools", {
  ...Object.fromEntries(TOOLS.map((t) => [`tool.${t.id}`, { keys: [t.key], label: t.label }])),
  pencilSize: { keys: ["[", "]"], label: "pencil: the next size", fixed: true, hint: false },
  nudge: { keys: ["arrowleft", "arrowright", "arrowup", "arrowdown"], label: "nudge the selection or a mark (shift: 8 px)", fixed: true, hint: false },
  anchorDraft: { keys: ["enter", "backspace", "escape"], label: "anchors: close the shape, drop a corner, drop the draft", fixed: true, hint: false },
  anchorDelete: { keys: ["delete"], label: "anchors: delete the mark", fixed: true, hint: false },
  anchorCopy: { keys: ["ctrl+d"], label: "anchors: copy the previous frame's marks", fixed: true, hint: false },
});

// The editor's actions heard before the tool in hand.
const FIRST = new Set(["undo", "redo", "checkAll", "cancel", "pan", "layerBelow", "layerAbove"]);

export function makeKeys(env) {
  const { actualSize, checkAll, ctxRef, dropSelection, fit, invertSelection, layering, live, onSelection, redo, renameActive, sample, sampler, setAltHeld, setComparing, setSettings, setSpaceHeld, step, stepFrame, store, undo, zoomBy } = env;

  const selectionHere = () => {
    const f = store.frames.get(live.current.active);
    return !!(f && f.selection);
  };

  const tookKey = (event, key) => {
    const own = toolById(live.current.settings.tool).onKey;
    return !!own && own(ctxRef.current, event, key);
  };

  const sizeBy = (sign) => {
    const s = live.current.settings;
    const by = Math.max(1, Math.round(s.size / 10));
    setSettings({ size: Math.max(1, Math.min(200, s.size + sign * by)) });
  };
  const taking = (fn) => (event) => { event.preventDefault(); fn(); };

  const own = handle("edit", {
    undo: taking(undo),
    redo: taking(redo),
    checkAll: taking(checkAll),
    cancel: (event, key) => {
      if (sampler.current) { sampler.current.cancel(); sample(null); }
      else if (live.current.comparing) setComparing(false);
      else if (tookKey(event, key)) { /* the tool's: a draft dropped */ }
      else if (selectionHere()) { event.preventDefault(); dropSelection(); }
      else return false;
      return true;
    },
    pan: taking(() => setSpaceHeld(true)),
    erase: (event) => { if (!selectionHere()) return false; event.preventDefault(); onSelection("erase"); return true; },
    deselect: (event) => { if (!selectionHere()) return false; event.preventDefault(); dropSelection(); return true; },
    invert: taking(invertSelection),
    layerBelow: taking(() => layering.stepActive(-1)),
    layerAbove: taking(() => layering.stepActive(1)),
    newLayer: () => layering.add("pixels"),
    duplicateLayer: taking(() => layering.duplicate(store.layout.active)),
    mergeDown: taking(() => layering.mergeDown(store.layout.active)),
    toggleLayer: taking(() => layering.toggle(store.layout.active)),
    renameLayer: taking(renameActive),
    brushSmaller: () => sizeBy(-1),
    brushBigger: () => sizeBy(1),
    zoomIn: () => zoomBy(1.5),
    zoomOut: () => zoomBy(1 / 1.5),
    fit: () => fit(store.frames.get(live.current.active)),
    actualSize: () => actualSize(store.frames.get(live.current.active)),
    pixelGrid: () => setSettings({ pixelGrid: !live.current.settings.pixelGrid }),
    prevFrame: () => stepFrame(-1),
    nextFrame: () => stepFrame(1),
  });
  const tools = handle("edit.tools", Object.fromEntries(TOOLS.map((t) => [`tool.${t.id}`, () => setSettings({ tool: t.id })])));

  // The page's keys are one layer (keys.js): a dialog over the page, or the viewer, takes them
  // first; a key typed into a field is the field's.
  useKeys((event, key) => {
    if (key === "alt") { event.preventDefault(); setAltHeld(true); return true; }
    if (FIRST.has(actionOf("edit", chordOf(event)))) return own(event, key);
    if (tookKey(event, key)) return true;
    return own(event, key) || tools(event, key);
  }, {
    onUp: (event, key) => {
      if (key === " ") setSpaceHeld(false);
      if (key === "alt") setAltHeld(false);
    },
  });

  return { selectionHere, tookKey };
}
