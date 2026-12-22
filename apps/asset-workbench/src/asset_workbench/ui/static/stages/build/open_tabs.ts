// What the frame places have open, remembered per game (editor tabs canvas 2026-12-22, base + Q2 B,
// Q3 B, Q4 B): the sets open as tabs on edit and layers, each on pick or on edit, the sheets open
// as tabs on the sheet place, and the sets closed lately, which the places offer again when
// nothing is open. The game has one open set (the server's); the open set always has a tab, so a
// set opened anywhere (a clip decoded, assets, a new set made) comes in as one.
//
// Kept as the game's own preferences (`frames.open_sets`, `frames.open_sheets`), read only from
// the game: another game's tabs never show here.

import { ownPref, setPref } from "../../lib/prefs.js";

export type Mode = "pick" | "edit";
export type SetTab = { name: string; mode?: Mode };
// A set closed lately; its version and that version's mark when it was the open one.
export type Recent = { name: string; at: string; mode?: Mode; version?: number; mark?: string | null };
export type OpenSets = { sets: SetTab[]; active: string | null; recent: Recent[] };
export type OpenSheets = { sheets: string[]; active: string | null };

const SETS_KEY = "frames.open_sets";
const SHEETS_KEY = "frames.open_sheets";
// How many closed sets are remembered.
export const RECENT_KEPT = 8;

export const isMode = (step: string): step is Mode => step === "pick" || step === "edit";

// The game's open sets, or null when it never had any (an older game: the newest set opens, as
// before tabs).
export function readOpenSets(): OpenSets | null {
  const held = ownPref<Partial<OpenSets>>(SETS_KEY);
  if (!held || typeof held !== "object") return null;
  return { sets: Array.isArray(held.sets) ? held.sets : [], active: held.active ?? null, recent: Array.isArray(held.recent) ? held.recent : [] };
}

export const writeOpenSets = (open: OpenSets): void => setPref(SETS_KEY, open);

export function readOpenSheets(): OpenSheets | null {
  const held = ownPref<Partial<OpenSheets>>(SHEETS_KEY);
  if (!held || typeof held !== "object") return null;
  return { sheets: Array.isArray(held.sheets) ? held.sheets : [], active: held.active ?? null };
}

export const writeOpenSheets = (open: OpenSheets): void => setPref(SHEETS_KEY, open);

const EMPTY: OpenSets = { sets: [], active: null, recent: [] };

// The tabs as the game's sets are now: a set gone (removed, renamed) drops out, the open one comes
// in at the end, and the open one on pick or edit says so.
export function reconciled(open: OpenSets | null, names: ReadonlySet<string>, active: string | null, step: string): OpenSets {
  const held = open ?? EMPTY;
  const sets = held.sets.filter((tab) => names.has(tab.name));
  const mode = isMode(step) ? step : undefined;
  const at = sets.findIndex((tab) => tab.name === active);
  if (active && at < 0) sets.push({ name: active, mode });
  else if (active && mode && sets[at].mode !== mode) sets[at] = { ...sets[at], mode };
  const recent = held.recent.filter((one) => names.has(one.name) && !sets.some((tab) => tab.name === one.name));
  return { sets, active: active ?? held.active, recent };
}

// The tab of `name` closed: it heads the sets closed lately.
export function closed(open: OpenSets, name: string, about: Omit<Recent, "name" | "at"> = {}): OpenSets {
  const sets = open.sets.filter((tab) => tab.name !== name);
  const recent = [{ name, at: new Date().toISOString(), ...about }, ...open.recent.filter((one) => one.name !== name)].slice(0, RECENT_KEPT);
  return { sets, active: open.active === name ? null : open.active, recent };
}

// The tab that takes the place of the shown one when it closes, others perhaps with it: the next
// that stays, else the nearest before; none when all go.
export function nearestLeft<T>(list: ReadonlyArray<T>, isShown: (one: T) => boolean, isClosing: (one: T) => boolean): T | null {
  const at = list.findIndex(isShown);
  const stays = (one: T) => !isClosing(one);
  return list.slice(at + 1).find(stays) ?? list.slice(0, Math.max(at, 0)).reverse().find(stays) ?? null;
}

export function sheetsReconciled(open: OpenSheets | null, names: ReadonlySet<string>, shown: string | null): OpenSheets {
  const sheets = (open ? open.sheets : []).filter((name) => names.has(name));
  if (shown && !sheets.includes(shown)) sheets.push(shown);
  return { sheets, active: shown ?? (open ? open.active : null) };
}

// The same lists, unchanged: nothing to write.
export const isSame = (a: unknown, b: unknown): boolean => JSON.stringify(a) === JSON.stringify(b);

// What opens when nothing is open: the tab the game was last on, else (a game that never had tabs)
// the newest set; null when its tabs were all closed, so the place says what was open lately.
export function reopening(open: OpenSets | null, names: ReadonlyArray<string>): string | null {
  if (!open) return names[0] ?? null;
  const tabs = open.sets.filter((tab) => names.includes(tab.name));
  if (!tabs.length) return null;
  return (tabs.find((tab) => tab.name === open.active) ?? tabs[tabs.length - 1]).name;
}
