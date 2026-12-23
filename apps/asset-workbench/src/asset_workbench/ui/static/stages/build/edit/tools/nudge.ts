// The arrows as the tools that move what they placed read them: how far one goes, in frame pixels.

import { knob } from "../../../../lib/knobs.js";

const ARROWS: Record<string, [number, number]> = { arrowleft: [-1, 0], arrowright: [1, 0], arrowup: [0, -1], arrowdown: [0, 1] };

// Null for a key that is no arrow; shift goes the settings' longer step.
export function nudgeOf(event: KeyboardEvent, key: string): { dx: number; dy: number } | null {
  const arrow = ARROWS[key];
  if (!arrow) return null;
  const by = event.shiftKey ? knob("edit", "nudge_shift", 8) : 1;
  return { dx: arrow[0] * by, dy: arrow[1] * by };
}
