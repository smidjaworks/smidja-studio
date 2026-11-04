// What of the activity log is new for a project: the events after what was seen when the bar was
// last open, kept per project folder ("<second>:<n>") as a shared preference, since the browser
// keeps storage per port. Pure, apart from reading and keeping that preference.

import { pref, setPref } from "../lib/prefs.js";

const SEEN_PREF = "activity.seen";
// Where it was kept before preferences lived on the server, read when none is there yet.
const SEEN_KEY = "asset-workbench:activity-seen:";

// Events are stamped to the second, so "what is new" is the events after the last second
// seen plus any extra ones stamped in that same second: `at` is that second, `n` how many
// events carried it when the bar was last open; `at` is null for a project never seen.
export type Seen = { key: string | null; at: number | null; n: number };
// An event of the log; one of a kind this page does not know still carries its stamp.
export type Stamped = { kind: string; at?: unknown };
const stampOf = (event: Stamped): number => Date.parse(event.at as string); // every event is stamped

export function stored(key: string): string | null {
  try {
    return localStorage.getItem(key);
  } catch {
    return null; // storage can be blocked; everything still works for this session
  }
}

// What was seen of `folder`, as it was kept: null when nothing was.
function seenOf(folder: string): string | null {
  const all = pref<Record<string, string> | null>(SEEN_PREF, {});
  return (all && all[folder]) ?? stored(SEEN_KEY + folder);
}

// What was seen of `folder` before, or nothing yet (a project never seen starts at zero).
export function readSeen(folder: string): Seen {
  const was = seenOf(folder);
  const [at, n] = String(was || "").split(":").map(Number);
  return Number.isFinite(at) && Number.isFinite(n) && was != null ? { key: folder, at, n } : { key: folder, at: null, n: 0 };
}

export function keepSeen(folder: string, seen: { at: number; n: number }): void {
  setPref(SEEN_PREF, { ...pref<Record<string, string>>(SEEN_PREF, {}), [folder]: `${seen.at}:${seen.n}` }, { scope: "global" });
}

export function unseenCount(events: ReadonlyArray<Stamped>, seen: { at: number; n: number }): number {
  let newer = 0;
  let same = 0;
  for (const event of events) {
    const at = stampOf(event);
    if (at > seen.at) newer += 1;
    else if (at === seen.at) same += 1;
  }
  return newer + Math.max(0, same - seen.n);
}

// What is seen now: the newest event's second and how many carry it (events come newest first).
export function seenNow(events: ReadonlyArray<Stamped>): { at: number; n: number } {
  const at = stampOf(events[0]) || 0;
  return { at, n: events.filter((event) => stampOf(event) === at).length };
}
