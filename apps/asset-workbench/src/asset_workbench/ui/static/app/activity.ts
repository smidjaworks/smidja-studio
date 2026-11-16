// The window's two rails as the shell holds them, history (the code's activity rail) and jobs:
// each open over the stage or pinned beside it, closed by
// Escape, and how many of the open project's events are new since it was last shown. The log
// dock's open state sits here too, the other title-bar button that opens a surface.

import { useEffect, useState } from "../vendor/hooks.module.js";
import { useKeymap } from "../lib/keymap.js";
import { pref, setPref } from "../lib/prefs.js";
import { useLogErrors } from "../panels/log/log.js";
import { keepSeen, readSeen, seenNow, stored, unseenCount } from "./activity_seen.js";
import type { Seen, Stamped } from "./activity_seen.js";

// Only a rail's pin is remembered (a shared preference); the rail itself is closed on every
// start. What counts as new in history is "since the bar was last open", kept per project folder.
const PIN_PREF = "activity.pinned";
const JOBS_PIN_PREF = "jobs.pinned";
// Where the pin was kept before preferences lived on the server, read when none is there yet.
const PIN_KEY = "asset-workbench:activity-pinned";
// Whether the log dock was left open; its button shows only when settings › log turns it on.
const LOG_PREF = "log.open";

// One rail's own state: `isOpen` shows it over the stage, `isPinned` docks it beside.
function useRailState(pinPref: string, wasPinned: () => boolean) {
  const [isOpen, setOpen] = useState(false);
  const [isPinned, setPinned] = useState(wasPinned);
  const setPin = (next: boolean) => {
    setPinned(next);
    setPref(pinPref, next, { scope: "global" });
  };
  return { isOpen, isPinned, setOpen, setPin };
}

type RailOwn = ReturnType<typeof useRailState>;

// A rail as the shell uses it, beside the `other` one on the same edge: only one is pinned (a pin
// unpins the other), and only one is open as a drawer (opening one closes the other's drawer;
// with the other pinned, this one shows as a drawer over the page).
// Closed, the drawer slides out by itself (the shared Drawer's `open`).
function railOf(own: RailOwn, other: RailOwn) {
  const { isOpen, isPinned, setOpen, setPin } = own;
  const hide = () => setOpen(false);
  const show = () => { other.setOpen(false); setOpen(true); };
  return {
    isOpen, isPinned, isShown: isPinned || isOpen, setOpen, setPin, hide, show,
    // Pinned, the button un-docks it; otherwise it opens and closes the drawer.
    toggle: () => {
      if (isPinned) { setPin(false); hide(); } else if (isOpen) hide(); else show();
    },
    close: () => { if (isPinned) setPin(false); else hide(); },
    // The rail's pin button: docked becomes a drawer again, and the drawer docks in the other's place.
    flipPin: () => {
      if (!isPinned && other.isPinned) other.setPin(false);
      setPin(!isPinned);
      hide();
    },
  };
}

export type RailState = ReturnType<typeof railOf>;
export type ActivityRailState = RailState;

// The two rails of the window's right edge: history (the code's activity rail) and the jobs bar.
export function useEdgeRails(): { activity: RailState; jobs: RailState } {
  const activity = useRailState(PIN_PREF, () => pref(PIN_PREF, stored(PIN_KEY) === "1"));
  // Both found pinned (preferences written by hand): history keeps the edge.
  const jobs = useRailState(JOBS_PIN_PREF, () => pref(JOBS_PIN_PREF, false) && !pref(PIN_PREF, stored(PIN_KEY) === "1"));
  const isDrawerOpen = (activity.isOpen && !activity.isPinned) || (jobs.isOpen && !jobs.isPinned);
  // Escape closes the drawer; a pinned bar is part of the page and stays.
  useKeymap("shell", { closeActivity: () => { activity.setOpen(false); jobs.setOpen(false); } }, { active: isDrawerOpen, typing: "escape" });
  return { activity: railOf(activity, jobs), jobs: railOf(jobs, activity) };
}

// The log dock, when settings › log turns its button on, and how many errors came since it was open.
export function useLogDock(settings: Answer<"getSettings"> | null) {
  const [isOpen, setOpenNow] = useState(() => pref<boolean>(LOG_PREF, false) === true);
  const setOpen = (next: boolean) => { setOpenNow(next); setPref(LOG_PREF, next, { scope: "global" }); };
  const isShown = settings?.show_log === true;
  const errors: number = useLogErrors(isShown, isOpen);
  return { isOpen, setOpen, isShown, errors };
}

export type LogDockState = ReturnType<typeof useLogDock>;

// How many events are newer than the last time the bar was open for this project.
// A project never seen before starts at zero, not at its whole history.
export function useUnseen(folder: string | null, events: ReadonlyArray<Stamped>, isShown: boolean): number {
  const [seen, setSeen] = useState<Seen>({ key: null, at: null, n: 0 });
  useEffect(() => {
    if (!folder) return;
    setSeen(readSeen(folder));
  }, [folder]);
  useEffect(() => {
    if (!folder || seen.key !== folder || events.length === 0) return;
    if (!isShown && seen.at !== null) return;
    const now = seenNow(events);
    if (now.at !== seen.at || now.n !== seen.n) {
      keepSeen(folder, now);
      setSeen({ key: folder, ...now });
    }
  }, [events, isShown, folder, seen.key, seen.at, seen.n]);
  return seen.key === folder && seen.at !== null ? unseenCount(events, { at: seen.at, n: seen.n }) : 0;
}
