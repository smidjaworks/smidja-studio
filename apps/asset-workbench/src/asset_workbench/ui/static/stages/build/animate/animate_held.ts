// The animations being edited and not saved yet, held for the session as pick holds its selection
// (sessionStorage): a reload, or a wrong click on Back, puts them back with their dots in the
// list. They are held per sheet, and let go when the sheet has another number of frames than
// they were made on (their frames would name other pictures), when saved, and when removed.

import { useEffect, useState } from "../../../vendor/hooks.module.js";
import type { Draft, SheetState } from "./animate_model.js";

type Drafts = Record<string, Draft>;

const keyOf = (sheet: string): string => "animate.drafts:" + sheet;

function held(sheet: string, count: number): Drafts {
  try {
    const kept = JSON.parse(sessionStorage.getItem(keyOf(sheet)) || "null") as { count?: unknown; drafts?: unknown } | null;
    if (kept && kept.count === count && kept.drafts && typeof kept.drafts === "object") return kept.drafts as Drafts; // written by hold below
  } catch (error) {
    /* storage can be blocked; the editing matters more */
  }
  return {};
}

function hold(sheet: string, count: number, drafts: Drafts): void {
  try {
    if (Object.keys(drafts).length) sessionStorage.setItem(keyOf(sheet), JSON.stringify({ count, drafts }));
    else sessionStorage.removeItem(keyOf(sheet));
  } catch (error) {
    /* a draft that will not persist is a disappointment, not a stop */
  }
}

// The drafts by animation, starting from what the session holds for the sheet once it is read
// (`onHeld` then: an editor already open is made anew on its draft) and held as they change.
export function useHeldDrafts(sheet: SheetState | null, onHeld: () => void) {
  const [drafts, setDrafts] = useState<Drafts>({});
  const [isRead, setRead] = useState(false);
  const path = sheet ? sheet.sheet : null;
  const count = sheet ? sheet.count : 0;
  useEffect(() => {
    if (!path || isRead) return;
    const before = held(path, count);
    setRead(true);
    if (!Object.keys(before).length) return;
    setDrafts(before);
    onHeld();
  }, [path]);
  useEffect(() => { if (path && isRead) hold(path, count, drafts); }, [drafts, path, isRead]);
  return [drafts, setDrafts] as const;
}
