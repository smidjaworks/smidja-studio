// The choices the page remembers (the last image size, the gallery's sort, a stage's
// knobs), kept by the server in two files: one every project shares and one in the open
// project. A read takes the project's value, then the shared one, then the code's default;
// a choice made goes to both, so a project that never chose starts on the last one made
// anywhere. Kept on the server, not in localStorage, because the page is served on a free
// port by default and a browser keeps its storage per port.

import { useState } from "../vendor/hooks.module.js";
import * as api from "./api.js";
import { readStored, writeStored } from "./stored.js";

export type PrefScope = "both" | "global";
type PrefValues = Record<string, unknown>;
type HeldPrefs = { global: PrefValues; project: PrefValues | null };

let held: HeldPrefs = { global: {}, project: null };
// Choices made but not yet sent, by scope; sent together a moment later.
const pending: Record<PrefScope, PrefValues> = { both: {}, global: {} };
// Choices sent and not answered yet: a page that goes away cancels that request, so it sends them again.
const sending: Record<PrefScope, PrefValues> = { both: {}, global: {} };
const SCOPES: PrefScope[] = ["both", "global"];
let timer: ReturnType<typeof setTimeout> | null = null;
const DELAY = 400;

// What the server holds for the open project (or none). Anything still unsent goes first,
// so a reload or a project switch never loses the last choice.
export async function loadPrefs(): Promise<void> {
  takeStashed();
  await flushPrefs();
  try {
    const answer = await api.preferences.read();
    held = { global: answer.global ?? {}, project: answer.project ?? null };
  } catch (error) {
    held = { global: {}, project: null }; // the defaults still work
  }
}

// A generate tab keeps its knobs under its own keys (`generate.t2.strategy`); the first tab's are
// the project's from before tabs.
export const tabKey = (tab: string, name: string): string => (tab === "1" ? "generate." : `generate.t${tab}.`) + name;

// A saved value that must be true or false (a pref's `valid`).
export const isBoolean = (value: unknown): boolean => typeof value === "boolean";

// A saved record of folds: which are open or pinned, by id.
export const isFolds = (value: unknown): boolean => !!value && typeof value === "object" && !Array.isArray(value);

// One of `choices`, each its value first with its words after: a saved mode, layout or side.
export const isChoiceOf = (choices: ReadonlyArray<readonly [unknown, ...unknown[]]>) => (value: unknown): boolean =>
  choices.some(([id]) => id === value);

// The project's value, then the shared one, then `fallback`; `valid` turns away a stale value.
export function pref<T>(key: string, fallback: T, valid?: ((value: unknown) => boolean) | null): T {
  for (const value of [held.project?.[key], held.global[key]]) {
    if (value === undefined || value === null) continue;
    if (!valid || valid(value)) return value as T;
  }
  return fallback;
}

// Only what every project shares, for a choice of how things are looked at (a zoom), which
// belongs to no project even where a project once kept one of its own.
export function globalPref<T>(key: string, fallback: T): T {
  const value = held.global[key];
  return value === undefined || value === null ? fallback : (value as T);
}

// Only what the open project chose itself, for a choice it may also have kept elsewhere
// (generate's size: this project's choice, then its last render, then the shared one).
export function ownPref<T = unknown>(key: string): T | undefined {
  const value = held.project?.[key];
  return value === null ? undefined : (value as T | undefined);
}

// `scope: "global"` for a choice that belongs to no project, such as the theme.
export function setPref(key: string, value: unknown, { scope = "both" }: { scope?: PrefScope } = {}): void {
  held = {
    global: { ...held.global, [key]: value },
    project: scope === "both" && held.project ? { ...held.project, [key]: value } : held.project,
  };
  pending[scope][key] = value;
  if (scope === "both") delete pending.global[key];
  if (timer) clearTimeout(timer);
  timer = setTimeout(flushPrefs, DELAY);
}

// Each scope's unsent choices, taken out of `pending`: [scope, values] for those with any.
function takePending(): [PrefScope, PrefValues][] {
  const taken: [PrefScope, PrefValues][] = [];
  for (const scope of SCOPES) {
    const values = pending[scope];
    if (Object.keys(values).length === 0) continue;
    pending[scope] = {};
    taken.push([scope, values]);
  }
  return taken;
}

async function sendPrefs(scope: PrefScope, values: PrefValues): Promise<void> {
  Object.assign(sending[scope], values);
  await api.preferences.update(values, scope).catch(() => {}); // a lost choice is no failure
  for (const [key, value] of Object.entries(values)) {
    if (sending[scope][key] === value) delete sending[scope][key]; // a newer one still on its way stays
  }
}

export async function flushPrefs(): Promise<void> {
  if (timer) clearTimeout(timer);
  timer = null;
  await Promise.all(takePending().map(([scope, values]) => sendPrefs(scope, values)));
}

// A page going away sends what it has (keepalive outlives the unload), and also leaves it in
// this tab's session storage: a reload may read before that send lands, so the next load
// sends the stash first.
const STASH = "asset-workbench:unsent-preferences";

function sendOnLeaving(): void {
  for (const scope of SCOPES) pending[scope] = { ...sending[scope], ...pending[scope] };
  if (!Object.keys(pending.both).length && !Object.keys(pending.global).length) return;
  writeStored(() => sessionStorage, STASH, pending); // storage can be blocked; the keepalive send below is still made
  for (const [scope, values] of takePending()) {
    api.preferences.update(values, scope, { keepalive: true }).catch(() => {}); // the stash above sends it next load
  }
}
if (typeof window !== "undefined") window.addEventListener("pagehide", sendOnLeaving);

function takeStashed(): void {
  const stashed = readStored(() => sessionStorage, STASH) as Partial<Record<PrefScope, unknown>> | null;
  writeStored(() => sessionStorage, STASH, null);
  for (const scope of SCOPES) {
    const values = stashed && stashed[scope];
    if (values && typeof values === "object") pending[scope] = { ...(values as PrefValues), ...pending[scope] };
  }
}
// Choices made in one project are sent before the server opens another.
api.beforeProjectChange(flushPrefs);

type UsePrefOptions = { valid?: ((value: unknown) => boolean) | null; scope?: PrefScope };

// useState that starts from the remembered choice and remembers each new one. `valid`
// turns away a stale value, such as a sort that no longer exists.
export function usePref<T>(key: string, fallback: T, { valid, scope }: UsePrefOptions = {}): [T, (next: T | ((now: T) => T)) => void] {
  const [value, setValue] = useState<T>(() => pref(key, fallback, valid));
  const setAndRemember = (next: T | ((now: T) => T)): void => {
    setValue((now: T) => {
      const chosen = typeof next === "function" ? (next as (now: T) => T)(now) : next;
      setPref(key, chosen, { scope });
      return chosen;
    });
  };
  return [value, setAndRemember];
}

type StoreOptions = { global?: boolean };

// The store the build pages remember their knobs through (stages/build/stage_hooks.ts).
export const prefStore = {
  get: (key: string, { global }: StoreOptions = {}): unknown => (global ? globalPref(key, undefined) : pref(key, undefined)),
  set: (key: string, value: unknown, { global }: StoreOptions = {}): void =>
    setPref(key, value, global ? { scope: "global" } : undefined),
};
