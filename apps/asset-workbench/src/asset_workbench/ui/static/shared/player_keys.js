"use strict";

// The keys of the player on the viewer's stage. The viewer owns the keyboard (useViewerKeys), so
// the player shown registers what its keys do and the viewer asks it first: space plays, and a
// clip's , . step a frame and [ ] set its range. One player is on the stage at a time.

import { useEffect, useRef } from "../vendor/hooks.module.js";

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
