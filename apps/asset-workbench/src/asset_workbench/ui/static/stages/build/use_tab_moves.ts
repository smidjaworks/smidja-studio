// Which tab the frame places are on their way to. Opening a set or a sheet takes a moment, and the
// state shown until it is read again still names the one before: a tab closed meanwhile must not
// come back for it, and the next close starts from where the page is going, not from where it was.
// The moves go one after another, and one overtaken by a later one is never asked.

import { useRef } from "../../vendor/hooks.module.js";
import type { Toaster } from "../../ui/banner.js";
import type { BuildState } from "./build_setbar.js";

// `landedOn` is the state shown as the move was answered: one read after it says where it went.
type Move = { name: string | null; landedOn?: BuildState | null };

export type TabMoves = {
  // Whether `state` was read after the last move, so what it has open is so.
  isSettled: () => boolean;
  // The tab the page is on or going to; `shown` is what the state has open.
  target: (shown: string | null) => string | null;
  // Go to the tab `name` (null for none open) by `work`; whether it was done, and not overtaken.
  go: (name: string | null, work: () => Promise<unknown>) => Promise<boolean>;
};

// A turn for a page put away to unmount.
export const afterUnmount = (): Promise<void> => new Promise((done) => { setTimeout(done, 0); });

export function useTabMoves(state: BuildState | null, reread: () => void, showBanner: Toaster): TabMoves {
  const now = useRef(state);
  now.current = state;
  const move = useRef<Move | null>(null);
  const line = useRef<Promise<unknown>>(Promise.resolve());
  const isSettled = () => {
    const held = move.current;
    if (held && (held.landedOn === undefined || held.landedOn === now.current)) return false;
    move.current = null;
    return true;
  };
  const target = (shown: string | null) => (move.current ? move.current.name : shown);
  const run = async (mine: Move, work: () => Promise<unknown>): Promise<boolean> => {
    if (move.current !== mine) return false;
    let isDone = true;
    try {
      await work();
    } catch (error) {
      isDone = false;
      showBanner.error(error as Error); // what an api call throws
    }
    if (move.current !== mine) return false;
    mine.landedOn = now.current;
    reread();
    return isDone;
  };
  const go = (name: string | null, work: () => Promise<unknown>) => {
    const mine: Move = { name };
    move.current = mine;
    const done = line.current.then(() => run(mine, work));
    line.current = done;
    return done;
  };
  return { isSettled, target, go };
}
