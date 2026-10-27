"use strict";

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
// sprite-workbench's stages are served beside this app and keep a copy of this file (keymap.js,
// checked by tests/ui/test_copies.py); both share one registry through `window`.

import { useEffect, useState } from "../vendor/hooks.module.js";
import { useKeys } from "./keys.js";
import { tw } from "./i18n.js";

const MAP = (() => {
  const fresh = { scopes: new Map(), names: new Map(), order: [], overrides: {}, save: null, version: 0, listeners: new Set() };
  if (typeof window === "undefined") return fresh;
  if (!window.__workbenchKeymap) window.__workbenchKeymap = fresh;
  return window.__workbenchKeymap;
})();

const bump = () => {
  MAP.version += 1;
  for (const hear of MAP.listeners) hear(MAP.version);
};

// ---- declaring ----

// `actions`: { id: { keys: ["f"], label, hint?: false, fixed?: true, when?: "…" } }. A scope may be
// declared in parts (edit's keys, then each tool's): the parts join.
export function defineKeys(scope, actions) {
  MAP.scopes.set(scope, { ...(MAP.scopes.get(scope) || {}), ...actions });
  bump();
}

// The scopes in the order settings lists them, each with its name: [[id, name], …].
export function nameScopes(list) {
  MAP.order = list.map(([id]) => id);
  for (const [id, name] of list) MAP.names.set(id, name);
  bump();
}

// ---- the keys as kept ----

// `overrides`: { "<scope>.<id>": ["shift+f"], … }, only what differs; `save(overrides)` keeps a change.
export function installOverrides(overrides, save) {
  MAP.overrides = { ...(overrides || {}) };
  MAP.save = save;
  bump();
}

const sameKeys = (a, b) => a.length === b.length && a.every((c, i) => c === b[i]);
const at = (scope, id) => `${scope}.${id}`;

// Every action of a scope with its keys as bound now: { id: { …def, keys, defaults, changed } }.
export function bindingsOf(scope) {
  const out = {};
  for (const [id, def] of Object.entries(MAP.scopes.get(scope) || {})) {
    const over = MAP.overrides[at(scope, id)];
    const changed = Array.isArray(over) && !def.fixed;
    out[id] = { ...def, keys: changed ? over : def.keys, defaults: def.keys, changed };
  }
  return out;
}

// `keys` the new chords (none: the action has no key), or null for the defaults again.
export function setBinding(scope, id, keys) {
  const def = MAP.scopes.get(scope)?.[id];
  if (!def || def.fixed) return;
  const next = { ...MAP.overrides };
  if (keys === null || sameKeys(keys, def.keys)) delete next[at(scope, id)];
  else next[at(scope, id)] = keys;
  MAP.overrides = next;
  if (MAP.save) MAP.save(next);
  bump();
}

export function resetAllKeys() {
  MAP.overrides = {};
  if (MAP.save) MAP.save({});
  bump();
}

export const changedKeys = () => Object.keys(MAP.overrides).length;

// The scopes settings lists, in order, each { id, name, actions }.
export function scopesNow() {
  const ids = [...MAP.order.filter((id) => MAP.scopes.has(id)), ...[...MAP.scopes.keys()].filter((id) => !MAP.order.includes(id))];
  return ids.map((id) => ({ id, name: MAP.names.get(id) || id, actions: bindingsOf(id) }));
}

// The other actions an action's keys also run: in its own scope, and in the shell's (whose keys
// are heard everywhere); for a shell action, in every scope. A fixed action (Escape closing the
// innermost thing, Enter choosing) is layered by design and never a clash.
export function conflictsOf(scope, id) {
  const own = bindingsOf(scope)[id];
  if (!own || own.fixed) return [];
  const mine = new Set(own.keys);
  const out = [];
  const look = (s) => {
    for (const [oid, b] of Object.entries(bindingsOf(s))) {
      if ((s === scope && oid === id) || b.fixed) continue;
      const shared = b.keys.filter((c) => mine.has(c));
      if (shared.length) out.push({ scope: s, id: oid, label: b.label, keys: shared });
    }
  };
  look(scope);
  if (scope !== "shell") look("shell");
  else for (const s of MAP.scopes.keys()) if (s !== "shell") look(s);
  return out;
}

// ---- chords ----

const MODIFIERS = new Set(["control", "shift", "alt", "meta", "os", "altgraph"]);

// The chord an event is, or null for a modifier pressed alone.
export function chordOf(event) {
  let k = (event.key || "").toLowerCase();
  if (!k || MODIFIERS.has(k)) return null;
  if (k === " " || k === "spacebar") k = "space";
  const mods = [];
  if (event.ctrlKey || event.metaKey) mods.push("ctrl");
  if (event.altKey) mods.push("alt");
  if (event.shiftKey && /^[a-z0-9]$/.test(k)) mods.push("shift");
  return [...mods, k].join("+");
}

const WORDS = { space: "space", enter: "enter", escape: "esc", delete: "del", backspace: "⌫", tab: "tab", home: "home", end: "end",
  arrowleft: "←", arrowright: "→", arrowup: "↑", arrowdown: "↓", pageup: "pg↑", pagedown: "pg↓" };

// A chord's parts: the modifiers, then the key (which may itself be "+").
function partsOf(chord) {
  const text = String(chord || "");
  if (text === "+") return ["+"];
  if (text.endsWith("++")) return [...text.slice(0, -2).split("+").filter(Boolean), "+"];
  return text.split("+").filter(Boolean);
}

// A chord as the hints write it: "ctrl shift Z", "del", "←".
export function chordText(chord) {
  const parts = partsOf(chord);
  return parts.map((part, i) => {
    if (i < parts.length - 1) return part;
    if (WORDS[part]) return WORDS[part];
    return /^[a-z]$/.test(part) ? part.toUpperCase() : part;
  }).join(" ");
}

// Several chords in one kbd: "- =", "← ↑ ↓ →".
export const keysText = (keys) => (keys || []).map(chordText).join(" ");

// An action's keys as the hints write them, as bound now.
export const keyOf = (scope, id) => keysText(bindingsOf(scope)[id]?.keys || []);

// [[keys, what], …] for KeyHints: the scope's actions with a key, in their order, or `only` (ids).
/** @param {string} scope @param {ReadonlyArray<string> | null} [only] @returns {[string, string][]} */
export function hintsFor(scope, only = null) {
  const b = bindingsOf(scope);
  return (only || Object.keys(b))
    .filter((id) => b[id] && b[id].hint !== false && b[id].keys.length)
    .map((id) => [keysText(b[id].keys), tw(b[id].label)]);
}

// ---- hearing keys ----

const tables = new Map();
let tablesAt = -1;
function table(scope) {
  if (tablesAt !== MAP.version) { tables.clear(); tablesAt = MAP.version; }
  let found = tables.get(scope);
  if (!found) {
    found = new Map();
    for (const [id, b] of Object.entries(bindingsOf(scope))) for (const c of b.keys) if (!found.has(c)) found.set(c, id);
    tables.set(scope, found);
  }
  return found;
}

// The action a chord runs in a scope, as bound now, or null.
export const actionOf = (scope, chord) => (chord ? table(scope).get(chord) || null : null);

// A key handler for useKeys, a Dialog's onKey or a viewer's keys: `handlers[id](event, key)` for
// the action the key is bound to (false lets the key go on), `other(event, key)` for a key bound
// to nothing in this scope. Answers true when the key was taken.
export function handle(scope, handlers, other = null) {
  return (event, key) => {
    const id = actionOf(scope, chordOf(event));
    if (id && handlers[id]) return handlers[id](event, key) !== false;
    return other ? !!other(event, key) : false;
  };
}

// useKeys for a scope: `handlers` by action id, `other` for the rest; `onUp(event, key, id)` hears
// a key let go, with the action it is bound to. The other options are useKeys's.
export function useKeymap(scope, handlers, { other = null, onUp = null, ...options } = {}) {
  useKeys(handle(scope, handlers, other), {
    ...options,
    onUp: onUp ? (event, key) => onUp(event, key, actionOf(scope, chordOf(event))) : null,
  });
}

// Redraws what shows keys (KeyHints, a button's kbd) when a binding changes.
export function useKeymapVersion() {
  const [version, setVersion] = useState(MAP.version);
  useEffect(() => {
    MAP.listeners.add(setVersion);
    return () => MAP.listeners.delete(setVersion);
  }, []);
  return version;
}
