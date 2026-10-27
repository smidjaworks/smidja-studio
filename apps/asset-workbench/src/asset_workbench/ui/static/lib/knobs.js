"use strict";

// The knobs of the places (behaviour canvas 2026-10-27, B1): the numbers and choices that were
// constants in the code (a new page's size, what a double-click on the board's plane adds, how
// far shift nudges in edit), each declared by the place that reads it, listed in settings ›
// behaviour, and kept in the shared preferences (`knobs`, only what differs from the defaults;
// lib/keymaps.js installs them). A knob is { default, label, hint?, kind, min?, max?, step?,
// unit?, options? }: kind "number", "switch" (a boolean), "choice" (`options`: [[value, label]])
// or "size" (a [w, h] pair, `min`, `max` and `unit` for both). `knob(scope, id)` reads one
// anywhere, `useKnob` in what is drawn (it redraws when the knob changes).
//
// sprite-workbench's stages keep a copy of this file (knobs.js, checked by test_copies.py); both
// share one registry through `window`, so a stage reads a knob the app declared.

import { useEffect, useState } from "../vendor/hooks.module.js";

const REG = (() => {
  const fresh = { scopes: new Map(), names: new Map(), order: [], values: {}, save: null, version: 0, listeners: new Set() };
  if (typeof window === "undefined") return fresh;
  if (!window.__workbenchKnobs) window.__workbenchKnobs = fresh;
  return window.__workbenchKnobs;
})();

const bump = () => {
  REG.version += 1;
  for (const hear of REG.listeners) hear(REG.version);
};

// ---- declaring ----

export function defineKnobs(scope, knobs) {
  REG.scopes.set(scope, { ...(REG.scopes.get(scope) || {}), ...knobs });
  bump();
}

// The scopes in the order settings lists them, each with its name: [[id, name], …].
export function nameKnobScopes(list) {
  REG.order = list.map(([id]) => id);
  for (const [id, name] of list) REG.names.set(id, name);
  bump();
}

// ---- the values as kept ----

// `values`: { "<scope>.<id>": value, … }, only what differs; `save(values)` keeps a change.
export function installKnobs(values, save) {
  REG.values = { ...(values || {}) };
  REG.save = save;
  bump();
}

const at = (scope, id) => `${scope}.${id}`;
const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);

// Whether `value` is one the knob takes.
export function validKnob(def, value) {
  const num = (n) => typeof n === "number" && Number.isFinite(n) && (def.min == null || n >= def.min) && (def.max == null || n <= def.max);
  if (def.kind === "switch") return typeof value === "boolean";
  if (def.kind === "choice") return (def.options || []).some(([v]) => v === value);
  if (def.kind === "size") return Array.isArray(value) && value.length === 2 && value.every(num);
  return num(value);
}

// A knob's value as kept, else its default; `fallback` when no place declared it (a stage served
// without the app).
/** @param {string} scope @param {string} id @param {unknown} [fallback] @returns {any} */
export function knob(scope, id, fallback = undefined) {
  const def = REG.scopes.get(scope)?.[id];
  if (!def) return fallback;
  const kept = REG.values[at(scope, id)];
  return kept !== undefined && validKnob(def, kept) ? kept : def.default;
}

// `value` the new one, or null for the default again.
export function setKnob(scope, id, value) {
  const def = REG.scopes.get(scope)?.[id];
  if (!def) return;
  const next = { ...REG.values };
  if (value === null || same(value, def.default) || !validKnob(def, value)) delete next[at(scope, id)];
  else next[at(scope, id)] = value;
  REG.values = next;
  if (REG.save) REG.save(next);
  bump();
}

export function resetAllKnobs() {
  REG.values = {};
  if (REG.save) REG.save({});
  bump();
}

export const changedKnobs = () => Object.keys(REG.values).length;

// The scopes settings lists, in order, each { id, name, knobs: { id: { …def, value, changed } } }.
export function knobsNow() {
  const ids = [...REG.order.filter((id) => REG.scopes.has(id)), ...[...REG.scopes.keys()].filter((id) => !REG.order.includes(id))];
  return ids.map((id) => ({
    id,
    name: REG.names.get(id) || id,
    knobs: Object.fromEntries(Object.entries(REG.scopes.get(id)).map(([kid, def]) => {
      const value = knob(id, kid);
      return [kid, { ...def, value, changed: !same(value, def.default) }];
    })),
  }));
}

// Redraws what shows a knob's value when one changes.
export function useKnobsVersion() {
  const [version, setVersion] = useState(REG.version);
  useEffect(() => {
    REG.listeners.add(setVersion);
    return () => REG.listeners.delete(setVersion);
  }, []);
  return version;
}

/** @param {string} scope @param {string} id @param {unknown} [fallback] */
export function useKnob(scope, id, fallback = undefined) {
  useKnobsVersion();
  return knob(scope, id, fallback);
}
