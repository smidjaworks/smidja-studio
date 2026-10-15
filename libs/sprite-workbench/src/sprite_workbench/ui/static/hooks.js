"use strict";

// Hooks the stages share: a debounce, and the knob pattern every
// settings-driven stage follows.

import { useEffect, useRef, useState } from "./vendor/hooks.module.js";

// A call the page wants soon but not on every keystroke: retuning a layout,
// re-timing an animation. The latest callback is the one that fires, so a
// closure over fresh state is safe to pass on every render.
export function useDebounced(callback, ms) {
  const timer = useRef(null);
  const latest = useRef(callback);
  latest.current = callback;
  return (...args) => {
    clearTimeout(timer.current);
    timer.current = setTimeout(() => latest.current(...args), ms);
  };
}

// A host that remembers choices across reloads sets window.SPRITE_PREF_STORE
// to {get(key), set(key, value)}; without one, a stage starts on its defaults.
function prefStore() {
  return (typeof window !== "undefined" && window.SPRITE_PREF_STORE) || null;
}

// `defaults` with what the host remembers under `key` laid over it: only the
// names the defaults have, and only values of the same type (a number knob
// also takes the text its field held), so a knob that was renamed or retyped
// falls back rather than reaching the server.
export function remembered(key, defaults) {
  return layOver(defaults, key ? prefStore()?.get(key) : null);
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

export function remember(key, value) {
  if (key) prefStore()?.set(key, value);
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
