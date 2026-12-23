// A list of the server's held for the whole page (the saved palettes, the target models): shown at
// once wherever it is drawn, read again as each of those mounts and after every change made here.

import { useEffect } from "../vendor/hooks.module.js";
import { createListeners } from "./listeners.js";

type HeldList<T> = {
  // As last read; empty until the first read.
  held: () => T[];
  // Read again; a failed read keeps what was held.
  load: () => Promise<T[]>;
  // For a component: read once as it mounts, then kept up with every change.
  use: () => T[];
  // Reads the list again after a change to it, and hands the change's own answer on.
  changed: <A>(answer: A) => Promise<A>;
};

export function heldList<T>(read: () => Promise<T[]>): HeldList<T> {
  const changes = createListeners();
  let held: T[] = [];
  const load = (): Promise<T[]> => read().then((list) => {
    held = list;
    changes.tell();
    return held;
  }).catch(() => held);
  return {
    held: () => held,
    load,
    use: () => {
      changes.useChanges();
      useEffect(() => { load(); }, []);
      return held;
    },
    changed: (answer) => load().then(() => answer),
  };
}
