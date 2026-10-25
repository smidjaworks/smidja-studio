"use strict";

// The editor's keys: the tool in hand first (its onKey), then undo and redo, the selection's keys,
// the layers' (layering.js), stepping frames, zoom, and every tool's shortcut. useKeys binds the handler once; what it reads
// is fresh through `live`.

import { TOOLS, toolById } from "./tools/index.js";
import { useKeys } from "../../keys.js";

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

  // The page's keys are one layer (keys.js): a dialog over the page, or the viewer, takes them
  // first; a key typed into a field is the field's.
  useKeys((event, key) => {
    const ctrl = event.ctrlKey || event.metaKey;
    if (ctrl && key === "z") {
      event.preventDefault();
      event.shiftKey ? redo() : undo();
    } else if (ctrl && key === "y") {
      event.preventDefault();
      redo();
    } else if (ctrl && key === "a") {
      event.preventDefault();
      checkAll();
    } else if (key === "escape" && sampler.current) {
      sampler.current.cancel();
      sample(null);
    } else if (key === "escape" && live.current.comparing) {
      setComparing(false);
    } else if (key === " ") {
      event.preventDefault();
      setSpaceHeld(true);
    } else if (key === "alt") {
      event.preventDefault();
      setAltHeld(true);
    } else if (tookKey(event, key)) {
      // the selected tool's own key
    } else if ((key === "delete" || key === "backspace") && selectionHere()) {
      event.preventDefault();
      onSelection("erase");
    } else if ((key === "escape" || (ctrl && key === "d")) && selectionHere()) {
      event.preventDefault();
      dropSelection();
    } else if (ctrl && event.shiftKey && key === "i") {
      event.preventDefault();
      invertSelection();
    } else if (event.altKey && (key === "[" || key === "]")) {
      // alt: the layer below or above is the one painted on; plain [ ] size the brush.
      event.preventDefault();
      layering.stepActive(key === "[" ? -1 : 1);
    } else if (event.shiftKey && !ctrl && key === "n") {
      layering.add("pixels");
    } else if (ctrl && key === "j") {
      event.preventDefault();
      layering.duplicate(store.layout.active);
    } else if (ctrl && key === "e") {
      event.preventDefault();
      layering.mergeDown(store.layout.active);
    } else if (key === "/") {
      event.preventDefault();
      layering.toggle(store.layout.active);
    } else if (key === "f2") {
      event.preventDefault();
      renameActive();
    } else if (key === "[" || key === "]") {
      const s = live.current.settings;
      const step = key === "[" ? -Math.max(1, Math.round(s.size / 10)) : Math.max(1, Math.round(s.size / 10));
      setSettings({ size: Math.max(1, Math.min(200, s.size + step)) });
    } else if (key === "+" || key === "=") {
      zoomBy(1.5);
    } else if (key === "-") {
      zoomBy(1 / 1.5);
    } else if (key === "0") {
      fit(store.frames.get(live.current.active));
    } else if (key === "1") {
      actualSize(store.frames.get(live.current.active));
    } else if (key === "#") {
      setSettings({ pixelGrid: !live.current.settings.pixelGrid });
    } else if (key === "arrowleft") {
      stepFrame(-1);
    } else if (key === "arrowright") {
      stepFrame(1);
    } else {
      const picked = TOOLS.find((t) => t.key === key);
      if (picked && !ctrl) setSettings({ tool: picked.id });
      else return false;
    }
    return true;
  }, {
    onUp: (event, key) => {
      if (key === " ") setSpaceHeld(false);
      if (key === "alt") setAltHeld(false);
    },
  });

  return { selectionHere, tookKey };
}
