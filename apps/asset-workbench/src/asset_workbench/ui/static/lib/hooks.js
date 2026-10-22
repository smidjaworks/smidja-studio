"use strict";

// Small shared hooks: a debounce, a server answer that follows its inputs, the theme toggle,
// whether something has scrolled away under a fixed header, and a long list drawn a batch at a time.

import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { pref, setPref } from "./prefs.js";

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

// What `ask()` answers, asked again whenever `deps` change: after `delay` ms of quiet when one is
// given (a search being typed), and an answer to an older ask is dropped, so a slow one never
// overwrites a newer one. `ask` may return null to ask nothing this time (the answer stays).
// Returns [answer, setAnswer]; `initial` until the first answer; `onError` hears a failure.
export function useAnswer(ask, deps, { delay = 0, onError = null, initial = null } = {}) {
  const [answer, setAnswer] = useState(initial);
  useEffect(() => {
    let current = true;
    const run = () => {
      const asked = ask();
      if (asked) asked.then((value) => current && setAnswer(value)).catch((error) => current && onError && onError(error));
    };
    const timer = delay ? setTimeout(run, delay) : null;
    if (!delay) run();
    return () => {
      current = false;
      clearTimeout(timer);
    };
  }, deps);
  return [answer, setAnswer];
}

// True once the element `ref` holds has scrolled up out of its scrolling container, under
// the fixed band `coverRef` holds (its height is taken off the top). `ready` is false while
// the element is not drawn, and the watch starts when it is.
export function useOutOfView(ref, coverRef, ready = true) {
  const [out, setOut] = useState(false);
  useEffect(() => {
    const el = ref.current;
    if (!ready || !el || typeof IntersectionObserver === "undefined") { setOut(false); return undefined; }
    const root = scroller(el);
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

// The nearest ancestor that scrolls, which an IntersectionObserver watches against.
function scroller(el) {
  let root = el && el.parentElement;
  while (root && !/(auto|scroll)/.test(getComputedStyle(root).overflowY)) root = root.parentElement;
  return root || null;
}

// A long list drawn `step` at a time: `limit` is how many to draw, `more()` adds a batch,
// and the element `sentinelRef` is put on (after the last one drawn) adds the next batch
// on its own when it scrolls near the bottom of the view. Everything that works on the
// whole list -- filters, counts, keep shown -- still has it; only drawing is held back.
export function useProgressive(count, step = 96) {
  const [limit, setLimit] = useState(step);
  const sentinelRef = useRef(null);
  const more = () => setLimit((now) => now + step);
  useEffect(() => {
    const el = sentinelRef.current;
    if (!el || limit >= count || typeof IntersectionObserver === "undefined") return undefined;
    const watch = new IntersectionObserver(([entry]) => { if (entry.isIntersecting) more(); },
      { root: scroller(el), rootMargin: "0px 0px 600px 0px" });
    watch.observe(el);
    return () => watch.disconnect();
  }, [limit, count]);
  return { limit, more, sentinelRef, held: Math.max(0, count - limit) };
}

const THEME_KEY = "asset-workbench:theme";
const THEME_PREF = "theme";

function paintTheme(theme) {
  document.documentElement.dataset.theme = theme;
  try {
    // index.html reads this before the stylesheet paints; the server's copy is the truth.
    localStorage.setItem(THEME_KEY, theme);
  } catch (error) {
    /* storage can be blocked; the switch still applies for this load */
  }
}

// The theme chosen last, wherever the page was served from: index.html painted
// what this port's storage held, which a new port does not have.
export function applyRememberedTheme() {
  const theme = pref(THEME_PREF, null, (t) => t === "light" || t === "dark");
  if (theme && theme !== document.documentElement.dataset.theme) paintTheme(theme);
}

// index.html sets data-theme on <html> before paint, so the initial read here
// just picks up what is already there.
export function useTheme() {
  const [theme, setTheme] = useState(
    () => (document.documentElement.dataset.theme === "light" ? "light" : "dark")
  );
  const toggle = () => {
    const next = theme === "dark" ? "light" : "dark";
    paintTheme(next);
    setPref(THEME_PREF, next, { scope: "global" });
    setTheme(next);
  };
  return [theme, toggle];
}
