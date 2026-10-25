"use strict";

// The selection's actions as the editor runs them (the arithmetic is select.js and model/mask.js):
// pick, nudge, invert and drop it, an action on the selected pixels as one edit session; undo, redo,
// step frames and reset, which the selection's keys share.

import { hexToRgb } from "./pixels.js";
import * as sel from "./select.js";
import { toolById } from "./tools/index.js";
import { canRedo, canUndo, jumpTo, resetFrame } from "./store.js";

export function makeSelecting(env) {
  const { bump, ctx, ctxRef, finishOps, frame, live, store, targetFrames } = env;
  const late = env.late;

  // What `pick(frame)` selects, laid onto each target frame's selection: "replace", "add" or "take".
  // The wand, the lasso and the section's rules all come here.
  function pickSelection(pick, how) {
    for (const f of targetFrames()) sel.hold(f, sel.combine(f.selection, pick(f), how));
    bump();
  }

  // The selection section's rule, run on this frame and every checked one; shift on the button adds,
  // alt takes away.
  function selectNow(event) {
    const rule = live.current.settings.select;
    let outline = null;
    pickSelection((f) => {
      const picked = sel.selectBy(f, rule);
      if (f.index === live.current.active) outline = picked.outline;
      return picked.selection;
    }, event ? sel.howOf(event) : "replace");
    store.outline = outline;
  }

  // What is not selected, on the same frames; a frame with nothing selected becomes all selected.
  function invertSelection() {
    for (const f of targetFrames()) {
      sel.hold(f, f.selection ? f.selection.map((v) => 1 - v) : new Uint8Array(f.width * f.height).fill(1));
    }
    bump();
  }

  // No pixel selected on any frame held.
  function dropSelection() {
    store.frames.forEach((f) => sel.hold(f, null));
    bump();
  }

  // The selection moved by whole pixels on the target frames; false when this frame has none.
  function nudgeSelection(dx, dy) {
    if (!late().selectionHere()) return false;
    for (const f of targetFrames()) {
      if (f.selection) sel.hold(f, sel.shift(f.selection, f.width, f.height, dx, dy));
    }
    bump();
    return true;
  }

  // One action on the selected pixels of every target frame that has some, as one history step each.
  function onSelection(kind) {
    const s = live.current.settings;
    const rgb = hexToRgb(s.colour);
    const shade = s.select.shade / 100;
    const session = ctx.doc.edit(targetFrames().filter((f) => f.selection), ["cut", "paint"]);
    for (const target of session.targets) {
      const { frame: f, layers } = target;
      if (kind === "erase") sel.eraseSelected(f, layers, f.selection);
      else if (kind === "fill") sel.fillSelected(f, layers, f.selection, rgb);
      else if (kind === "recolour") sel.recolourSelected(f, layers, f.selection, rgb);
      else sel.shadeSelected(f, layers, f.selection, kind === "darker" ? -shade : shade);
      session.touched(target, sel.rectOf(f.selection, f.width));
    }
    ctx.doc.commit(session, `${kind} selection`);
  }

  function reset() {
    if (!frame) return;
    resetFrame(frame);
    finishOps([frame]);
  }

  // The selected tool's own history goes first (the anchors' marks), then the frame's.
  function step(dir) {
    const own = toolById(live.current.settings.tool).history;
    if (own && own.step(ctxRef.current, dir)) return;
    const f = store.frames.get(live.current.active);
    if (!(dir < 0 ? canUndo(f) : canRedo(f))) return;
    jumpTo(f, f.cursor + dir);
    finishOps([f]);
  }
  const undo = () => step(-1);
  const redo = () => step(1);

  return { pickSelection, selectNow, invertSelection, dropSelection, nudgeSelection, onSelection, reset, step, undo, redo };
}
