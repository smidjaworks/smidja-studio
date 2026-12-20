// Taking the focus into something as it shows and giving it back as it goes: the one hook of a
// Dialog, a full-size viewer (shared/viewer_shell.tsx), a Drawer and a ContextMenu.

import type { RefObject } from "preact";
import { useEffect, useRef } from "../vendor/hooks.module.js";

type FocusInOptions = {
  // leave the focus where it is when something inside already took it as it showed (an autoFocus
  // field, a question's yes): a dialog's
  keepInside?: boolean;
};

// While `isActive`, `box` holds the focus (taken with preventScroll: without it the browser
// scrolls a clipped holder to a box still off screen); as it ends, the focus goes back to what
// had it before, unless it has meanwhile moved on outside the box.
//
// What had it is read as the box renders, not in the effect: a child's effects (an autoFocus field,
// a yes focused in a layout effect) run before this one and would be taken for the opener.
export function useFocusInAndBack(box: RefObject<HTMLElement | null>, isActive: boolean, { keepInside = false }: FocusInOptions = {}): void {
  const opener = useOpenerAtRender(isActive);
  useEffect(() => {
    if (!isActive) return;
    const holder = box.current;
    const before = openerStillThere(opener.current, holder);
    if (!(keepInside && holder?.contains(document.activeElement))) holder?.focus({ preventScroll: true });
    return () => {
      const now = document.activeElement;
      const isInside = !now || now === document.body || Boolean(box.current?.contains(now));
      if (isInside && before && before !== document.body && before.isConnected) before.focus({ preventScroll: true });
    };
  }, [isActive]);
}

// The element that had the focus when `isActive` last turned on, read during that render.
function useOpenerAtRender(isActive: boolean): { current: HTMLElement | null } {
  const opener = useRef<HTMLElement | null>(null);
  const wasActive = useRef(false);
  if (isActive && !wasActive.current) opener.current = document.activeElement as HTMLElement | null;
  wasActive.current = isActive;
  return opener;
}

// The opener, or, when it went in the same render (a menu's row that opened this dialog, its
// menu giving the focus back as it closed), what has the focus now if that is outside the box.
function openerStillThere(opener: HTMLElement | null, holder: HTMLElement | null): HTMLElement | null {
  if (opener?.isConnected && !holder?.contains(opener)) return opener;
  const now = document.activeElement as HTMLElement | null;
  return now && !holder?.contains(now) ? now : null;
}
