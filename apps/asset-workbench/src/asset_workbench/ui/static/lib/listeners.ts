// Who hears that a module's own value changed: a value held outside any component (the sound, the
// dialogs open, the settings' model) with several places drawing it. The module tells after it
// changed the value, and a component that reads it is drawn again.
//
//   const changes = createListeners();
//   export function setThing(next: Thing): void { thing = next; changes.tell(); }
//   export function useThing(): Thing { changes.useChanges(); return thing; }

import { useEffect, useState } from "../vendor/hooks.module.js";

export type Listeners = {
  // `hear()` on every change; answers the way to stop hearing.
  add: (hear: () => void) => () => void;
  tell: () => void;
  // Draws the caller again on every change.
  useChanges: () => void;
};

export function createListeners(): Listeners {
  const heard = new Set<() => void>();
  let version = 0;
  const add = (hear: () => void): (() => void) => {
    heard.add(hear);
    return () => { heard.delete(hear); };
  };
  const tell = (): void => {
    version += 1;
    for (const hear of [...heard]) hear();
  };
  const useChanges = (): void => {
    const [, setSeen] = useState(version);
    useEffect(() => {
      const hear = (): void => setSeen(version);
      const stop = add(hear);
      hear(); // a change told between the first draw and here; nothing is drawn again without one
      return stop;
    }, []);
  };
  return { add, tell, useChanges };
}
