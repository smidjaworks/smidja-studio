// @ts-check
"use strict";

// What a place shows (assets canvas 2026-10-31, 7A + 7B + 6A): which parts a tile draws and
// which sections the viewer has, per place. The defaults for every place are two settings
// (`tile_parts`, `viewer_sections`: settings › gallery, a check grid); a place's own *show…*
// menu changes it there, and that choice is remembered (a global pref, `show.<kind>.<place>`)
// until *reset to defaults* hands it back to the settings.
//
// The parts and sections are the server's rows (settings_registry.py) in the same order; the
// built-in defaults here are only for a page drawn before the settings are read.

import { useEffect, useState } from "../vendor/hooks.module.js";
import { pref, setPref } from "./prefs.js";
import { w } from "./i18n.js";

/** @typedef {"tiles" | "viewer"} ShowKind */

export const TILE_PARTS = /** @type {const} */ ([
  ["title", w("title")],
  ["seed", w("seed")],
  ["kind", w("kind")],
  ["date", w("date")],
  ["size", w("size (px)")],
  ["file_size", w("file size")],
  ["pipeline", w("pipeline")],
  ["tab", w("tab")],
  ["marks", w("kept and star")],
]);

export const VIEWER_SECTIONS = /** @type {const} */ ([
  ["file", w("file")],
  ["tags", w("tags")],
  ["prompt", w("prompt")],
  ["negative", w("negative prompt")],
  ["parameters", w("parameters")],
  ["history", w("history")],
  ["made_from", w("made from")],
  ["more", w("more like this")],
]);

// The places, as the settings grid's columns name them.
export const PLACES = /** @type {const} */ ([["assets", w("assets")], ["pickers", w("pickers")]]);

/** @type {Record<ShowKind, readonly (readonly [string, string])[]>} */
export const ROWS = { tiles: TILE_PARTS, viewer: VIEWER_SECTIONS };
const SETTING = { tiles: "tile_parts", viewer: "viewer_sections" };
// As the server's defaults (settings_registry.py).
/** @type {Record<ShowKind, Record<string, string[]>>} */
const BUILT_IN = {
  tiles: { assets: ["seed", "pipeline", "marks"], pickers: ["title", "kind", "marks"] },
  viewer: {
    assets: ["file", "tags", "prompt", "parameters", "history", "made_from", "more"],
    pickers: ["file", "tags", "prompt", "parameters", "history", "made_from", "more"],
  },
};

// The settings' grids as last read (app.js hands them over), and who redraws when they change.
/** @type {Record<string, any>} */
let grids = {};
const listeners = new Set();
/** @param {Record<string, any> | null} settings */
export function setShowDefaults(settings) {
  grids = settings || {};
  listeners.forEach((fn) => fn());
}

/**
 * The parts on by default in a place: the settings' grid, else the built-in list.
 * @param {ShowKind} kind
 * @param {string} place
 * @returns {string[]}
 */
export function defaultsOf(kind, place) {
  const grid = grids[SETTING[kind]];
  const list = grid && Array.isArray(grid[place]) ? grid[place] : BUILT_IN[kind][place];
  return list || [];
}

const prefKey = (kind, place) => `show.${kind}.${place}`;
/** @param {any} v */
const isList = (v) => Array.isArray(v) && v.every((x) => typeof x === "string");

/**
 * Forget every place's own choice, so each shows what the settings say.
 */
export function resetAllShown() {
  for (const kind of /** @type {ShowKind[]} */ (["tiles", "viewer"])) {
    for (const [place] of PLACES) setPref(prefKey(kind, place), null, { scope: "global" });
  }
  listeners.forEach((fn) => fn());
}

/**
 * What a place shows, and how to change it there.
 * @param {ShowKind} kind
 * @param {string} place
 * @returns {{ on: Set<string>, own: boolean, toggle: (id: string) => void, reset: () => void }}
 */
export function useShown(kind, place) {
  const [, redraw] = useState(0);
  useEffect(() => {
    const fn = () => redraw((n) => n + 1);
    listeners.add(fn);
    return () => { listeners.delete(fn); };
  }, []);
  const own = pref(prefKey(kind, place), null, isList);
  const on = new Set(own ?? defaultsOf(kind, place));
  const write = (/** @type {string[] | null} */ next) => {
    setPref(prefKey(kind, place), next, { scope: "global" });
    listeners.forEach((fn) => fn());
  };
  return {
    on,
    own: own !== null,
    toggle: (id) => {
      const next = new Set(on);
      if (next.has(id)) next.delete(id); else next.add(id);
      write(ROWS[kind].map(([part]) => part).filter((part) => next.has(part)));
    },
    reset: () => write(null),
  };
}
