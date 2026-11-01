// @ts-check
"use strict";

// Small shared hooks: a debounce, a server answer that follows its inputs, a popover closed by a press
// outside it, a check run again when the tab comes back, rows dragged into another order, the theme and
// dark mode, whether something has scrolled away under a fixed header, and a long list drawn a batch
// at a time.

import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { pref, setPref } from "./prefs.js";
import { w } from "./i18n.js";

// A call the page wants soon but not on every keystroke. The latest callback
// is the one that fires, so a closure over fresh state is safe to pass every
// render.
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

// What `ask()` answers, asked again whenever `deps` change: after `delay` ms of quiet when one is
// given (a search being typed), and an answer to an older ask is dropped, so a slow one never
// overwrites a newer one. `ask` may return null to ask nothing this time (the answer stays).
// Returns [answer, setAnswer, reload]; `initial` until the first answer; `onError` hears a failure;
// `reload()` asks again now (after a change the page made itself). `empty`, when given, is the
// answer while nothing is asked and after a failure, so nothing an older input answered lingers.
/**
 * @template T
 * @param {() => Promise<T> | null | undefined | false} ask
 * @param {ReadonlyArray<unknown>} deps
 * @param {{ delay?: number, onError?: ((error: Error) => void) | null, initial?: T | null, empty?: T | null }} [options]
 * @returns {[T | null, StateSetter<T | null>, () => void]}
 */
export function useAnswer(ask, deps, { delay = 0, onError = null, initial = null, empty } = {}) {
  const [answer, setAnswer] = useState(/** @type {T | null} */ (initial));
  const [asked, setAsked] = useState(0);
  useEffect(() => {
    let current = true;
    const run = () => {
      const asked = ask();
      const clear = empty !== undefined;
      if (!asked) { if (clear) setAnswer(empty); return; }
      asked.then((value) => current && setAnswer(value)).catch((error) => {
        if (!current) return;
        if (clear) setAnswer(empty);
        if (onError) onError(error);
      });
    };
    const timer = delay ? setTimeout(run, delay) : undefined;
    if (!delay) run();
    return () => {
      current = false;
      clearTimeout(timer);
    };
  }, [...deps, asked]);
  return [answer, setAnswer, () => setAsked((n) => n + 1)];
}

// `onAway()` on a press anywhere but inside the element `ref` holds, while `active` (a popover is
// open). Listened on pointerdown, so a press that opens something else closes this first, and the
// newest `onAway` is the one called.
/**
 * @param {{ current: Element | null }} ref
 * @param {() => void} onAway
 * @param {boolean} [active]
 */
export function useClickAway(ref, onAway, active = true) {
  const latest = useRef(onAway);
  latest.current = onAway;
  useEffect(() => {
    if (!active) return undefined;
    const away = (/** @type {Event} */ e) => {
      const el = ref.current;
      if (!(el && e.target instanceof Node && el.contains(e.target))) latest.current();
    };
    document.addEventListener("pointerdown", away);
    return () => document.removeEventListener("pointerdown", away);
  }, [active]);
}

// `check()` again when the tab is shown after being hidden: a health poll that paused while the
// page was away asks at once instead of waiting out its timer.
/** @param {() => void} check */
export function useRecheckOnVisible(check) {
  useEffect(() => {
    const shown = () => { if (!document.hidden) check(); };
    document.addEventListener("visibilitychange", shown);
    return () => document.removeEventListener("visibilitychange", shown);
  }, [check]);
}

// Rows dragged into another order within one group (the HTML drag events): `onDrop(group, from, to)`
// takes positions in the order shown. Answers `drag(group, at)` for each row: `over` says the row is
// the drop target, and `start`, `hover`, `drop`, `end` go on its onDragStart, onDragOver, onDrop
// and onDragEnd.
/**
 * @param {(group: string, from: number, to: number) => void} onDrop
 * @returns {(group: string, at: number) => { over: boolean, start: (e: DragEvent) => void, hover: (e: DragEvent) => void, drop: (e: DragEvent) => void, end: () => void }}
 */
export function useReorderDrag(onDrop) {
  const [state, setState] = useState(/** @type {{ group: string, from: number, over: number } | null} */ (null));
  return (group, at) => ({
    over: !!state && state.group === group && state.over === at && state.from !== at,
    start: (e) => {
      if (e.dataTransfer) { e.dataTransfer.effectAllowed = "move"; e.dataTransfer.setData("text/plain", String(at)); }
      setState({ group, from: at, over: at });
    },
    hover: (e) => { if (state?.group !== group) return; e.preventDefault(); if (state.over !== at) setState({ ...state, over: at }); },
    drop: (e) => { e.preventDefault(); if (state?.group === group && state.from !== at) onDrop(group, state.from, at); setState(null); },
    end: () => setState(null),
  });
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
export function scroller(el) {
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
  useNearEnd(sentinelRef, more, limit < count, [limit, count]);
  return { limit, more, sentinelRef, held: Math.max(0, count - limit) };
}

// `more()` whenever the element `ref` holds (a sentinel after the last item drawn) scrolls within
// 600px of the bottom of its scrolling container, while `active`. Watched again when `deps`
// change (every render when none are given), so a batch that left it in view asks for the next.
export function useNearEnd(ref, more, active, deps) {
  useEffect(() => {
    const el = ref.current;
    if (!active || !el || typeof IntersectionObserver === "undefined") return undefined;
    const watch = new IntersectionObserver(([entry]) => { if (entry.isIntersecting) more(); },
      { root: scroller(el), rootMargin: "0px 0px 600px 0px" });
    watch.observe(el);
    return () => watch.disconnect();
  }, deps);
}

// The look is two choices: the everyday theme, picked in settings (plum dusk or light), and
// dark mode, the title bar's switch, which shows the dark theme over it while on.
// <html data-theme> carries the one painted: "dusk", "light" or "dark".
export const THEMES = [["dusk", w("plum dusk")], ["light", w("light")]];
const THEME_KEY = "asset-workbench:theme";
const EVERYDAY_PREF = "theme";
const DARK_PREF = "dark_mode";

const painted = ({ everyday, dark }) => (dark ? "dark" : everyday);

// Until the server's choices are read, what index.html painted from this port's storage.
const shown = typeof document !== "undefined" ? document.documentElement.dataset.theme : "dusk";
let look = { everyday: shown === "light" ? "light" : "dusk", dark: shown === "dark" };
const watchers = new Set();

function paintTheme() {
  const theme = painted(look);
  document.documentElement.dataset.theme = theme;
  try {
    // index.html reads this before the stylesheet paints; the server's copy is the truth.
    localStorage.setItem(THEME_KEY, theme);
  } catch (error) {
    /* storage can be blocked; the switch still applies for this load */
  }
  watchers.forEach((watch) => watch(look));
}

// The look chosen last, wherever the page was served from: index.html painted what this
// port's storage held, which a new port does not have. Before plum dusk, "theme" was
// "dark" or "light", so a saved dark with no dark-mode choice is dark mode on.
export function applyRememberedTheme() {
  const saved = pref(EVERYDAY_PREF, null);
  look = {
    everyday: saved === "light" ? "light" : "dusk",
    dark: pref(DARK_PREF, saved === "dark", (on) => typeof on === "boolean"),
  };
  if (painted(look) !== document.documentElement.dataset.theme) paintTheme();
}

// The look and its two setters, shared by the title bar and settings. Picking an everyday
// theme shows it, so it turns dark mode off.
export function useTheme() {
  const [now, setNow] = useState(look);
  useEffect(() => {
    watchers.add(setNow);
    setNow(look);
    return () => watchers.delete(setNow);
  }, []);
  const toggleDark = () => {
    look = { ...look, dark: !look.dark };
    setPref(DARK_PREF, look.dark, { scope: "global" });
    paintTheme();
  };
  const setEveryday = (everyday) => {
    look = { everyday, dark: false };
    setPref(EVERYDAY_PREF, everyday, { scope: "global" });
    setPref(DARK_PREF, false, { scope: "global" });
    paintTheme();
  };
  return { ...now, theme: painted(now), toggleDark, setEveryday };
}
