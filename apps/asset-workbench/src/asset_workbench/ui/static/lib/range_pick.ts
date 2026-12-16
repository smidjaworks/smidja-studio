// "A click picks, a shift-click takes the range from the last one clicked": the one way every
// grid and picker that picks several does it. What a plain click does is the caller's choice,
// said where it is used: `"toggle"` adds or drops the one clicked (the pickers, pick's
// frames), `"only"` picks it alone, as a file explorer does (assets, the catalog's gallery), where
// ctrl- or cmd-click toggles, and a shift-click keeps where the range starts, so the next one
// grows or shrinks it.
// What is picked stays the caller's: the hook hands it the range, the one, or the one to toggle.
// `useOrderedPicks` is the list two pickers hold on top of it (the sources picker, a character's
// references): several, in the order they were picked.

import { useRef, useState } from "../vendor/hooks.module.js";
import { rangeBetween } from "./collections.js";

type RangePickOptions<T> = {
  plain: "toggle" | "only";
  onToggle: (item: T) => void;
  // `isAdding`: ctrl or cmd was held too, so the range joins what is picked.
  onRange: (range: T[], isAdding: boolean) => void;
  // `plain: "only"`: the one clicked, picked alone.
  onOnly?: (item: T) => void;
};

export type RangePick<T> = {
  // `shown` is what the range is taken from, in the order it is shown.
  click: (item: T, event: MouseEvent | undefined, shown: ReadonlyArray<T>) => void;
  // The range from where it started to `item`, as shift and an arrow take it.
  extend: (item: T, shown: ReadonlyArray<T>) => void;
  // The next range starts at `item` (a right-click picked it, the arrows moved to it).
  start: (item: T) => void;
  // A click that starts no range (a picture kept first, in the sources picker).
  forget: () => void;
};

export function useRangePick<T, K>(keyOf: (item: T) => K, { plain, onToggle, onRange, onOnly }: RangePickOptions<T>): RangePick<T> {
  const last = useRef<K | null>(null);
  const click = (item: T, event: MouseEvent | undefined, shown: ReadonlyArray<T>) => {
    const key = keyOf(item);
    const range = event?.shiftKey ? rangeBetween(shown, keyOf, last.current, key) : null;
    const isCtrl = !!(event && (event.ctrlKey || event.metaKey));
    const isToggle = plain === "toggle" || isCtrl;
    if (range) onRange(range, isCtrl);
    else if (isToggle || !onOnly) onToggle(item);
    else onOnly(item);
    if (!range || plain === "toggle") last.current = key;
  };
  const extend = (item: T, shown: ReadonlyArray<T>) => {
    const range = rangeBetween(shown, keyOf, last.current, keyOf(item));
    if (range) onRange(range, false);
    else last.current = keyOf(item);
  };
  return { click, extend, start: (item) => { last.current = keyOf(item); }, forget: () => { last.current = null; } };
}

// `refuse` says what can never be picked (already a reference; not a picture); `initial` what is
// picked to begin with.
type OrderedPicksOptions<T> = { refuse?: (item: T) => boolean; initial?: () => T[] };

export type OrderedPicks<T> = {
  picked: T[];
  setPicked: StateSetter<T[]>;
  // Adds the one, or drops it when it is picked already.
  toggle: (item: T) => void;
  click: RangePick<T>["click"];
  forget: () => void;
};

// Several picked, in the order they were picked: a click adds or drops one, a shift-click appends
// the range from the last one clicked, less what is refused or picked already.
export function useOrderedPicks<T>(keyOf: (item: T) => string, { refuse = () => false, initial = () => [] }: OrderedPicksOptions<T> = {}): OrderedPicks<T> {
  const [picked, setPicked] = useState<T[]>(initial);
  const isIn = (list: ReadonlyArray<T>, item: T): boolean => list.some((one) => keyOf(one) === keyOf(item));
  const toggle = (item: T) => setPicked((now) => (isIn(now, item) ? now.filter((one) => keyOf(one) !== keyOf(item)) : [...now, item]));
  const pick = useRangePick(keyOf, {
    plain: "toggle",
    onToggle: toggle,
    onRange: (between) => setPicked((now) => [...now, ...between.filter((one) => !refuse(one) && !isIn(now, one))]),
  });
  const click: RangePick<T>["click"] = (item, event, shown) => { if (!refuse(item)) pick.click(item, event, shown); };
  return { picked, setPicked, toggle, click, forget: pick.forget };
}
