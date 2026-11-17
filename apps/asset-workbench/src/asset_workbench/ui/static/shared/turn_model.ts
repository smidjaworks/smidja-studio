// A picture's quick turn as steps (the viewer's turn strip, turn_strip.tsx): what each step is,
// the picture with them laid on (drawn by the page, so the change shows in place before anything
// is sent), and what they come to in words. Keeping them sends the steps, never pixels: the
// server lays the same steps on the picture's own file (POST /assets/picture/turn).

import { t } from "../lib/i18n.js";

export type TurnOp = "left" | "right" | "flip_x" | "flip_y";
export type TurnStep = { op: TurnOp | "crop"; x?: number; y?: number; w?: number; h?: number };
// A crop's box as fractions of the picture shown (0..1), while it is drawn.
export type CropBox = { x: number; y: number; w: number; h: number };
export type Size = { width: number; height: number };

// The picture's size once a step is laid on it.
export function sizeAfter(size: Size, step: TurnStep): Size {
  if (step.op === "crop") return { width: step.w || 0, height: step.h || 0 };
  if (step.op === "left" || step.op === "right") return { width: size.height, height: size.width };
  return size;
}

// One step drawn: the canvas `from` onto a new one.
function drawStep(from: HTMLCanvasElement, step: TurnStep): HTMLCanvasElement {
  const size = sizeAfter({ width: from.width, height: from.height }, step);
  const to = document.createElement("canvas");
  to.width = size.width;
  to.height = size.height;
  const pen = to.getContext("2d")!;
  pen.imageSmoothingEnabled = false;
  if (step.op === "crop") pen.drawImage(from, -(step.x || 0), -(step.y || 0));
  else if (step.op === "flip_x") { pen.translate(size.width, 0); pen.scale(-1, 1); pen.drawImage(from, 0, 0); }
  else if (step.op === "flip_y") { pen.translate(0, size.height); pen.scale(1, -1); pen.drawImage(from, 0, 0); }
  else {
    pen.translate(size.width / 2, size.height / 2);
    pen.rotate(step.op === "left" ? -Math.PI / 2 : Math.PI / 2);
    pen.drawImage(from, -from.width / 2, -from.height / 2);
  }
  return to;
}

// The picture with every step laid on, as a canvas.
export function turnedCanvas(image: HTMLImageElement, steps: ReadonlyArray<TurnStep>): HTMLCanvasElement {
  let canvas = document.createElement("canvas");
  canvas.width = image.naturalWidth;
  canvas.height = image.naturalHeight;
  canvas.getContext("2d")!.drawImage(image, 0, 0);
  for (const step of steps) canvas = drawStep(canvas, step);
  return canvas;
}

// A box drawn as fractions of a picture of `size`, in its pixels, kept inside it; null when it
// is too small to keep anything.
export function cropStep(box: CropBox, size: Size): TurnStep | null {
  const x = Math.max(0, Math.round(box.x * size.width));
  const y = Math.max(0, Math.round(box.y * size.height));
  const w = Math.min(size.width - x, Math.round(box.w * size.width));
  const h = Math.min(size.height - y, Math.round(box.h * size.height));
  return w >= 1 && h >= 1 ? { op: "crop", x, y, w, h } : null;
}

// Steps that come to nothing (two flips the same way, four quarter turns) leave the picture as
// it was: the strip says so rather than offering to keep a copy.
export function comesToNothing(steps: ReadonlyArray<TurnStep>): boolean {
  if (steps.some((step) => step.op === "crop")) return false;
  // Where the corner (0,0) and the unit x step go after each step: a flip or a turn of the square.
  let [a, b, c, d] = [1, 0, 0, 1];
  for (const { op } of steps) {
    if (op === "flip_x") [a, c] = [-a, -c];
    else if (op === "flip_y") [b, d] = [-b, -d];
    else if (op === "left") [a, b, c, d] = [b, -a, d, -c];
    else if (op === "right") [a, b, c, d] = [-b, a, -d, c];
  }
  return a === 1 && b === 0 && c === 0 && d === 1;
}

const WORDS: Record<string, () => string> = {
  left: () => t("turned left"),
  right: () => t("turned right"),
  flip_x: () => t("flipped left to right"),
  flip_y: () => t("flipped upside down"),
};

// What the steps did, said in a line: "turned left · cropped to 120×80".
export function stepsText(steps: ReadonlyArray<TurnStep>): string {
  return steps.map((step) => (step.op === "crop"
    ? t("cropped to {size}", { size: `${step.w ?? 0}×${step.h ?? 0}` })
    : WORDS[step.op]())).join(" · ");
}
