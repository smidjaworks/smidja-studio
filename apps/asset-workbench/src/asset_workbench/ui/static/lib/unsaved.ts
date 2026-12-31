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

// Typed changes of one kind of form, by the thing the form is about and the game (`game`: the one
// shown, unless said; an answer that comes late names the one its form was in).
export type Drafts<T extends object> = {
  // What was typed for `key` that still differs from `start`, the thing as it is saved now. A list
  // changed is what was put in and taken out, over the list as it is saved now: what another place
  // saved into it since stays.
  of: (key: string, start: T, game?: string) => Partial<T>;
  has: (key: string) => boolean;
  // Only what differs from `start` is kept; nothing is when nothing does.
  keep: (key: string, changes: Partial<T>, start: T, game?: string) => void;
  forget: (key: string, game?: string) => void;
  // Forgets every key `isGone` answers yes for, in the game shown: the things removed with another.
  forgetWhere: (isGone: (key: string) => boolean) => void;
  // What was typed for `key` is `to`'s from now on: the thing has another name.
  move: (key: string, to: string, game?: string) => void;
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

// `from` without the first of each of `gone`: a list may hold two of the same.
function without(from: ReadonlyArray<unknown>, gone: ReadonlyArray<unknown>): unknown[] {
  const left = [...from];
  for (const one of gone) {
    const at = left.findIndex((other) => isSame(one, other));
    if (at >= 0) left.splice(at, 1);
  }
  return left;
}

// `typed`, a list changed from `from`, with what was put into and taken out of `from` where it is
// saved: `now` is the list saved by this time.
function overSaved(typed: ReadonlyArray<unknown>, from: ReadonlyArray<unknown>, now: ReadonlyArray<unknown>): unknown[] {
  if (isSame(from, now)) return [...typed];
  const added = without(without(now, from), without(typed, from));
  return [...without(typed, without(from, now)), ...added];
}

// What was typed, and the lists it was changed from, as they were saved then.
type Held<T> = { typed: Partial<T>; from: Partial<T> };

function typedOver<T extends object>({ typed, from }: Held<T>, start: T): Partial<T> {
  const over: Partial<T> = { ...typed };
  for (const field of Object.keys(from) as (keyof T)[]) {
    const [list, before, now] = [typed[field], from[field], start[field]];
    if (Array.isArray(list) && Array.isArray(before) && Array.isArray(now)) over[field] = overSaved(list, before, now) as T[keyof T];
  }
  return differing(over, start);
}

const listsOf = <T extends object>(kept: Partial<T>, start: T): Partial<T> =>
  Object.fromEntries(Object.keys(kept).filter((field) => Array.isArray(start[field as keyof T])).map((field) => [field, start[field as keyof T]])) as Partial<T>;

const shownGame = (): string => addressGame() ?? "";

// `asks(kept)`: whether losing this is worth the browser's question; words typed are, a choice made is not.
export function createDrafts<T extends object>({ asks = () => true }: { asks?: (kept: Partial<T>) => boolean } = {}): Drafts<T> {
  const held = new Map<string, Held<T>>();
  const changes = createListeners();
  const idOf = (key: string, game: string = shownGame()): string => `${game}/${key}`;
  guardUnload(() => [...held.values()].some(({ typed }) => asks(typed)));
  const forget: Drafts<T>["forget"] = (key, game) => { if (held.delete(idOf(key, game))) changes.tell(); };
  const forgetWhere: Drafts<T>["forgetWhere"] = (isGone) => {
    const inGame = idOf("");
    const gone = [...held.keys()].filter((id) => id.startsWith(inGame) && isGone(id.slice(inGame.length)));
    gone.forEach((id) => held.delete(id));
    if (gone.length) changes.tell();
  };
  const move: Drafts<T>["move"] = (key, to, game) => {
    const kept = held.get(idOf(key, game));
    if (!kept) return;
    held.delete(idOf(key, game));
    held.set(idOf(to, game), kept);
    changes.tell();
  };
  const keep: Drafts<T>["keep"] = (key, changed, start, game) => {
    const typed = differing(changed, start);
    if (!Object.keys(typed).length) return forget(key, game);
    held.set(idOf(key, game), { typed, from: listsOf(typed, start) });
    changes.tell();
  };
  const of: Drafts<T>["of"] = (key, start, game) => {
    const kept = held.get(idOf(key, game));
    return kept ? typedOver(kept, start) : {};
  };
  return { of, has: (key) => held.has(idOf(key)), keep, forget, forgetWhere, move, useChanges: changes.useChanges };
}

// A thing that may be removed or renamed at a place that knows nothing of the forms about it: a frame
// set by the dialogs every place shares, an area with the backgrounds that go with it. Who removed it
// tells; a store of drafts about such things listens, so nothing typed for one that is gone is held,
// and asked about.
export type Owner = { kind: "area"; id: string } | { kind: "set"; id: string; now?: string; game?: string };
const ownerListeners = new Set<(owner: Owner) => void>();
export const onOwnerGone = (hear: (owner: Owner) => void): void => { ownerListeners.add(hear); };
// `now`, for one renamed: what it is called from now on; `game`: whose it is, when not the one shown.
export const tellOwnerGone = (owner: Owner): void => ownerListeners.forEach((hear) => hear(owner));

export type HeldDraft<T extends object> = {
  // The form as shown: what was typed laid over `start`.
  draft: T;
  // A change, or one worked out from the form as it is by then (an answer that came late).
  set: (change: Partial<T> | ((now: T) => Partial<T>)) => void;
  isUnsaved: boolean;
  // Sent, saved, or put back as it was.
  forget: () => void;
};

// One form's draft in `drafts`, for what it is open on (`key`), over `start`. Its `set` and `forget`
// stay with the game it was drawn in: an answer it asked for may come once another game is shown.
export function useDraft<T extends object>(drafts: Drafts<T>, key: string, start: T): HeldDraft<T> {
  drafts.useChanges();
  const game = shownGame();
  const typed = drafts.of(key, start, game);
  const set: HeldDraft<T>["set"] = (change) => {
    const before = drafts.of(key, start, game);
    drafts.keep(key, { ...before, ...(typeof change === "function" ? change({ ...start, ...before }) : change) }, start, game);
  };
  return { draft: { ...start, ...typed }, set, isUnsaved: Object.keys(typed).length > 0, forget: () => drafts.forget(key, game) };
}
