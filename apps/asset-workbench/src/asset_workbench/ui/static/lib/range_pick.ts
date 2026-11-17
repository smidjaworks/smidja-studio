// "A click picks, a shift-click takes the range from the last one clicked": the one way every
// grid and picker that picks several does it. What a plain click does is the caller's choice,
// said where it is used: `"toggle"` adds or drops the one clicked (assets, the pickers, pick's
// frames), `"only"` picks it alone (the catalog's gallery, where ctrl- or cmd-click toggles).
// What is picked stays the caller's: the hook hands it the range, the one, or the one to toggle.

import { useRef } from "../vendor/hooks.module.js";
import { rangeBetween } from "./collections.js";

type RangePickOptions<T> = {
  plain: "toggle" | "only";
  onToggle: (item: T) => void;
  onRange: (range: T[]) => void;
  // `plain: "only"`: the one clicked, picked alone.
  onOnly?: (item: T) => void;
};

export type RangePick<T> = {
  // `shown` is what the range is taken from, in the order it is shown.
  click: (item: T, event: MouseEvent | undefined, shown: ReadonlyArray<T>) => void;
  // A click that starts no range (a picture kept first, in the sources picker).
  forget: () => void;
};

export function useRangePick<T, K>(keyOf: (item: T) => K, { plain, onToggle, onRange, onOnly }: RangePickOptions<T>): RangePick<T> {
  const last = useRef<K | null>(null);
  const click = (item: T, event: MouseEvent | undefined, shown: ReadonlyArray<T>) => {
    const key = keyOf(item);
    const range = event?.shiftKey ? rangeBetween(shown, keyOf, last.current, key) : null;
    const isToggle = plain === "toggle" || !!(event && (event.ctrlKey || event.metaKey));
    if (range) onRange(range);
    else if (isToggle || !onOnly) onToggle(item);
    else onOnly(item);
    last.current = key;
  };
  return { click, forget: () => { last.current = null; } };
}
