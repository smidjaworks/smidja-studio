// A save sent a moment after the last change, and never lost on the way out: what still waits goes
// at once when the page is left (`pagehide`), before the server opens another game or set
// (api.beforeProjectChange waits for it), and when what made it is drawn no more. One save is on
// its way at a time, so a slow one cannot land after the one that followed it.

import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { addressGame, beforeProjectChange } from "./api.js";
import type { Leaving } from "./api.js";

// The save itself: it says its own failure. `leaving` goes on to its request, which has to outlive
// the page when the page is going away.
export type Send = (leaving: Leaving) => Promise<unknown>;

export type SendSoon = {
  // `send` after `ms` of rest; one still waiting is replaced, so `send` carries all there is to save.
  soon: (send: Send) => void;
  // What waits, sent now; the answer waits for that and for what was on its way.
  flush: () => Promise<unknown>;
  // The page is going away: nothing can be waited for, so what waits goes beside what is on its way.
  leave: () => void;
};

export function createSendSoon(ms: number): SendSoon {
  let waiting: { send: Send; game: string | null } | null = null;
  let timer: ReturnType<typeof setTimeout> | undefined;
  let last: Promise<unknown> = Promise.resolve();
  const sendWaiting = (leaving: Leaving): Promise<unknown> => {
    const next = waiting;
    waiting = null;
    // The page's address names another game by now (the browser's back): this is not that game's.
    if (!next || next.game !== addressGame()) return Promise.resolve();
    return next.send(leaving).catch(() => undefined); // said by the save itself
  };
  const flush = (): Promise<unknown> => {
    clearTimeout(timer);
    if (waiting) last = last.then(() => sendWaiting({}));
    return last;
  };
  return {
    soon: (send) => {
      waiting = { send, game: addressGame() };
      clearTimeout(timer);
      timer = setTimeout(flush, ms);
    },
    flush,
    leave: () => { clearTimeout(timer); void sendWaiting({ keepalive: true }); },
  };
}

// The saves still on their way when what made them was closed.
let leftBehind: Promise<unknown> = Promise.resolve();
// When those have landed: what is read again right after closing it is read as it was saved.
export const whenLeftSent = (): Promise<unknown> => leftBehind;

// The save of what a component edits (above), for as long as it is drawn and until its last save
// has landed.
export function useSendSoon(ms: number): (send: Send) => void {
  const [sender] = useState(() => createSendSoon(ms));
  useSendOnLeaving(sender);
  return sender.soon;
}

// `flush` and `leave` at every way out: the page left, another game or set about to open, and the
// component gone (then heard until what it sent has landed). The latest pair is the one called.
export function useSendOnLeaving(sender: Pick<SendSoon, "flush" | "leave">): void {
  const latest = useRef(sender);
  latest.current = sender;
  useEffect(() => {
    const leave = () => latest.current.leave();
    const stopWaiting = beforeProjectChange(() => latest.current.flush());
    window.addEventListener("pagehide", leave);
    return () => {
      const sent = latest.current.flush().finally(() => {
        window.removeEventListener("pagehide", leave);
        stopWaiting();
      });
      leftBehind = Promise.allSettled([leftBehind, sent]);
    };
  }, []);
}
