// Undo for the colour work in hand (colour_work.ts): the groups and what they moved to before, a
// step back at a time. A move is a group's of its own table, so the two go back together. A drag
// along a slider is one step: the work is noted once it rests.

import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import type { ColourState, ColourWork } from "./colour_work.js";

const REST_MS = 300;

export function useColourUndo({ table, moves, putBack }: ColourWork): { canUndo: boolean; undo: () => void } {
  const [past, setPast] = useState<ColourState[]>([]);
  const rested = useRef<ColourState>({ table, moves });
  // The groups arriving is no change of theirs: there is nothing to go back to before them.
  if (!rested.current.table) rested.current = { table, moves };
  const isRested = table === rested.current.table && moves === rested.current.moves;
  useEffect(() => {
    if (isRested) return undefined;
    const note = () => { const before = rested.current; rested.current = { table, moves }; setPast((now) => [...now, before]); };
    // Other groups are never a drag: a step at once.
    const timer = setTimeout(note, table === rested.current.table ? REST_MS : 0);
    return () => clearTimeout(timer);
  }, [table, moves]);
  const undo = () => {
    // Pressed before the last change rested: that change is what is undone.
    const before = isRested ? past[past.length - 1] : rested.current;
    if (!before) return;
    if (isRested) setPast((now) => now.slice(0, -1));
    rested.current = before;
    putBack(before);
  };
  return { canUndo: past.length > 0 || !isRested, undo };
}
