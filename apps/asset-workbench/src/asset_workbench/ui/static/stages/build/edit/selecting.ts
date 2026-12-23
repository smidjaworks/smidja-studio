// The selection's actions as the editor runs them (the arithmetic is select.ts and model/mask.ts):
// pick, nudge, invert and drop it, an action on the selected pixels as one edit session; undo, redo,
// step frames, which the selection's keys share.

import type { RefObject } from "preact";
import { hexToRgb } from "./pixels.js";
import * as sel from "./select.js";
import type { How } from "./select.js";
import { toolById } from "./tools/index.js";
import type { ToolCtx } from "./tools/index.js";
import { canRedo, canUndo, ensureLoaded, jumpTo } from "./store.js";
import type { EditStore } from "./store.js";
import { redoable, stepLayout, undoable } from "./model/layout.js";
import { stepGroup } from "./model/history.js";
import type { Live } from "./live.js";
import type { Toaster } from "../../../ui/banner.js";
import { tn, tw, w } from "../../../lib/i18n.js";
import type { Frame, FrameOp } from "./model/types.js";

// What the selection section's buttons and keys do to the selected pixels.
export type SelectionAct = "erase" | "fill" | "recolour" | "darker" | "lighter";

// What the history calls each.
const ACT_STEPS: Record<SelectionAct, string> = {
  erase: w("erase selection"), fill: w("fill selection"), recolour: w("recolour selection"),
  darker: w("darker selection"), lighter: w("lighter selection"),
};

type SelectingEnv = {
  bump: () => void;
  ctx: ToolCtx;
  ctxRef: RefObject<ToolCtx | null>;
  finishOps: (frames: Frame[]) => void;
  folder: string;
  frame: Frame | null;
  live: Live;
  showBanner: Toaster;
  store: EditStore;
  targetFrames: () => Frame[];
  targetIndices: () => number[];
};

export type Selecting = {
  pickSelection: (pick: (frame: Frame) => Uint8Array, how: How) => void;
  selectNow: (event?: { shiftKey?: boolean; altKey?: boolean } | null) => void;
  invertSelection: () => void;
  dropSelection: () => void;
  nudgeSelection: (dx: number, dy: number) => boolean;
  onSelection: (kind: SelectionAct) => void;
  step: (dir: number) => void;
  undo: () => void;
  redo: () => void;
};

// Whether the frame on the canvas has pixels selected.
export function hasSelectionHere(store: EditStore, live: Live): boolean {
  const f = store.frames.get(live.current.active);
  return !!(f && f.selection);
}

// Runs `work` once every target frame is loaded: a frame checked a moment ago is still on its way,
// and selecting or acting before it lands would leave it out. A frame that fails to load is left out
// (its error is already the banner's).
function onTargets(env: SelectingEnv, work: () => void): void {
  Promise.allSettled(env.targetIndices().map((index) => ensureLoaded(env.folder, index))).then(work);
}

// What `pick(frame)` selects, laid onto each target frame's selection: "replace", "add" or "take".
// The wand, the lasso and the section's rules all come here; `after` runs once it is laid on.
function pickSelection(env: SelectingEnv, pick: (frame: Frame) => Uint8Array, how: How, after?: () => void): void {
  onTargets(env, () => {
    for (const f of env.targetFrames()) sel.hold(f, sel.combine(f.selection, pick(f), how));
    after?.();
    env.bump();
  });
}

// The selection section's rule, run on this frame and every checked one, laid on as the combine
// row (the wand's and the lasso's `selectHow`) says; shift on the button adds, alt takes away.
function selectNow(env: SelectingEnv, event?: { shiftKey?: boolean; altKey?: boolean } | null): void {
  const { live, store } = env;
  const rule = live.current.settings.select;
  let outline: string | null = null;
  pickSelection(env, (f) => {
    const picked = sel.selectBy(f, rule);
    if (f.index === live.current.active) outline = picked.outline;
    return picked.selection;
  }, sel.howOf(event || {}, live.current.settings.selectHow), () => { store.outline = outline; });
}

// What is not selected, on the same frames; a frame with nothing selected becomes all selected.
function invertSelection(env: SelectingEnv): void {
  onTargets(env, () => {
    for (const f of env.targetFrames()) {
      sel.hold(f, f.selection ? f.selection.map((bit) => 1 - bit) : new Uint8Array(f.width * f.height).fill(1));
    }
    env.bump();
  });
}

// The selection moved by whole pixels on the target frames; false when this frame has none.
function nudgeSelection(env: SelectingEnv, dx: number, dy: number): boolean {
  if (!hasSelectionHere(env.store, env.live)) return false;
  for (const f of env.targetFrames()) {
    if (f.selection) sel.hold(f, sel.shift(f.selection, f.width, f.height, dx, dy));
  }
  env.bump();
  return true;
}

// One action on the selected pixels of every target frame that has some, as one history step each.
function onSelection(env: SelectingEnv, kind: SelectionAct): void {
  onTargets(env, () => actOnSelection(env, kind));
}

function actOnSelection(env: SelectingEnv, kind: SelectionAct): void {
  const { ctx, live } = env;
  const set = live.current.settings;
  const rgb = hexToRgb(set.colour);
  const shade = set.select.shade / 100;
  const session = ctx.doc.edit(env.targetFrames().filter((f) => f.selection), ["cut", "paint", "paints"]);
  for (const target of session.targets) {
    const { frame: f, layers } = target;
    const selection = f.selection!; // only frames with a selection were handed to the session
    if (kind === "erase") sel.eraseSelected(layers, selection);
    else if (kind === "fill") sel.fillSelected(f, layers, selection, rgb);
    else if (kind === "recolour") sel.recolourSelected(f, layers, selection, rgb);
    else sel.shadeSelected(f, layers, selection, kind === "darker" ? -shade : shade);
    session.touched(target, sel.rectOf(selection, f.width));
  }
  ctx.doc.commit(session, tw(ACT_STEPS[kind]));
}

// The frame's op undo (dir -1) or redo (dir 1) would take, if any.
function frameOpOf(f: Frame | undefined, dir: number): FrameOp | null {
  if (!f) return null;
  if (dir < 0) return canUndo(f) ? f.ops[f.cursor - 1] : null;
  return canRedo(f) ? f.ops[f.cursor] : null;
}

// Why undo left frames worked on since as they are: they keep the step, or none was undone.
function keptLine(kept: Frame[], isMoved: boolean): string {
  const frames = kept.map((f) => f.index + 1).sort((a, b) => a - b).join(", ");
  return isMoved
    ? tn(kept.length, "frame {frames} was worked on since, so it keeps this step", "frames {frames} were worked on since, so they keep this step", { frames })
    : tn(kept.length, "frame {frames} was worked on since this step changed the size: undo that first", "frames {frames} were worked on since this step changed the size: undo that first", { frames });
}

// The selected tool's own history goes first (the anchors' marks), then the frame's or the set's
// layout's (model/layout.ts), whichever was done last (undo) or is next to do again (redo).
function step(env: SelectingEnv, dir: number): void {
  const { live, store, finishOps } = env;
  const own = toolById(live.current.settings.tool).history;
  if (own && own.step(env.ctxRef.current!, dir)) return; // set on every render, before any key
  const f = store.frames.get(live.current.active);
  const frameOp = frameOpOf(f, dir);
  const layoutOp = dir < 0 ? undoable(store.layout) : redoable(store.layout, store.frames);
  if (layoutOp && (!frameOp || (dir < 0 ? layoutOp.seq > frameOp.seq : layoutOp.seq < frameOp.seq))) {
    stepLayout(store.layout, store.frames, dir);
    finishOps([...store.frames.values()]);
    return;
  }
  if (!frameOp || !f) return;
  // A flip or a turn of several frames is one step on all of them (transforming.ts).
  if (frameOp.group) {
    const { moved, kept } = stepGroup([...store.frames.values()], frameOp.group, dir);
    if (moved.length) finishOps(moved);
    if (kept.length) env.showBanner.info(keptLine(kept, moved.length > 0));
    return;
  }
  jumpTo(f, f.cursor + dir);
  finishOps([f]);
}

export function makeSelecting(env: SelectingEnv): Selecting {
  const { store, bump } = env;
  return {
    pickSelection: (pick, how) => pickSelection(env, pick, how),
    selectNow: (event) => selectNow(env, event),
    invertSelection: () => invertSelection(env),
    // No pixel selected on any frame held.
    dropSelection: () => {
      store.frames.forEach((f) => sel.hold(f, null));
      bump();
    },
    nudgeSelection: (dx, dy) => nudgeSelection(env, dx, dy),
    onSelection: (kind) => onSelection(env, kind),
    step: (dir) => step(env, dir),
    undo: () => step(env, -1),
    redo: () => step(env, 1),
  };
}
