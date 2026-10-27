"use strict";

// The keys of the player on the viewer's stage. The viewer owns the keyboard (useViewerKeys), so
// the player shown registers what its keys do and the viewer asks it first: space plays, and a
// clip's , . step a frame and [ ] set its range. One player is on the stage at a time.

import { useEffect, useRef } from "../vendor/hooks.module.js";
import { defineKeys } from "../lib/keymap.js";

// What every player answers (the `players` scope of lib/keymap.js); a clip's and a track's own
// keys join it from their files.
defineKeys("players", {
  play: { keys: ["space"], label: "play, pause" },
  loop: { keys: ["l"], label: "loop" },
});

let current = null;

// `handle(event, key)` answers true when the key was the player's.
export function usePlayerKeys(handle) {
  const latest = useRef(handle);
  latest.current = handle;
  useEffect(() => {
    const mine = (event, key) => latest.current(event, key);
    current = mine;
    return () => { if (current === mine) current = null; };
  }, []);
}

export const playerKey = (event, key) => !!(current && current(event, key));
