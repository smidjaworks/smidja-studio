"use strict";

// Small shared hooks: a debounce and the theme toggle.

import { useRef, useState } from "../vendor/hooks.module.js";

// A call the page wants soon but not on every keystroke. The latest callback
// is the one that fires, so a closure over fresh state is safe to pass every
// render.
export function useDebounced(callback, ms) {
  const timer = useRef(null);
  const latest = useRef(callback);
  latest.current = callback;
  return (...args) => {
    clearTimeout(timer.current);
    timer.current = setTimeout(() => latest.current(...args), ms);
  };
}

const THEME_KEY = "asset-workbench:theme";

// index.html sets data-theme on <html> before paint, so the initial read here
// just picks up what is already there.
export function useTheme() {
  const [theme, setTheme] = useState(
    () => (document.documentElement.dataset.theme === "light" ? "light" : "dark")
  );
  const toggle = () => {
    const next = theme === "dark" ? "light" : "dark";
    document.documentElement.dataset.theme = next;
    try {
      localStorage.setItem(THEME_KEY, next);
    } catch (error) {
      /* storage can be blocked; the switch still applies for this load */
    }
    setTheme(next);
  };
  return [theme, toggle];
}
