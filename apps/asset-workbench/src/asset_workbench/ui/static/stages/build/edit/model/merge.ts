// A merge taken back while its layers were worked on since: undo runs from any frame, and another
// frame may hold a stroke made after the merge. What was drawn since stays, on the lower layer with
// the upper one clear over it, so the frame looks as it did; the rest is the two layers again. The
// frame's own steps since then are of the merged layer, so they are taken apart the same way and
// put back as they were when the merge is done again.

import { sliceRect } from "../pixels.js";
import { jumpTo } from "./history.js";
import { KINDS, layerOf } from "./layers.js";
import type { Frame, MergedData, MergeOp, PatchOp, Pixels, SwapOp, TransformOp } from "./types.js";

type Pair = { lower: Pixels; upper: Pixels };

// The upper layer with nothing of its own over `lower`: clear pixels, or the mask as `lower` has it.
const nothingOver = (op: MergeOp, lower: Pixels): Pixels => (op.upper.kind === "mask" ? lower.slice() : new Uint8ClampedArray(lower.length));

// Merged pixels as the two layers: those the merge left get what they were made of, the others
// were drawn since. `was` null (the frame turned or replaced since): all of them count as drawn.
function apart(op: MergeOp, merged: Pixels, was: MergedData | null): Pair {
  const lower = merged.slice();
  const upper = nothingOver(op, lower);
  if (!was) return { lower, upper };
  const { channels } = KINDS[op.upper.kind];
  for (let at = 0; at < merged.length; at += channels) {
    let isLeft = true;
    for (let c = at; c < at + channels; c++) if (merged[c] !== was.lowerAfter[c]) isLeft = false;
    if (!isLeft) continue;
    for (let c = at; c < at + channels; c++) {
      lower[c] = was.lowerBefore[c];
      upper[c] = was.upper[c];
    }
  }
  return { lower, upper };
}

function patchApart(width: number, step: PatchOp, op: MergeOp, was: MergedData | null): void {
  const slices = step.layers[op.lower];
  if (!slices) return;
  const { channels } = KINDS[op.upper.kind];
  const cut = (pixels: Pixels) => sliceRect(pixels, width, step.rect, channels);
  const here = was && { upper: cut(was.upper), lowerBefore: cut(was.lowerBefore), lowerAfter: cut(was.lowerAfter) };
  const before = apart(op, slices.before, here);
  const after = apart(op, slices.after, here);
  step.layers = { ...step.layers, [op.lower]: { before: before.lower, after: after.lower }, [op.upper.id]: { before: before.upper, after: after.upper } };
}

function wholeApart(step: SwapOp | TransformOp, op: MergeOp, was: MergedData | null): void {
  const split = (side: SwapOp["before"], held: MergedData | null) => {
    const merged = side.layers[op.lower];
    if (!merged) return side;
    const { lower, upper } = apart(op, merged, held);
    return { ...side, layers: { ...side.layers, [op.lower]: lower, [op.upper.id]: upper } };
  };
  step.before = split(step.before, was);
  step.after = split(step.after, null);
}

// The steps `frame` took since the merge taken apart; answers what the merge left of the frame as
// it stands (null when a step since replaced all of it) and how to put the steps back.
function stepsApart(frame: Frame, op: MergeOp, kept: MergedData): { now: MergedData | null; restore: () => void } {
  const replaced = frame.ops.find((step) => step.seq > op.seq && (step.type === "swap" || step.type === "transform"));
  // The frame's width at the merge: what replaced it since may have changed its size.
  const width = replaced && "before" in replaced ? replaced.before.width : frame.width;
  let was: MergedData | null = kept;
  let now: MergedData | null = kept;
  const back: (() => void)[] = [];
  frame.ops.forEach((step, at) => {
    if (step.seq < op.seq || step.type === "open") return;
    const held = { ...step };
    back.push(() => Object.assign(step, held));
    if (step.type === "patch") { patchApart(width, step, op, was); return; }
    wholeApart(step, op, was);
    was = null;
    if (at < frame.cursor) now = null;
  });
  return { now, restore: () => back.forEach((put) => put()) };
}

// `frame`'s lower layer (still the merged one) as the two it was made of. `restore` puts its steps
// back for the merge done again, with the steps from before the merge it had by now.
export function unmerged(frame: Frame, op: MergeOp, kept: MergedData): Pair & { restore: () => void } {
  const steps = stepsApart(frame, op, kept);
  const had = Math.min(frame.cursor, frame.ops.filter((step) => step.seq < op.seq).length);
  const pair = apart(op, layerOf(frame, op.lower)!.data, steps.now); // the lower layer stays in the layout
  return {
    ...pair,
    restore: () => {
      if (frame.cursor < had) jumpTo(frame, had);
      steps.restore();
    },
  };
}
