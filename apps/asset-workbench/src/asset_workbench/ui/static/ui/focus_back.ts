// Taking the focus into something as it shows and giving it back as it goes: a Drawer's and a
// ContextMenu's.

import type { RefObject } from "preact";
import { useEffect } from "../vendor/hooks.module.js";

// While `isActive`, `box` holds the focus (taken with preventScroll: without it the browser
// scrolls a clipped holder to a box still off screen); as it ends, the focus goes back to what
// had it before, unless it has meanwhile moved on outside the box.
export function useFocusInAndBack(box: RefObject<HTMLElement | null>, isActive: boolean): void {
  useEffect(() => {
    if (!isActive) return;
    const before = document.activeElement as HTMLElement | null;
    box.current?.focus({ preventScroll: true });
    return () => {
      const now = document.activeElement;
      const isInside = !now || now === document.body || Boolean(box.current?.contains(now));
      if (isInside && before && before !== document.body && before.isConnected) before.focus({ preventScroll: true });
    };
  }, [isActive]);
}
