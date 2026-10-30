"use strict";

// Hooks the stages share: a debounce, the knob pattern every
// settings-driven stage follows, the undo history pick and animate keep, and
// the loop every player runs.

import { useEffect, useRef, useState } from "../../vendor/hooks.module.js";
import { useKeymap } from "../../lib/keymap.js";

// A loop over `count` frames: `at` moves on after `msOf(at)` ms (20 at the
// least, 100 when it says nothing) while `playing`. `step(by)` pauses and moves
// one either way, around the ends. Animate, compose, the sheet player and the
// picks tray all play with it.
export function usePlayer(count, msOf, { playing: start = true } = {}) {
  const [at, setAt] = useState(0);
  const [playing, setPlaying] = useState(start);
  const ms = count ? Math.max(20, msOf(Math.min(at, count - 1)) || 100) : 0;
  useEffect(() => {
    if (!playing || count < 2) return undefined;
    const timer = setTimeout(() => setAt((i) => (i + 1) % count), ms);
    return () => clearTimeout(timer);
  }, [playing, at, count, ms]);
  const step = (by) => {
    setPlaying(false);
    setAt((i) => (i + by + count) % count);
  };
  return { at, setAt, playing, setPlaying, toggle: () => setPlaying((p) => !p), step };
}

// A call the page wants soon but not on every keystroke: retuning a layout,
// re-timing an animation. The latest callback is the one that fires, so a
// closure over fresh state is safe to pass on every render.
/**
 * @template {(...args: any[]) => void} F
 * @param {F} callback
 * @param {number} ms
 * @returns {(...args: Parameters<F>) => void}
 */
export function useDebounced(callback, ms) {
  const timer = useRef(/** @type {ReturnType<typeof setTimeout> | undefined} */ (undefined));
  const latest = useRef(callback);
  latest.current = callback;
  return (...args) => {
    clearTimeout(timer.current);
    timer.current = setTimeout(() => latest.current(...args), ms);
  };
}

// A host that remembers choices across reloads sets window.SPRITE_PREF_STORE
// to {get(key, {global}), set(key, value, {global})}; without one, a stage starts on its defaults.
function prefStore() {
  return (typeof window !== "undefined" && window.SPRITE_PREF_STORE) || null;
}

// `defaults` with what the host remembers under `key` laid over it: only the
// names the defaults have, and only values of the same type (a number knob
// also takes the text its field held), so a knob that was renamed or retyped
// falls back rather than reaching the server.
// `global` for how things are looked at (a zoom): every project shares it (audit canvas
// 2026-10-23, 6A); what is made stays the project's.
export function remembered(key, defaults, { global = false } = {}) {
  return layOver(defaults, key ? prefStore()?.get(key, { global }) : null);
}

export function layOver(defaults, saved) {
  if (!saved || typeof saved !== "object" || Array.isArray(saved)) return defaults;
  const merged = { ...defaults };
  for (const [name, value] of Object.entries(saved)) {
    if (!(name in defaults)) continue;
    const want = defaults[name];
    // Number fields hold text while typed in, so a number knob takes either.
    const numeric = typeof want === "number" && (typeof value === "string" || typeof value === "number");
    const same = want === null || numeric || (Array.isArray(want) ? Array.isArray(value) : typeof value === typeof want);
    if (same) merged[name] = value;
  }
  return merged;
}

export function remember(key, value, { global = false } = {}) {
  if (key) prefStore()?.set(key, value, { global });
}

// A stage's knobs: the values as the fields hold them (strings for number
// fields, so an empty one can mean "auto"), a setter that stores one value
// and tells onChange the whole set a moment later, and the raw setter for
// when the server hands the knobs back. With `initial`, onChange also hears
// the starting knobs once on mount. With `key`, they start from what the host
// remembers under it, and each one set is remembered.
export function useKnobs(defaults, onChange, { ms = 250, initial = false, key = null } = {}) {
  const [knobs, setKnobs] = useState(() => remembered(key, defaults));
  const notify = useDebounced(onChange, ms);
  useEffect(() => {
    if (initial) notify(knobs);
  }, []);
  const set = (name, value) => {
    const next = { ...knobs, [name]: value };
    setKnobs(next);
    remember(key, next);
    notify(next);
  };
  return { knobs, set, setKnobs, notify };
}

// ---- undo ---------------------------------------------------------------

// What a page looked like before each change, oldest first, and what undo
// stepped back over. The page keeps its own state as the present: it hands
// `record` the state it is about to leave, and `undo`/`redo` the state it
// holds now, and gets back the one to show. Edit keeps its own, per frame
// and in ops, because its states are pixels.
//
// `limit` caps past and future together: a record drops the future and then
// the oldest past, and undo and redo only move a state from one to the other.
// Changes sharing a `group` within `mergeMs` of the last one are one step, so
// a slider dragged or a number typed undoes in one go; undo and redo end the
// group, so the next change is a step of its own.
export function createHistory({ limit = 100, mergeMs = 500 } = {}) {
  const cap = Math.max(1, Math.floor(limit));
  let past = [];
  let future = [];
  let group = null;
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

// One history for the life of the component, emptied whenever `resetKey`
// changes (a new revision of the frames makes the old states meaningless).
export function useHistory(resetKey, options) {
  const history = useRef(null);
  if (!history.current) history.current = createHistory(options);
  useEffect(() => () => history.current.clear(), [resetKey]);
  return history.current;
}

// Ctrl+Z steps back, Ctrl+Shift+Z or Ctrl+Y forward, anywhere on the page but
// in a field, whose own undo is the one wanted there. The latest callbacks are
// the ones called, so they may close over fresh state.
// The undo and redo actions a stage's keymap scope declares (keymap.js), and their keys.
export const UNDO_ACTIONS = {
  undo: { keys: ["ctrl+z"], label: "undo" },
  redo: { keys: ["ctrl+shift+z", "ctrl+y"], label: "redo", hint: false },
};
export function useUndoKeys(undo, redo, scope) {
  useKeymap(scope, {
    undo: (event) => { event.preventDefault(); undo(); },
    redo: (event) => { event.preventDefault(); redo(); },
  });
}
