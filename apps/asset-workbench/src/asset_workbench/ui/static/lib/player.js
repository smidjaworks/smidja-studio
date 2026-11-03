"use strict";

// The loop every player of frames runs: animate, compose, the sheet player, the picks tray and
// the frame set viewer. It sits in lib/ so shared/ and the stages both reach it; what draws its
// buttons is Transport (shared/anim_play.js).

import { useEffect, useRef, useState } from "../vendor/hooks.module.js";

// A loop over `count` frames: `at` moves on after `msOf(at)` ms (20 at the
// least, 100 when it says nothing) while `playing`. `step(by)` pauses and moves
// one either way, around the ends. `next(at)`, when given, says where the loop goes from `at`
// instead of the next frame (animate's loop until the game says goes back to its start).
export function usePlayer(count, msOf, { playing: start = true, next = null } = {}) {
  const [at, setAt] = useState(0);
  const [playing, setPlaying] = useState(start);
  // The latest `next`: it closes over the page's plan, which changes without the timer's deps.
  const nextRef = useRef(next);
  nextRef.current = next;
  const ms = count ? Math.max(20, msOf(Math.min(at, count - 1)) || 100) : 0;
  useEffect(() => {
    if (!playing || count < 2) return undefined;
    const timer = setTimeout(() => setAt((i) => {
      const go = nextRef.current;
      const to = go ? go(i) : i + 1;
      // A plan that shrank under the timer starts again from the first frame.
      return to >= 0 && to < count ? to : 0;
    }), ms);
    return () => clearTimeout(timer);
  }, [playing, at, count, ms]);
  const step = (by) => {
    setPlaying(false);
    setAt((i) => (i + by + count) % count);
  };
  return { at, setAt, playing, setPlaying, toggle: () => setPlaying((p) => !p), step };
}
