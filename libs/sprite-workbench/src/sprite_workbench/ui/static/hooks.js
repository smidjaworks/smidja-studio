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

// A stage's knobs: the values as the fields hold them (strings for number
// fields, so an empty one can mean "auto"), a setter that stores one value
// and tells onChange the whole set a moment later, and the raw setter for
// when the server hands the knobs back. With `initial`, onChange also hears
// the defaults once on mount.
export function useKnobs(defaults, onChange, { ms = 250, initial = false } = {}) {
  const [knobs, setKnobs] = useState(defaults);
  const notify = useDebounced(onChange, ms);
  useEffect(() => {
    if (initial) notify(defaults);
  }, []);
  const set = (name, value) => {
    const next = { ...knobs, [name]: value };
    setKnobs(next);
    notify(next);
  };
  return { knobs, set, setKnobs, notify };
}
