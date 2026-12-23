// The keys of the player on the viewer's stage. The viewer owns the keyboard (useViewerKeys), so
// the player shown registers what its keys do and the viewer asks it first: space plays, and a
// clip's , . step a frame and [ ] set its range. The newest player mounted answers; as it goes,
// the one before answers again (a stack, so one leaving never silences another still shown).

import { useEffect } from "../vendor/hooks.module.js";
import { useLatest } from "../lib/hooks.js";
import { defineKeys } from "../lib/keymap.js";
import { w } from "../lib/i18n.js";

// What every player answers (the `players` scope of lib/keymap.js); a clip's and a track's own
// keys join it from their files.
defineKeys("players", {
  play: { keys: ["space"], label: w("play, pause") },
  loop: { keys: ["l"], label: w("loop") },
});

export type KeyHandler = (event: KeyboardEvent, key: string) => boolean;

const players: KeyHandler[] = [];

// `handler(event, key)` answers true when the key was the player's.
export function usePlayerKeys(handler: KeyHandler): void {
  const latest = useLatest(handler);
  useEffect(() => {
    const mine: KeyHandler = (event, key) => latest.current(event, key);
    players.push(mine);
    return () => { players.splice(players.indexOf(mine), 1); };
  }, []);
}

export const playerKey = (event: KeyboardEvent, key: string): boolean => {
  const current = players[players.length - 1];
  return !!(current && current(event, key));
};
