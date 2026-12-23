// What the pointer reads off the canvas: where it is in the viewport, which frame pixel it is over,
// that pixel's colour, and the readout chip in the corner that says both.

import { hexOf } from "../../../shared/colour_math.js";
import type { PixelColour } from "./tools/index.js";
import type { PointerEnv } from "./pointer.js";
import type { Point } from "./model/types.js";
import { tc } from "../../../lib/i18n.js";

export type ClientPoint = { clientX: number; clientY: number };

// The viewport and the canvas are mounted whenever the pointer is over them, which is when these run.
export const viewportOf = (env: PointerEnv): HTMLDivElement => env.viewport.current!; // mounted under the pointer
const canvasOf = (env: PointerEnv): HTMLCanvasElement => env.canvas.current!; // mounted under the pointer

export function viewportPoint(env: PointerEnv, event: ClientPoint): Point {
  const r = viewportOf(env).getBoundingClientRect();
  return { x: event.clientX - r.left, y: event.clientY - r.top };
}

export function pixelAt(env: PointerEnv, event: ClientPoint): Point {
  const r = canvasOf(env).getBoundingClientRect();
  const f = env.store.frames.get(env.live.current.active)!; // the canvas shows the active frame, so it is held
  return {
    x: ((event.clientX - r.left) / r.width) * f.width,
    y: ((event.clientY - r.top) / r.height) * f.height,
  };
}

const hexOfRgb = (data: ImageData["data"], j: number): string => hexOf(data[j], data[j + 1], data[j + 2]);

// The colour of the pixel under the pointer as the frame shows it; null off the frame or where
// nothing is drawn.
export function colourAt(env: PointerEnv, p: Point): PixelColour | null {
  const f = env.store.frames.get(env.live.current.active);
  const x = Math.floor(p.x);
  const y = Math.floor(p.y);
  const display = env.display.current;
  if (!f || !display || x < 0 || y < 0 || x >= f.width || y >= f.height) return null;
  const j = (y * f.width + x) * 4;
  return { x, y, alpha: display.data[j + 3], hex: hexOfRgb(display.data, j) };
}

// The chip in the corner: which pixel the pointer is on and what colour it is.
export function readPixel(env: PointerEnv, event: PointerEvent): void {
  const chip = env.readoutEl.current;
  if (!chip || !env.canvas.current) return;
  const at = colourAt(env, pixelAt(env, event));
  chip.style.visibility = at ? "visible" : "hidden";
  if (!at) return;
  // The picker's shades follow the pointer; they stay where it left when it goes to the bar.
  if (env.effectiveTool() === "picker") env.setHover((was) => (was && was.x === at.x && was.y === at.y ? was : { x: at.x, y: at.y }));
  env.readoutSwatch.current!.style.background = at.alpha ? at.hex : "transparent"; // inside the chip, mounted with it
  env.readoutText.current!.textContent = `x ${at.x} · y ${at.y} · ${at.alpha ? at.hex.slice(1) : tc("pixel", "clear")}`; // inside the chip
}
