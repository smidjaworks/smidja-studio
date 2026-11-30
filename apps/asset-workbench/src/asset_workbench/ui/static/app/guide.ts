// The guide drawer as the shell holds it (panels/guide_drawer.tsx): where it is open, and whether.
// Anything on the page opens it through lib/guide_link.ts's events: a HelpTip's "read more in the
// guide →", the palette's "open the guide", and help *here* (canvas 2026-11-17, T2): a place's "?"
// (PageHead, PlaceHelp) or F1 from anywhere, the shell keymap's `help`, which open it at the page
// of the place shown, at its step's section in a project's steps (`guideHere`). It shares the
// window's right edge with the history and jobs rails (app/activity.ts): opening the guide closes
// a rail open as a drawer, and a rail opened as a drawer closes the guide. A pinned rail is part
// of the page and stays; the guide hangs over it.

import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { GUIDE_HOME, GUIDE_RUNS, OPEN_GUIDE_EVENT, OPEN_GUIDE_HERE_EVENT, openGuideHere } from "../lib/guide_link.js";
import type { GuidePlace } from "../lib/guide_link.js";
import { useKeymap } from "../lib/keymap.js";
import { JOBS_PLACE, placeItem } from "../lib/route.js";
import type { RailState } from "./activity.js";
import { STEPS, halfOf, placeOfHalf } from "./steps.js";

// Where the guide tells of what is shown: with no game open, its runs (the first sets the app up);
// in a project's steps the step's section (animate, asked for, is the sheet's animations); else
// the page nav.json names for the place; the jobs page, no place of the rail, the shell's *Jobs as a page*.
export function guideHere(place: string, stage: string | null, hasGame: boolean): GuidePlace {
  if (!hasGame) return GUIDE_RUNS;
  if (place === JOBS_PLACE) return { page: "app-shell", anchor: "jobs-as-a-page" };
  if (place === "projects") {
    if (stage === "animate") return { page: "app-animate" };
    const step = STEPS.find((each) => each.id === stage);
    if (step) return step.guide;
  }
  const id = place === "projects" ? placeOfHalf(halfOf(stage) ?? "make") : place;
  return (id && placeItem(id)?.guide) || GUIDE_HOME;
}

// The two ways the drawer is asked to open: at a place named, or here.
function useGuideAsks(openAt: (place: GuidePlace) => void, here: () => GuidePlace): void {
  const latest = useRef({ openAt, here });
  latest.current = { openAt, here };
  useEffect(() => {
    const handleOpen = (event: Event) => latest.current.openAt((event as CustomEvent<GuidePlace>).detail); // the event carries the place
    const handleHere = () => latest.current.openAt(latest.current.here());
    window.addEventListener(OPEN_GUIDE_EVENT, handleOpen);
    window.addEventListener(OPEN_GUIDE_HERE_EVENT, handleHere);
    return () => {
      window.removeEventListener(OPEN_GUIDE_EVENT, handleOpen);
      window.removeEventListener(OPEN_GUIDE_HERE_EVENT, handleHere);
    };
  }, []);
  // F1 from anywhere, a field too (the browser's own help is not opened).
  useKeymap("shell", { help: (event) => { event.preventDefault(); openGuideHere(); } }, { typing: true });
}

export function useGuide(activity: RailState, jobs: RailState, here: () => GuidePlace) {
  const [place, setPlace] = useState<GuidePlace>(GUIDE_HOME);
  const [isOpen, setOpen] = useState(false);
  // How many times it was asked for: the drawer goes back to the section on each.
  const [asked, setAsked] = useState(0);
  const openAt = (next: GuidePlace) => {
    setPlace(next);
    setAsked((count) => count + 1);
    setOpen(true);
    for (const rail of [activity, jobs]) if (!rail.isPinned) rail.hide();
  };
  useGuideAsks(openAt, here);
  const isRailDrawer = (activity.isOpen && !activity.isPinned) || (jobs.isOpen && !jobs.isPinned);
  useEffect(() => { if (isRailDrawer) setOpen(false); }, [isRailDrawer]);
  return { place, isOpen, asked, close: () => setOpen(false) };
}

export type GuideState = ReturnType<typeof useGuide>;
