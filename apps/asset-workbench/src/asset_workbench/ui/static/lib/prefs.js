"use strict";

// The choices the page remembers (the last image size, the gallery's sort, a stage's
// knobs), kept by the server in two files: one every project shares and one in the open
// project. A read takes the project's value, then the shared one, then the code's default;
// a choice made goes to both, so a project that never chose starts on the last one made
// anywhere. Kept on the server, not in localStorage, because the page is served on a free
// port by default and a browser keeps its storage per port.

import { useState } from "../vendor/hooks.module.js";
import * as api from "./api.js";

let held = { global: {}, project: null };
// Choices made but not yet sent, by scope; sent together a moment later.
const pending = { both: {}, global: {} };
let timer = null;
const DELAY = 400;

// What the server holds for the open project (or none). Anything still unsent goes first,
// so a reload or a project switch never loses the last choice.
export async function loadPrefs() {
  takeStashed();
  await flushPrefs();
  try {
    held = await api.preferences.read();
  } catch (error) {
    held = { global: {}, project: null }; // the defaults still work
  }
}

// A generate tab keeps its knobs under its own keys (`generate.t2.strategy`); the first tab's are
// the project's from before tabs.
export const tabKey = (tab, name) => (tab === "1" ? "generate." : `generate.t${tab}.`) + name;

export function pref(key, fallback, valid) {
  for (const value of [held.project?.[key], held.global[key]]) {
    if (value === undefined || value === null) continue;
    if (!valid || valid(value)) return value;
  }
  return fallback;
}

// Only what every project shares, for a choice of how things are looked at (a zoom), which
// belongs to no project even where a project once kept one of its own.
function globalPref(key, fallback) {
  const value = held.global[key];
  return value === undefined || value === null ? fallback : value;
}

// Only what the open project chose itself, for a choice it may also have kept elsewhere
// (generate's size: this project's choice, then its last render, then the shared one).
export function ownPref(key) {
  const value = held.project?.[key];
  return value === null ? undefined : value;
}

// `scope: "global"` for a choice that belongs to no project, such as the theme.
export function setPref(key, value, { scope = "both" } = {}) {
  held = {
    global: { ...held.global, [key]: value },
    project: scope === "both" && held.project ? { ...held.project, [key]: value } : held.project,
  };
  pending[scope][key] = value;
  if (scope === "both") delete pending.global[key];
  clearTimeout(timer);
  timer = setTimeout(flushPrefs, DELAY);
}

export async function flushPrefs() {
  clearTimeout(timer);
  timer = null;
  const sends = [];
  for (const scope of ["both", "global"]) {
    const values = pending[scope];
    if (Object.keys(values).length === 0) continue;
    pending[scope] = {};
    sends.push(api.preferences.update(values, scope).catch(() => {})); // a lost choice is no failure
  }
  await Promise.all(sends);
}

// A page going away sends what it has (keepalive outlives the unload), and also leaves it in
// this tab's session storage: a reload may read before that send lands, so the next load
// sends the stash first.
const STASH = "asset-workbench:unsent-preferences";
if (typeof window !== "undefined") {
  window.addEventListener("pagehide", () => {
    if (!Object.keys(pending.both).length && !Object.keys(pending.global).length) return;
    try {
      sessionStorage.setItem(STASH, JSON.stringify(pending));
    } catch (error) {
      /* storage can be blocked; the keepalive send below is still made */
    }
    for (const scope of ["both", "global"]) {
      const values = pending[scope];
      if (Object.keys(values).length === 0) continue;
      pending[scope] = {};
      api.preferences.update(values, scope, { keepalive: true }).catch(() => {});
    }
  });
}

function takeStashed() {
  try {
    const stashed = JSON.parse(sessionStorage.getItem(STASH) || "null");
    sessionStorage.removeItem(STASH);
    for (const scope of ["both", "global"]) {
      const values = stashed && stashed[scope];
      if (values && typeof values === "object") pending[scope] = { ...values, ...pending[scope] };
    }
  } catch (error) {
    /* nothing stashed, or storage blocked */
  }
}
// Choices made in one project are sent before the server opens another.
api.beforeProjectChange(flushPrefs);

// useState that starts from the remembered choice and remembers each new one. `valid`
// turns away a stale value, such as a sort that no longer exists.
export function usePref(key, fallback, { valid, scope } = {}) {
  const [value, setValue] = useState(() => pref(key, fallback, valid));
  const set = (next) => {
    setValue((now) => {
      const chosen = typeof next === "function" ? next(now) : next;
      setPref(key, chosen, { scope });
      return chosen;
    });
  };
  return [value, set];
}

// The store the build pages remember their knobs through (stages/build/stage_hooks.ts).
export const prefStore = {
  get: (key, { global } = {}) => (global ? globalPref(key, undefined) : pref(key, undefined)),
  set: (key, value, { global } = {}) => setPref(key, value, global ? { scope: "global" } : undefined),
};
