"use strict";

// The editor's keys: the tool in hand first (its onKey), then the editor's own (the `edit` scope
// of the keymap, keymap.js: undo, the selection, the layers, zoom, frames, the flips and quarter
// turns, which transforming.js runs whatever tool is in hand) and the tools' shortcuts (the
// `edit.tools` scope, one action per tool, its default the tool's `key`). A few of the editor's go
// before the tool: undo and redo, Escape for the sampler or compare, the held space, alt and the
// layer stepping. The tool's own keys ([ ] for the pencil's sizes, the arrows nudging a selection or
// a mark, the anchors' Enter, Backspace, Delete and ctrl+D, the transform's Enter and Escape) stay
// the tool's, listed in the tools scope as fixed. useKeys binds the handler once; what it reads is
// fresh through `live`.

import { TOOLS, toolById } from "./tools/index.js";
import { useKeys } from "../../../lib/keys.js";
import "../stage_keys.js";
import { actionOf, chordOf, handle } from "../../../lib/keymap.js";
import { knob } from "../../../lib/knobs.js";
import { SPECS } from "./model/transform.js";

// The editor's actions heard before the tool in hand.
const FIRST = new Set(["undo", "redo", "checkAll", "cancel", "pan", "layerBelow", "layerAbove"]);

export function makeKeys(env) {
  const { actualSize, checkAll, ctxRef, dropSelection, fit, invertSelection, layering, live, onSelection, redo, renameActive, sample, sampler, setAltHeld, setComparing, setSettings, setSpaceHeld, step, stepFrame, store, transforming, undo, zoomBy } = env;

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
    const by = Math.max(1, Math.round((s.size * knob("edit", "brush_step", 10)) / 100));
    setSettings({ size: Math.max(1, Math.min(200, s.size + sign * by)) });
  };
  const zoomStep = () => knob("edit", "zoom_step", 1.5);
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
    zoomIn: () => zoomBy(zoomStep()),
    zoomOut: () => zoomBy(1 / zoomStep()),
    fit: () => fit(store.frames.get(live.current.active)),
    actualSize: () => actualSize(store.frames.get(live.current.active)),
    pixelGrid: () => setSettings({ pixelGrid: !live.current.settings.pixelGrid }),
    flipAcross: taking(() => transforming.byKey(SPECS.flipX)),
    flipDown: taking(() => transforming.byKey(SPECS.flipY)),
    turnLeft: taking(() => transforming.byKey(SPECS.left)),
    turnRight: taking(() => transforming.byKey(SPECS.right)),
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
