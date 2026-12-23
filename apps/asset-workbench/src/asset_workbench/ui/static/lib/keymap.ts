// One keymap for every key the page answers (keys canvas 2026-10-27, K1). A part of the page
// declares its scope once, as its module loads: each action with its default keys and a label.
// Handlers then answer actions, not keys (`useKeymap("board", { fit: () => … })`), the hints
// under a view (KeyHints) and the ctrl+K palette read the same registry, and the settings dialog
// lists every scope and rebinds a key there; what differs from the defaults is kept in the
// shared preferences (`keymap`, installed by lib/keymaps.js).
//
// A chord is written "ctrl+shift+z": modifiers in the order ctrl, alt, shift (meta counts as
// ctrl), then the key as the event names it, lowercased: a letter, a digit, "space", "enter",
// "escape", "delete", "backspace", "arrowleft", "home", "f2", "[", "+" (as typed, so "+" and "="
// are two chords). Shift is kept only for a letter or a digit ("shift+n"); a named key or a sign
// with shift is the same chord, and a handler that cares reads `event.shiftKey` itself.
//
// An action declared `fixed: true` is listed in settings but cannot be rebound: Escape, Enter,
// the arrows of a list, a held space or alt. `hint: false` keeps it out of the hints under a
// view; `when` says when it applies ("two things selected").
//
// The registry is kept on `window`, so a build page served on its own (sprite-workbench's
// stages) shares it with the app.

import { useEffect, useState } from "../vendor/hooks.module.js";
import { useKeys, type KeyHandler, type KeysOptions } from "./keys.js";
import { tw } from "./i18n.js";
import { orderedFirst } from "./collections.js";

export type KeyAction = { keys: ReadonlyArray<string>; label: string; hint?: boolean; fixed?: boolean; when?: string };
export type Binding = KeyAction & { defaults: ReadonlyArray<string>; changed: boolean };
export type KeyOverrides = Record<string, ReadonlyArray<string>>;
type Conflict = { scope: string; id: string; label: string; keys: string[] };
export type ActionHandler = (event: KeyboardEvent, key: string) => boolean | void;
type KeymapOptions = Omit<KeysOptions, "onUp"> & {
  other?: KeyHandler | null;
  onUp?: ((event: KeyboardEvent, key: string, id: string | null) => void) | null;
};

type KeymapRegistry = {
  scopes: Map<string, Record<string, KeyAction>>;
  names: Map<string, string>;
  order: string[];
  // Scopes settings leaves out: a place's that is turned off (lib/keymaps.ts says which).
  hidden: string[];
  overrides: KeyOverrides;
  save: ((overrides: KeyOverrides) => void) | null;
  version: number;
  listeners: Set<(version: number) => void>;
};

declare global {
  interface Window { __workbenchKeymap?: KeymapRegistry }
}

const MAP: KeymapRegistry = (() => {
  const fresh: KeymapRegistry = { scopes: new Map(), names: new Map(), order: [], hidden: [], overrides: {}, save: null, version: 0, listeners: new Set() };
  if (typeof window === "undefined") return fresh;
  if (!window.__workbenchKeymap) window.__workbenchKeymap = fresh;
  return window.__workbenchKeymap;
})();

const bump = (): void => {
  MAP.version += 1;
  for (const hear of MAP.listeners) hear(MAP.version);
};

// ---- declaring ----

// `actions`: { id: { keys: ["f"], label, hint?: false, fixed?: true, when?: "…" } }. A scope may be
// declared in parts (edit's keys, then each tool's): the parts join.
export function defineKeys(scope: string, actions: Record<string, KeyAction>): void {
  MAP.scopes.set(scope, { ...(MAP.scopes.get(scope) || {}), ...actions });
  bump();
}

// The scopes in the order settings lists them, each with its name: [[id, name], …]; `hidden`
// are declared but not listed.
export function nameScopes(list: ReadonlyArray<readonly [string, string]>, hidden: ReadonlyArray<string> = []): void {
  MAP.order = list.map(([id]) => id);
  MAP.hidden = [...hidden];
  for (const [id, name] of list) MAP.names.set(id, name);
  bump();
}

// ---- the keys as kept ----

// `overrides`: { "<scope>.<id>": ["shift+f"], … }, only what differs; `save(overrides)` keeps a change.
export function installOverrides(overrides: KeyOverrides | null, save: (overrides: KeyOverrides) => void): void {
  MAP.overrides = { ...(overrides || {}) };
  MAP.save = save;
  bump();
}

const sameKeys = (first: ReadonlyArray<string>, second: ReadonlyArray<string>): boolean =>
  first.length === second.length && first.every((chord, i) => chord === second[i]);
const keyPath = (scope: string, id: string): string => `${scope}.${id}`;

// Every action of a scope with its keys as bound now: { id: { …def, keys, defaults, changed } }.
export function bindingsOf(scope: string): Record<string, Binding> {
  const bindings: Record<string, Binding> = {};
  for (const [id, action] of Object.entries(MAP.scopes.get(scope) || {})) {
    const override = MAP.overrides[keyPath(scope, id)];
    const isChanged = Array.isArray(override) && !action.fixed;
    bindings[id] = { ...action, keys: isChanged ? override : action.keys, defaults: action.keys, changed: isChanged };
  }
  return bindings;
}

// `keys` the new chords (none: the action has no key), or null for the defaults again.
export function setBinding(scope: string, id: string, keys: ReadonlyArray<string> | null): void {
  const action = MAP.scopes.get(scope)?.[id];
  if (!action || action.fixed) return;
  const next = { ...MAP.overrides };
  if (keys === null || sameKeys(keys, action.keys)) delete next[keyPath(scope, id)];
  else next[keyPath(scope, id)] = keys;
  MAP.overrides = next;
  if (MAP.save) MAP.save(next);
  bump();
}

export function resetAllKeys(): void {
  MAP.overrides = {};
  if (MAP.save) MAP.save({});
  bump();
}

// The scopes settings lists, in order, each { id, name, actions }.
export function scopesNow(): { id: string; name: string; actions: Record<string, Binding> }[] {
  return orderedFirst(MAP.order, MAP.scopes.keys())
    .filter((id) => !MAP.hidden.includes(id))
    .map((id) => ({ id, name: MAP.names.get(id) || id, actions: bindingsOf(id) }));
}

// The actions of `scope` other than `skip` that share a chord with `chords`; fixed ones never clash.
function sharersIn(scope: string, chords: Set<string>, skip: string | null): Conflict[] {
  const found: Conflict[] = [];
  for (const [otherId, binding] of Object.entries(bindingsOf(scope))) {
    if (otherId === skip || binding.fixed) continue;
    const shared = binding.keys.filter((chord) => chords.has(chord));
    if (shared.length) found.push({ scope, id: otherId, label: binding.label, keys: shared });
  }
  return found;
}

// The other actions an action's keys also run: in its own scope, and in the shell's (whose keys
// are heard everywhere); for a shell action, in every scope. A fixed action (Escape closing the
// innermost thing, Enter choosing) is layered by design and never a clash.
export function conflictsOf(scope: string, id: string): Conflict[] {
  const own = bindingsOf(scope)[id];
  if (!own || own.fixed) return [];
  const chords = new Set(own.keys);
  const others = scope === "shell"
    ? [...MAP.scopes.keys()].filter((other) => other !== "shell")
    : ["shell"];
  return [sharersIn(scope, chords, id), ...others.map((other) => sharersIn(other, chords, null))].flat();
}

// ---- chords ----

const MODIFIERS = new Set(["control", "shift", "alt", "meta", "os", "altgraph"]);

// The chord an event is, or null for a modifier pressed alone.
export function chordOf(event: KeyboardEvent): string | null {
  let key = (event.key || "").toLowerCase();
  if (!key || MODIFIERS.has(key)) return null;
  if (key === " " || key === "spacebar") key = "space";
  const modifiers: string[] = [];
  if (event.ctrlKey || event.metaKey) modifiers.push("ctrl");
  if (event.altKey) modifiers.push("alt");
  if (event.shiftKey && /^[a-z0-9]$/.test(key)) modifiers.push("shift");
  return [...modifiers, key].join("+");
}

const WORDS: Record<string, string> = {
  space: "space", enter: "enter", escape: "esc", delete: "del", backspace: "⌫", tab: "tab", home: "home", end: "end",
  arrowleft: "←", arrowright: "→", arrowup: "↑", arrowdown: "↓", pageup: "pg↑", pagedown: "pg↓",
};

// A chord's parts: the modifiers, then the key (which may itself be "+").
function partsOf(chord: unknown): string[] {
  const text = String(chord || "");
  if (text === "+") return ["+"];
  if (text.endsWith("++")) return [...text.slice(0, -2).split("+").filter(Boolean), "+"];
  return text.split("+").filter(Boolean);
}

// A chord as the hints write it: "ctrl shift Z", "del", "←".
export function chordText(chord: unknown): string {
  const parts = partsOf(chord);
  return parts.map((part, i) => {
    if (i < parts.length - 1) return part;
    if (WORDS[part]) return WORDS[part];
    return /^[a-z]$/.test(part) ? part.toUpperCase() : part;
  }).join(" ");
}

// Several chords in one kbd: "- =", "← ↑ ↓ →".
export const keysText = (keys: ReadonlyArray<string> | null | undefined): string => (keys || []).map(chordText).join(" ");

// An action's keys as the hints write them, as bound now.
export const keyOf = (scope: string, id: string): string => keysText(bindingsOf(scope)[id]?.keys || []);

// An action's first key alone, as bound now ("" for none): a button's keycap, where the others
// would crowd it (redo's ctrl shift Z, not ctrl Y too).
export const firstKeyOf = (scope: string, id: string): string => {
  const keys = bindingsOf(scope)[id]?.keys || [];
  return keys.length ? chordText(keys[0]) : "";
};

// A tip with its action's key after it, "undo (ctrl Z)"; the label alone while no key is bound.
export const withKey = (label: string, key: string): string => (key ? `${label} (${key})` : label);

// [[keys, what], …] for KeyHints: the scope's actions with a key, in their order, or `only` (ids).
export function hintsFor(scope: string, only: ReadonlyArray<string> | null = null): [string, string][] {
  const bindings = bindingsOf(scope);
  return (only || Object.keys(bindings))
    .filter((id) => bindings[id] && bindings[id].hint !== false && bindings[id].keys.length)
    .map((id) => [keysText(bindings[id].keys), tw(bindings[id].label)]);
}

// ---- hearing keys ----

// chord -> action id per scope, built again when the keymap changes.
const tables = new Map<string, Map<string, string>>();
let tablesVersion = -1;
function tableOf(scope: string): Map<string, string> {
  if (tablesVersion !== MAP.version) { tables.clear(); tablesVersion = MAP.version; }
  let found = tables.get(scope);
  if (!found) {
    const table = new Map<string, string>();
    for (const [id, binding] of Object.entries(bindingsOf(scope))) {
      for (const chord of binding.keys) if (!table.has(chord)) table.set(chord, id);
    }
    tables.set(scope, table);
    found = table;
  }
  return found;
}

// The action a chord runs in a scope, as bound now, or null.
export const actionOf = (scope: string, chord: string | null): string | null =>
  (chord ? tableOf(scope).get(chord) || null : null);

// A key handler for useKeys, a Dialog's onKey or a viewer's keys: `handlers[id](event, key)` for
// the action the key is bound to (false lets the key go on), `other(event, key)` for a key bound
// to nothing in this scope. Answers true when the key was taken.
export function handle(scope: string, handlers: Record<string, ActionHandler | undefined>, other: KeyHandler | null = null) {
  return (event: KeyboardEvent, key: string): boolean => {
    const id = actionOf(scope, chordOf(event));
    const handler = id ? handlers[id] : undefined;
    if (handler) return handler(event, key) !== false;
    return other ? !!other(event, key) : false;
  };
}

// useKeys for a scope: `handlers` by action id, `other` for the rest; `onUp(event, key, id)` hears
// a key let go, with the action it is bound to. The other options are useKeys's.
export function useKeymap(scope: string, handlers: Record<string, ActionHandler | undefined>, { other = null, onUp = null, ...options }: KeymapOptions = {}): void {
  useKeys(handle(scope, handlers, other), {
    ...options,
    onUp: onUp ? (event, key) => onUp(event, key, actionOf(scope, chordOf(event))) : null,
  });
}

// Redraws what shows keys (KeyHints, a button's kbd) when a binding changes.
export function useKeymapVersion(): number {
  const [version, setVersion] = useState(MAP.version);
  useEffect(() => {
    MAP.listeners.add(setVersion);
    return () => { MAP.listeners.delete(setVersion); };
  }, []);
  return version;
}
