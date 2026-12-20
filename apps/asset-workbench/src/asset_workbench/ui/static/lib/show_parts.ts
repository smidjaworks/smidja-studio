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
import { toggled } from "./collections.js";

export type ShowKind = "tiles" | "viewer";
type Row = readonly [string, string];
export type Shown = { on: Set<string>; own: boolean; toggle: (id: string) => void; reset: () => void };

export const TILE_PARTS = [
  ["title", w("title")],
  ["seed", w("seed")],
  ["kind", w("kind")],
  ["date", w("date")],
  ["size", w("size (px)")],
  ["file_size", w("file size")],
  ["pipeline", w("pipeline")],
  ["tab", w("tab")],
  ["marks", w("kept and star")],
] as const;

export const VIEWER_SECTIONS = [
  ["make", w("make from this")],
  ["file", w("file")],
  ["metadata", w("metadata")],
  ["tags", w("tags")],
  ["prompt", w("prompt")],
  ["negative", w("negative prompt")],
  ["parameters", w("parameters")],
  ["history", w("history")],
  ["made_from", w("made from")],
  ["more", w("more like this")],
] as const;

// The places, as the settings grid's columns name them.
export const PLACES = [["assets", w("assets")], ["pickers", w("pickers")]] as const;

export const ROWS: Record<ShowKind, readonly Row[]> = { tiles: TILE_PARTS, viewer: VIEWER_SECTIONS };
const SETTING: Record<ShowKind, string> = { tiles: "tile_parts", viewer: "viewer_sections" };
// As the server's defaults (settings_registry.py).
const BUILT_IN: Record<ShowKind, Record<string, string[]>> = {
  tiles: { assets: ["seed", "pipeline", "marks"], pickers: ["title", "kind", "marks"] },
  viewer: {
    assets: ["make", "file", "metadata", "tags", "prompt", "parameters", "history", "made_from", "more"],
    pickers: ["make", "file", "metadata", "tags", "prompt", "parameters", "history", "made_from", "more"],
  },
};

// The viewer's sections open when it opens, as the server's default (`viewer_open`).
const OPEN_BUILT_IN = ["file", "tags"];

// The settings as last read (app.tsx hands them over), and who redraws when they change: a grid
// is { place: [part, …] } under its setting's name; `viewer_open` a list.
type Grids = Record<string, unknown>;
let grids: Grids = {};
const listeners = new Set<() => void>();
const tellListeners = (): void => listeners.forEach((listener) => listener());

export function setShowDefaults(settings: Grids | null): void {
  grids = settings || {};
  tellListeners();
}

// The parts on by default in a place: the settings' grid, else the built-in list.
export function defaultsOf(kind: ShowKind, place: string): string[] {
  const grid = grids[SETTING[kind]] as Record<string, unknown> | undefined;
  const fromSettings = grid ? grid[place] : undefined;
  const list = Array.isArray(fromSettings) ? (fromSettings as string[]) : BUILT_IN[kind][place];
  return list || [];
}

// The viewer's sections open when it opens (settings › tiles and viewer › open at first).
export function openAtFirst(): string[] {
  const list = grids.viewer_open;
  return isList(list) ? (list as string[]) : OPEN_BUILT_IN;
}

const prefKey = (kind: ShowKind, place: string): string => `show.${kind}.${place}`;
const isList = (value: unknown): boolean => Array.isArray(value) && value.every((item) => typeof item === "string");

// Forget every place's own choice, so each shows what the settings say.
export function resetAllShown(): void {
  for (const kind of ["tiles", "viewer"] as const) {
    for (const [place] of PLACES) setPref(prefKey(kind, place), null, { scope: "global" });
  }
  tellListeners();
}

// Draws again whenever a place's choice or the settings' defaults change.
function useShownVersion(): void {
  const [, redraw] = useState(0);
  useEffect(() => {
    const listener = (): void => redraw((count: number) => count + 1);
    listeners.add(listener);
    return () => { listeners.delete(listener); };
  }, []);
}

// What a place shows, and how to change it there.
export function useShown(kind: ShowKind, place: string): Shown {
  useShownVersion();
  const own = pref<string[] | null>(prefKey(kind, place), null, isList);
  const on = new Set(own ?? defaultsOf(kind, place));
  const write = (next: string[] | null): void => {
    setPref(prefKey(kind, place), next, { scope: "global" });
    tellListeners();
  };
  return {
    on,
    own: own !== null,
    toggle: (id) => {
      const next = toggled(on, id);
      write(ROWS[kind].map(([part]) => part).filter((part) => next.has(part)));
    },
    reset: () => write(null),
  };
}
