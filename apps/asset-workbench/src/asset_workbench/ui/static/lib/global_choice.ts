// One of a few words chosen in settings and kept for every game (a global pref): which window a
// game opens in, what the selection tiles show. Whoever draws it is drawn again as it changes,
// the settings lying over them.

import { createListeners } from "./listeners.js";
import { pref, setPref } from "./prefs.js";

type GlobalChoice<T extends string> = { read: () => T; set: (value: T) => void; use: () => T };

// The choice kept under `key`, one of `choices`; `fallback` until one is made.
export function globalChoice<T extends string>(key: string, choices: readonly T[], fallback: T): GlobalChoice<T> {
  const changes = createListeners();
  const read = (): T => pref<T>(key, fallback, (value) => choices.includes(value as T));
  return {
    read,
    set: (value) => {
      setPref(key, value, { scope: "global" });
      changes.tell();
    },
    use: () => {
      changes.useChanges();
      return read();
    },
  };
}
