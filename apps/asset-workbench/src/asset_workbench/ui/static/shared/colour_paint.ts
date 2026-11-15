// A look on the pixels as they are shown (edit's canvas, the recolour dialog's picture): the look
// as it would be, and one group lit with the rest dimmed. The picture itself is never changed.

import type { Recolourer, Sorter } from "./colour_math.js";

// A part of a picture, in its pixels.
export type Area = { x: number; y: number; w: number; h: number };
// The picture to show for `image` over `area`: a picture of its own, `image` is left as it is.
export type Over = (image: ImageData, area: Area) => ImageData;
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
  return (image, area) => {
    if (!shown || shown.width !== image.width || shown.height !== image.height) shown = new ImageData(image.width, image.height);
    for (let y = area.y; y < area.y + area.h; y++) {
      for (let x = area.x; x < area.x + area.w; x++) showAt(shown.data, image.data, (y * image.width + x) * 4, paint, lit);
    }
    return shown;
  };
}
