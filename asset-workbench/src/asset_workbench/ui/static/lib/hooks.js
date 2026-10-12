"use strict";

// Small shared hooks: a debounce, the theme toggle, and whether something has scrolled
// away under a fixed header.

import { useEffect, useRef, useState } from "../vendor/hooks.module.js";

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

// True once the element `ref` holds has scrolled up out of its scrolling container, under
// the fixed band `coverRef` holds (its height is taken off the top). `ready` is false while
// the element is not drawn, and the watch starts when it is.
export function useOutOfView(ref, coverRef, ready = true) {
  const [out, setOut] = useState(false);
  useEffect(() => {
    const el = ref.current;
    if (!ready || !el || typeof IntersectionObserver === "undefined") { setOut(false); return undefined; }
    let root = el.parentElement;
    while (root && !/(auto|scroll)/.test(getComputedStyle(root).overflowY)) root = root.parentElement;
    const cover = coverRef && coverRef.current ? coverRef.current.offsetHeight : 0;
    const watch = new IntersectionObserver(([entry]) => {
      const top = (entry.rootBounds ? entry.rootBounds.top : 0);
      // Out of view above, not below: a page scrolled to the top keeps it "in view".
      setOut(!entry.isIntersecting && entry.boundingClientRect.bottom <= top + 1);
    }, { root: root || null, rootMargin: `-${cover}px 0px 0px 0px` });
    watch.observe(el);
    return () => watch.disconnect();
  }, [ready]);
  return out;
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
