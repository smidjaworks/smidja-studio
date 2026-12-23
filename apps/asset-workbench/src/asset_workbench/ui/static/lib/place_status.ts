// What the place shown says of itself at the window's foot (the status bar's left, desktop look
// canvas 2026-12-04, T5): its count and its selection, "16 to review · 3 selected". A place says
// it while it is drawn (`usePlaceStatus`), and the status bar reads the line (`usePlaceStatusLine`);
// neither knows the other, and the bar knows no place. A place with nothing to say says nothing,
// and the bar's left stays empty. Said by two at once (a place and a page over it), the last one
// drawn wins until it goes.
//
//   usePlaceStatus([tn(waiting, "{n} to review", "{n} to review"), selected > 0 && tn(…)]);

import { useEffect, useState } from "../vendor/hooks.module.js";
import { joined } from "./format.js";
import { createListeners } from "./listeners.js";

type Part = string | false | null | undefined;

const lines = new Map<symbol, string>();
const changes = createListeners();

const lineNow = (): string => [...lines.values()].pop() ?? "";

function say(who: symbol, line: string | null): void {
  if (line) lines.set(who, line);
  else lines.delete(who);
  changes.tell();
}

// Says `parts` (the empty ones left out, joined with " · ") while the caller is drawn.
export function usePlaceStatus(parts: ReadonlyArray<Part>): void {
  const [who] = useState(() => Symbol("place"));
  const line = joined(...parts);
  useEffect(() => { say(who, line); }, [line]);
  useEffect(() => () => say(who, null), []);
}

// The line the place shown says now, "" when it says nothing.
export function usePlaceStatusLine(): string {
  changes.useChanges();
  return lineNow();
}
