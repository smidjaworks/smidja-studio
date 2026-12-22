// The loop every player of frames runs: animate, compose, the sheet player, the picks tray and
// the frame set viewer. It sits in lib/ so shared/ and the stages both reach it; what draws its
// buttons is Transport (shared/anim_play.js).

import { useLayoutEffect, useRef, useState } from "../vendor/hooks.module.js";

type PlayerOptions = {
  playing?: boolean;
  next?: ((at: number) => number) | null;
  speed?: number;
};

export type Player = {
  at: number;
  setAt: (at: number | ((at: number) => number)) => void;
  playing: boolean;
  setPlaying: (playing: boolean | ((playing: boolean) => boolean)) => void;
  toggle: () => void;
  step: (by: number) => void;
  goTo: (at: number) => void;
};

// A loop over `count` frames: `at` moves on after `msOf(at)` ms (20 at the
// least, 100 when it says nothing) while `playing`. `step(by)` pauses and moves
// one either way, around the ends; `goTo(at)` pauses on that frame. `next(at)`, when given, says where the loop goes from `at`
// instead of the next frame (animate's loop until the game says goes back to its start). `speed`
// plays every frame that much faster (2) or slower (0.5), the view row's speed (ViewBar).
export function usePlayer(
  count: number,
  msOf: (at: number) => number | null | undefined,
  { playing: start = true, next = null, speed = 1 }: PlayerOptions = {},
): Player {
  const [at, setAt] = useState<number>(0);
  const [playing, setPlaying] = useState<boolean>(start);
  // The latest `next`: it closes over the page's plan, which changes without the timer's deps.
  const nextRef = useRef(next);
  nextRef.current = next;
  const ms = count ? Math.max(20, (msOf(Math.min(at, count - 1)) || 100) / (speed > 0 ? speed : 1)) : 0;
  // A layout effect: a pause takes the timer down as it is drawn. An ordinary effect does so a
  // moment later, and a timer due in between moved a frame just clicked on by one.
  useLayoutEffect(() => {
    if (!playing || count < 2) return undefined;
    const timer = setTimeout(
      () =>
        setAt((i) => {
          const go = nextRef.current;
          const to = go ? go(i) : i + 1;
          // A plan that shrank under the timer starts again from the first frame.
          return to >= 0 && to < count ? to : 0;
        }),
      ms,
    );
    return () => clearTimeout(timer);
  }, [playing, at, count, ms]);
  const step = (by: number) => {
    setPlaying(false);
    setAt((i) => (i + by + count) % count);
  };
  const goTo = (to: number) => {
    setPlaying(false);
    setAt(to);
  };
  return { at, setAt, playing, setPlaying, toggle: () => setPlaying((p) => !p), step, goTo };
}
