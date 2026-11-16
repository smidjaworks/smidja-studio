// The guide drawer as the shell holds it (panels/guide_drawer.tsx): where it is open, and whether.
// Anything on the page opens it through lib/guide_link.ts's event: a HelpTip's "read more in the
// guide →", the palette's "open the guide". It shares the window's right edge with the history and
// jobs rails (app/activity.ts): opening the guide closes a rail open as a drawer, and a rail opened
// as a drawer closes the guide. A pinned rail is part of the page and stays; the guide hangs over it.

import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { GUIDE_HOME, OPEN_GUIDE_EVENT } from "../lib/guide_link.js";
import type { GuidePlace } from "../lib/guide_link.js";
import type { RailState } from "./activity.js";

export function useGuide(activity: RailState, jobs: RailState) {
  const [place, setPlace] = useState<GuidePlace>(GUIDE_HOME);
  const [isOpen, setOpen] = useState(false);
  // How many times it was asked for: the drawer goes back to the section on each.
  const [asked, setAsked] = useState(0);
  const rails = useRef({ activity, jobs });
  rails.current = { activity, jobs };
  useEffect(() => {
    const handleOpen = (event: Event) => {
      setPlace((event as CustomEvent<GuidePlace>).detail); // the event carries the place
      setAsked((count) => count + 1);
      setOpen(true);
      for (const rail of [rails.current.activity, rails.current.jobs]) if (!rail.isPinned) rail.hide();
    };
    window.addEventListener(OPEN_GUIDE_EVENT, handleOpen);
    return () => window.removeEventListener(OPEN_GUIDE_EVENT, handleOpen);
  }, []);
  const isRailDrawer = (activity.isOpen && !activity.isPinned) || (jobs.isOpen && !jobs.isPinned);
  useEffect(() => { if (isRailDrawer) setOpen(false); }, [isRailDrawer]);
  return { place, isOpen, asked, close: () => setOpen(false) };
}

export type GuideState = ReturnType<typeof useGuide>;
