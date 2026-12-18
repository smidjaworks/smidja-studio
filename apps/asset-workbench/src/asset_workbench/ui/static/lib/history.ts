// The undo history a page keeps of its own state (pick, animate, compose): what it looked like
// before each change, oldest first, and what undo stepped back over; and the keys that step
// through it. It sits in lib/ so any layer may keep one (it came from the build stages'
// stage_hooks); the board and the level editor keep theirs in one too. Edit keeps its own, per
// frame and in ops, because its states are pixels.

import { useEffect, useRef } from "../vendor/hooks.module.js";
import { useKeymap } from "./keymap.js";
import { w } from "./i18n.js";

export type History<S> = {
  record(before: S, key?: string | null): void;
  undo(present: S): S | undefined;
  // The state the next undo goes back to, left where it is (undefined with nothing to undo).
  peek(): S | undefined;
  redo(present: S): S | undefined;
  clear(): void;
  readonly canUndo: boolean;
  readonly canRedo: boolean;
  readonly size: { past: number; future: number };
};

export type HistoryOptions = { limit?: number; mergeMs?: number };

// The page keeps its own state as the present: it hands `record` the state it is about to
// leave, and `undo`/`redo` the state it holds now, and gets back the one to show.
//
// `limit` caps past and future together: a record drops the future and then the oldest past,
// and undo and redo only move a state from one to the other. Changes sharing a `group` within
// `mergeMs` of the last one are one step, so a slider dragged or a number typed undoes in one
// go; undo and redo end the group, so the next change is a step of its own.
export function createHistory<S = unknown>({ limit = 100, mergeMs = 500 }: HistoryOptions = {}): History<S> {
  const cap = Math.max(1, Math.floor(limit));
  let past: S[] = [];
  let future: S[] = [];
  let group: string | null = null;
  let at = 0;
  return {
    record(before, key = null) {
      const now = Date.now();
      const merging = key !== null && key === group && now - at < mergeMs && past.length > 0;
      group = key;
      at = now;
      future = [];
      if (merging) return;
      past.push(before);
      if (past.length > cap) past.splice(0, past.length - cap);
    },
    undo(present) {
      group = null;
      if (!past.length) return undefined;
      future.push(present);
      return past.pop();
    },
    peek() {
      return past[past.length - 1];
    },
    redo(present) {
      group = null;
      if (!future.length) return undefined;
      past.push(present);
      return future.pop();
    },
    clear() {
      past = [];
      future = [];
      group = null;
    },
    get canUndo() {
      return past.length > 0;
    },
    get canRedo() {
      return future.length > 0;
    },
    get size() {
      return { past: past.length, future: future.length };
    },
  };
}

// One history for the life of the component, emptied whenever `resetKey` changes (a new
// revision of the frames makes the old states meaningless).
export function useHistory<S = unknown>(resetKey: unknown, options?: HistoryOptions): History<S> {
  const history = useRef<History<S> | null>(null);
  if (!history.current) history.current = createHistory<S>(options);
  const made = history.current;
  useEffect(() => () => made.clear(), [resetKey]);
  return made;
}

// The undo and redo actions a stage's keymap scope declares (keymap.js), and their keys.
export const UNDO_ACTIONS = {
  undo: { keys: ["ctrl+z"], label: w("undo") },
  redo: { keys: ["ctrl+shift+z", "ctrl+y"], label: w("redo"), hint: false },
};

// Ctrl+Z steps back, Ctrl+Shift+Z or Ctrl+Y forward, anywhere on the page but in a field, whose
// own undo is the one wanted there. The latest callbacks are the ones called, so they may close
// over fresh state.
export function useUndoKeys(undo: () => void, redo: () => void, scope: string): void {
  useKeymap(scope, {
    undo: (event: KeyboardEvent) => { event.preventDefault(); undo(); },
    redo: (event: KeyboardEvent) => { event.preventDefault(); redo(); },
  });
}
