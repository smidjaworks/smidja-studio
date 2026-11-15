// Recolour on the frames themselves: the look laid on them as one undo step. What is laid over a
// frame on its way to the canvas (the look as it would be, a group lit) is shared/colour_paint.ts.

import { beginEdit } from "./model/session.js";
import { composite } from "./model/layers.js";
import { fullRect, unionRect } from "./pixels.js";
import { nextGroup } from "./transforming.js";
import type { Recolourer } from "../../../shared/colour_math.js";
import type { Target } from "./model/session.js";
import type { Frame, Rect } from "./model/types.js";

// The frame's pixels the look moves, written on its paint layer; a pixel that is partly see-through
// is cut away under it, so the paint is all there is of it. The rect changed, or null.
function paintOn(target: Target, paint: Recolourer): Rect | null {
  const { frame, layers } = target;
  const seen = { data: new Uint8ClampedArray(frame.width * frame.height * 4) };
  composite(frame, seen, fullRect(frame));
  let rect: Rect | null = null;
  for (let i = 0; i < frame.width * frame.height; i++) {
    const j = i * 4;
    const alpha = seen.data[j + 3];
    const after = alpha ? paint(seen.data[j], seen.data[j + 1], seen.data[j + 2]) : -1;
    if (after < 0) continue;
    layers.paint.data.set([after >> 16, (after >> 8) & 255, after & 255, alpha], j);
    if (alpha < 255) layers.cut.data[i] = 0;
    rect = unionRect(rect, { x: i % frame.width, y: Math.floor(i / frame.width), w: 1, h: 1 });
  }
  return rect;
}

// The look laid on `frames` in place, under one step called `label` that undo takes back on every
// frame at once. The frames changed.
export function recolourFrames(frames: Frame[], paint: Recolourer, label: string): Frame[] {
  const session = beginEdit(frames, ["cut", "paint"], () => {});
  for (const target of session.targets) session.touched(target, paintOn(target, paint));
  const changed = session.commit(label);
  const group = nextGroup();
  for (const frame of changed) frame.ops[frame.cursor - 1].group = group;
  return changed;
}
