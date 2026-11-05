// The keys of the player on the viewer's stage. The viewer owns the keyboard (useViewerKeys), so
// the player shown registers what its keys do and the viewer asks it first: space plays, and a
// clip's , . step a frame and [ ] set its range. One player is on the stage at a time.

import { useEffect, useRef } from "../vendor/hooks.module.js";
import { defineKeys } from "../lib/keymap.js";
import { w } from "../lib/i18n.js";

// What every player answers (the `players` scope of lib/keymap.js); a clip's and a track's own
// keys join it from their files.
defineKeys("players", {
  play: { keys: ["space"], label: w("play, pause") },
  loop: { keys: ["l"], label: w("loop") },
});

export type KeyHandler = (event: KeyboardEvent, key: string) => boolean;

let current: KeyHandler | null = null;

// `handler(event, key)` answers true when the key was the player's.
export function usePlayerKeys(handler: KeyHandler): void {
  const latest = useRef(handler);
  latest.current = handler;
  useEffect(() => {
    const mine: KeyHandler = (event, key) => latest.current(event, key);
    current = mine;
    return () => { if (current === mine) current = null; };
  }, []);
}

export const playerKey = (event: KeyboardEvent, key: string): boolean => !!(current && current(event, key));
