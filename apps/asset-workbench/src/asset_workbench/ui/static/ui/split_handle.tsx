// A before / after split over a picture (canvas RpGRbqPZ, B1): a line across the picture with a
// grip on it, dragged sideways or moved with the arrow keys (shift: further), Home and End to the
// edges. `at` is where it stands, 0 (left edge) to 1 (right edge); the picture's owner clips its
// two halves there. It lies over a positioned box, takes the pointer only on its grip, and keeps
// its press from the picture under it (a stroke on edit's canvas).

import type { JSX } from "preact";
import { clamp } from "../lib/format.js";
import { t } from "../lib/i18n.js";
import { IconChevronsLeftRight } from "./icons.js";

type SplitHandleProps = { at: number; onMove: (at: number) => void; label?: string };

const STEP = 0.02;
const within = (at: number) => clamp(at, 0, 1);

// Where the pointer is across the box the handle lies over.
function atPointer(event: PointerEvent, grip: HTMLElement): number {
  const box = (grip.parentElement!.parentElement as HTMLElement).getBoundingClientRect(); // the handle sits in its box
  return within((event.clientX - box.left) / Math.max(1, box.width));
}

const KEYS: Record<string, (at: number, far: boolean) => number> = {
  ArrowLeft: (at, far) => at - (far ? STEP * 5 : STEP),
  ArrowRight: (at, far) => at + (far ? STEP * 5 : STEP),
  Home: () => 0,
  End: () => 1,
};

export function SplitHandle({ at, onMove, label }: SplitHandleProps): JSX.Element {
  const handleDown = (event: PointerEvent) => {
    event.stopPropagation();
    event.preventDefault();
    const grip = event.currentTarget as HTMLElement;
    grip.setPointerCapture(event.pointerId);
    grip.focus({ preventScroll: true });
  };
  const handleMove = (event: PointerEvent) => {
    const grip = event.currentTarget as HTMLElement;
    if (grip.hasPointerCapture(event.pointerId)) onMove(atPointer(event, grip));
  };
  const handleKey = (event: KeyboardEvent) => {
    const to = KEYS[event.key];
    if (!to) return;
    event.preventDefault();
    event.stopPropagation();
    onMove(within(to(at, event.shiftKey)));
  };
  const name = label ?? t("move the split");
  return (
    <div class="split-handle" style={`left:${at * 100}%`}>
      <span class="split-line" aria-hidden="true"></span>
      <span class="split-grip" role="slider" tabindex={0} aria-label={name} title={name} aria-valuemin={0} aria-valuemax={100}
        aria-valuenow={Math.round(at * 100)} onPointerDown={handleDown} onPointerMove={handleMove} onKeyDown={handleKey}><IconChevronsLeftRight size="sm" /></span>
    </div>
  );
}
