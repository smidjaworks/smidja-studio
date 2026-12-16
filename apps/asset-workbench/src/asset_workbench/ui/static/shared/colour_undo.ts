// Undo for the colour work in hand (colour_work.ts): what the groups moved to before, a step back
// at a time. A drag along a slider is one step: the moves are noted once they rest.

import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import type { Moves } from "./colour_math.js";
import type { ColourWork } from "./colour_work.js";

const REST_MS = 300;

export function useColourUndo({ moves, putBack }: ColourWork): { canUndo: boolean; undo: () => void } {
  const [past, setPast] = useState<Moves[]>([]);
  const rested = useRef(moves);
  useEffect(() => {
    if (moves === rested.current) return undefined;
    const timer = setTimeout(() => { const before = rested.current; rested.current = moves; setPast((now) => [...now, before]); }, REST_MS);
    return () => clearTimeout(timer);
  }, [moves]);
  const undo = () => {
    // Pressed before the last change rested: that change is what is undone.
    const before = moves === rested.current ? past[past.length - 1] : rested.current;
    if (!before) return;
    if (moves === rested.current) setPast((now) => now.slice(0, -1));
    rested.current = before;
    putBack(before);
  };
  return { canUndo: past.length > 0 || moves !== rested.current, undo };
}
