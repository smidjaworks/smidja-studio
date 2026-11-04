// The activity rail as the shell holds it: open over the stage or pinned beside it, closed by
// Escape, and how many of the open project's events are new since it was last shown. The log
// dock's open state sits here too, the other title-bar button that opens a surface.

import { useEffect, useState } from "../vendor/hooks.module.js";
import { useKeymap } from "../lib/keymap.js";
import { pref, setPref } from "../lib/prefs.js";
import { useLogErrors } from "../panels/log/log.js";
import { keepSeen, readSeen, seenNow, stored, unseenCount } from "./activity_seen.js";
import type { Seen, Stamped } from "./activity_seen.js";

// Only the pin is remembered (a shared preference); the activity bar itself is closed on every
// start. What counts as new is "since the bar was last open", kept per project folder.
const PIN_PREF = "activity.pinned";
// Where the pin was kept before preferences lived on the server, read when none is there yet.
const PIN_KEY = "asset-workbench:activity-pinned";
// Whether the log dock was left open; its button shows only when settings › log turns it on.
const LOG_PREF = "log.open";

// Closed until asked for: `isOpen` shows it over the stage, `isPinned` docks it beside.
// Closed, the drawer slides out by itself (the shared Drawer's `open`).
export function useActivityRail() {
  const [isOpen, setOpen] = useState(false);
  const [isPinned, setPinned] = useState(() => pref(PIN_PREF, stored(PIN_KEY) === "1"));
  const setPin = (next: boolean) => {
    setPinned(next);
    setPref(PIN_PREF, next, { scope: "global" });
  };
  const hide = () => setOpen(false);
  // Escape closes the drawer; a pinned bar is part of the page and stays.
  useKeymap("shell", { closeActivity: () => hide() }, { active: isOpen && !isPinned, typing: "escape" });
  return {
    isOpen, isPinned, isShown: isPinned || isOpen, setOpen, setPin, hide,
    // Pinned, the button un-docks it; otherwise it opens and closes the drawer.
    toggle: () => {
      if (isPinned) { setPin(false); setOpen(false); } else if (isOpen) hide(); else setOpen(true);
    },
    close: () => { if (isPinned) setPin(false); else hide(); },
    // The rail's pin button: docked becomes a drawer again, and the drawer docks.
    flipPin: () => { setPin(!isPinned); setOpen(false); },
  };
}

export type ActivityRailState = ReturnType<typeof useActivityRail>;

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
