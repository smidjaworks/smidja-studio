// Recolour on the pixels: what is laid over the frame as it goes to the canvas (the look as it
// would be, and one group lit with the rest dimmed), and the look laid on the frames themselves
// as one undo step.

import { beginEdit } from "./model/session.js";
import { composite } from "./model/layers.js";
import { fullRect, unionRect } from "./pixels.js";
import { nextGroup } from "./transforming.js";
import type { Recolourer, Sorter } from "./colour_math.js";
import type { Target } from "./model/session.js";
import type { Frame, Rect } from "./model/types.js";

// The picture to show for `image` over `rect`: a picture of its own, `image` is left as it is.
export type Over = (image: ImageData, rect: Rect) => ImageData;
// The group lit: its place, and what sorts a colour into its group.
export type Lit = { sorter: Sorter; place: number };

const DIM = 0.18;

// One pixel of the picture shown: dimmed outside the lit group, moved by the look, else as it is.
function showAt(out: Uint8ClampedArray, d: Uint8ClampedArray, j: number, paint: Recolourer | null, lit: Lit | null): void {
  const [r, g, b, a] = [d[j], d[j + 1], d[j + 2], d[j + 3]];
  const isDimmed = !!lit && a > 0 && lit.sorter(r, g, b) !== lit.place;
  const after = a > 0 && paint && !isDimmed ? paint(r, g, b) : -1;
  out[j] = after < 0 ? r : after >> 16;
  out[j + 1] = after < 0 ? g : (after >> 8) & 255;
  out[j + 2] = after < 0 ? b : after & 255;
  out[j + 3] = isDimmed ? a * DIM : a;
}

export function overOf(paint: Recolourer | null, lit: Lit | null): Over {
  let shown: ImageData | null = null;
  return (image, rect) => {
    if (!shown || shown.width !== image.width || shown.height !== image.height) shown = new ImageData(image.width, image.height);
    for (let y = rect.y; y < rect.y + rect.h; y++) {
      for (let x = rect.x; x < rect.x + rect.w; x++) showAt(shown.data, image.data, (y * image.width + x) * 4, paint, lit);
    }
    return shown;
  };
}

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
