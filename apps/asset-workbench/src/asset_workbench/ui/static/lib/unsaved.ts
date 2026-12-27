// Work that lives only on this page and that a reload would throw away: a catalog form typed into
// and not saved, the steps the story's writer wrote and nobody added yet. Whoever holds such work
// says so here once (`guardUnload`), and while any of them holds some the browser asks before the
// page is reloaded, closed or sent elsewhere. The browser's own question is the only one a page
// may ask then, and it shows only after the page was clicked or typed into.
//
//   guardUnload(() => allSessions().some(isWaiting));
//
// What is typed into a form is held here too, one store a form, so closing the form, or opening
// another thing in between, throws nothing away; never written to the browser's storage (some of
// it is a key):
//
//   const sceneDrafts = createDrafts<SceneForm>();
//   const { draft, set, isUnsaved, forget } = useDraft(sceneDrafts, scene.id, formOf(scene));

import { addressGame } from "./api.js";
import { createListeners } from "./listeners.js";

const holders = new Set<() => boolean>();

export const holdsUnsaved = (): boolean => [...holders].some((holds) => holds());

function askBeforeLeaving(event: BeforeUnloadEvent): void {
  if (!holdsUnsaved()) return;
  event.preventDefault();
  event.returnValue = ""; // what older browsers read as "ask"
}

if (typeof window !== "undefined") window.addEventListener("beforeunload", askBeforeLeaving);

// `holds` answers whether its work would be lost now. Returns how to stop being asked.
export function guardUnload(holds: () => boolean): () => void {
  holders.add(holds);
  return () => { holders.delete(holds); };
}

// Typed changes of one kind of form, by the thing the form is about and the game shown.
export type Drafts<T extends object> = {
  // What was typed for `key` that still differs from `start`, the thing as it is saved now.
  of: (key: string, start: T) => Partial<T>;
  has: (key: string) => boolean;
  // Only what differs from `start` is kept; nothing is when nothing does.
  keep: (key: string, changes: Partial<T>, start: T) => void;
  forget: (key: string) => void;
  // Draws the caller again as anything in the store changes.
  useChanges: () => void;
};

// Values that JSON can say (no Set, no Map): two are the same when their JSON is.
const isSame = (one: unknown, other: unknown): boolean => JSON.stringify(one) === JSON.stringify(other);

function differing<T extends object>(changes: Partial<T>, start: T): Partial<T> {
  const kept: Partial<T> = {};
  for (const field of Object.keys(changes) as (keyof T)[]) {
    if (!isSame(changes[field], start[field])) kept[field] = changes[field];
  }
  return kept;
}

// `asks(kept)`: whether losing this is worth the browser's question; words typed are, a choice made is not.
export function createDrafts<T extends object>({ asks = () => true }: { asks?: (kept: Partial<T>) => boolean } = {}): Drafts<T> {
  const held = new Map<string, Partial<T>>();
  const changes = createListeners();
  const idOf = (key: string): string => `${addressGame() ?? ""}/${key}`;
  guardUnload(() => [...held.values()].some(asks));
  const forget = (key: string): void => { if (held.delete(idOf(key))) changes.tell(); };
  const keep = (key: string, typed: Partial<T>, start: T): void => {
    const kept = differing(typed, start);
    if (!Object.keys(kept).length) return forget(key);
    held.set(idOf(key), kept);
    changes.tell();
  };
  return { of: (key, start) => differing(held.get(idOf(key)) ?? {}, start), has: (key) => held.has(idOf(key)), keep, forget, useChanges: changes.useChanges };
}

export type HeldDraft<T extends object> = {
  // The form as shown: what was typed laid over `start`.
  draft: T;
  // A change, or one worked out from the form as it is by then (an answer that came late).
  set: (change: Partial<T> | ((now: T) => Partial<T>)) => void;
  isUnsaved: boolean;
  // Sent, saved, or put back as it was.
  forget: () => void;
};

// One form's draft in `drafts`, for what it is open on (`key`), over `start`.
export function useDraft<T extends object>(drafts: Drafts<T>, key: string, start: T): HeldDraft<T> {
  drafts.useChanges();
  const typed = drafts.of(key, start);
  const set: HeldDraft<T>["set"] = (change) => {
    const before = drafts.of(key, start);
    drafts.keep(key, { ...before, ...(typeof change === "function" ? change({ ...start, ...before }) : change) }, start);
  };
  return { draft: { ...start, ...typed }, set, isUnsaved: Object.keys(typed).length > 0, forget: () => drafts.forget(key) };
}
