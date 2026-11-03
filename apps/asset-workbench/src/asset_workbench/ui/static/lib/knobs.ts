// The knobs of the places (behaviour canvas 2026-10-27, B1): the numbers and choices that were
// constants in the code (a new page's size, what a double-click on the board's plane adds, how
// far shift nudges in edit), each declared by the place that reads it, listed in settings ›
// behaviour, and kept in the shared preferences (`knobs`, only what differs from the defaults;
// lib/keymaps.js installs them). A knob is { default, label, hint?, kind, min?, max?, step?,
// unit?, options? }: kind "number", "switch" (a boolean), "choice" (`options`: [[value, label]])
// or "size" (a [w, h] pair, `min`, `max` and `unit` for both). `knob(scope, id)` reads one
// anywhere, `useKnob` in what is drawn (it redraws when the knob changes).
//
// The registry is kept on `window`, so a build page served on its own (sprite-workbench's
// stages) reads a knob the app declared.

import { useEffect, useState } from "../vendor/hooks.module.js";
import { orderedFirst } from "./collections.js";

export type KnobKind = "number" | "switch" | "choice" | "size";
export type Knob = {
  default: unknown;
  label: string;
  hint?: string;
  kind?: KnobKind;
  min?: number;
  max?: number;
  step?: number;
  unit?: string;
  options?: ReadonlyArray<readonly [unknown, string]>;
};
export type KnobValues = Record<string, unknown>;
export type KnobState = Knob & { value: unknown; changed: boolean };

type KnobRegistry = {
  scopes: Map<string, Record<string, Knob>>;
  names: Map<string, string>;
  order: string[];
  // Scopes settings leaves out: a place's that is turned off (lib/keymaps.ts says which).
  hidden: string[];
  values: KnobValues;
  save: ((values: KnobValues) => void) | null;
  version: number;
  listeners: Set<(version: number) => void>;
};

declare global {
  interface Window { __workbenchKnobs?: KnobRegistry }
}

const REG: KnobRegistry = (() => {
  const fresh: KnobRegistry = { scopes: new Map(), names: new Map(), order: [], hidden: [], values: {}, save: null, version: 0, listeners: new Set() };
  if (typeof window === "undefined") return fresh;
  if (!window.__workbenchKnobs) window.__workbenchKnobs = fresh;
  return window.__workbenchKnobs;
})();

const bump = (): void => {
  REG.version += 1;
  for (const hear of REG.listeners) hear(REG.version);
};

// ---- declaring ----

export function defineKnobs(scope: string, knobs: Record<string, Knob>): void {
  REG.scopes.set(scope, { ...(REG.scopes.get(scope) || {}), ...knobs });
  bump();
}

// The scopes in the order settings lists them, each with its name: [[id, name], …]; `hidden`
// are declared but not listed.
export function nameKnobScopes(list: ReadonlyArray<readonly [string, string]>, hidden: ReadonlyArray<string> = []): void {
  REG.order = list.map(([id]) => id);
  REG.hidden = [...hidden];
  for (const [id, name] of list) REG.names.set(id, name);
  bump();
}

// ---- the values as kept ----

// `values`: { "<scope>.<id>": value, … }, only what differs; `save(values)` keeps a change.
export function installKnobs(values: KnobValues | null, save: (values: KnobValues) => void): void {
  REG.values = { ...(values || {}) };
  REG.save = save;
  bump();
}

const keyPath = (scope: string, id: string): string => `${scope}.${id}`;
const isSame = (first: unknown, second: unknown): boolean => JSON.stringify(first) === JSON.stringify(second);

// Whether `value` is one the knob takes.
export function validKnob(knobDef: Knob, value: unknown): boolean {
  const isInRange = (number: unknown): boolean => typeof number === "number" && Number.isFinite(number)
    && (knobDef.min == null || number >= knobDef.min) && (knobDef.max == null || number <= knobDef.max);
  if (knobDef.kind === "switch") return typeof value === "boolean";
  if (knobDef.kind === "choice") return (knobDef.options || []).some(([option]) => option === value);
  if (knobDef.kind === "size") return Array.isArray(value) && value.length === 2 && value.every(isInRange);
  return isInRange(value);
}

// A knob's value as kept, else its default; `fallback` when no place declared it (a stage served
// without the app). The caller says what type it reads (`knob<number>("board", "page_w")`).
export function knob<T = unknown>(scope: string, id: string, fallback?: T): T {
  const knobDef = REG.scopes.get(scope)?.[id];
  if (!knobDef) return fallback as T;
  const kept = REG.values[keyPath(scope, id)];
  return (kept !== undefined && validKnob(knobDef, kept) ? kept : knobDef.default) as T;
}

// `value` the new one, or null for the default again.
export function setKnob(scope: string, id: string, value: unknown): void {
  const knobDef = REG.scopes.get(scope)?.[id];
  if (!knobDef) return;
  const next = { ...REG.values };
  if (value === null || isSame(value, knobDef.default) || !validKnob(knobDef, value)) delete next[keyPath(scope, id)];
  else next[keyPath(scope, id)] = value;
  REG.values = next;
  if (REG.save) REG.save(next);
  bump();
}

export function resetAllKnobs(): void {
  REG.values = {};
  if (REG.save) REG.save({});
  bump();
}

export const changedKnobs = (): number => Object.keys(REG.values).length;

// One scope's knobs, each with its value now and whether that differs from its default.
function knobStatesOf(scope: string): Record<string, KnobState> {
  return Object.fromEntries(Object.entries(REG.scopes.get(scope) || {}).map(([id, knobDef]) => {
    const value = knob(scope, id);
    return [id, { ...knobDef, value, changed: !isSame(value, knobDef.default) }];
  }));
}

// The scopes settings lists, in order, each { id, name, knobs: { id: { …def, value, changed } } }.
export function knobsNow(): { id: string; name: string; knobs: Record<string, KnobState> }[] {
  return orderedFirst(REG.order, REG.scopes.keys())
    .filter((id) => !REG.hidden.includes(id))
    .map((id) => ({ id, name: REG.names.get(id) || id, knobs: knobStatesOf(id) }));
}

// Redraws what shows a knob's value when one changes.
export function useKnobsVersion(): number {
  const [version, setVersion] = useState(REG.version);
  useEffect(() => {
    REG.listeners.add(setVersion);
    return () => { REG.listeners.delete(setVersion); };
  }, []);
  return version;
}

export function useKnob<T = unknown>(scope: string, id: string, fallback?: T): T {
  useKnobsVersion();
  return knob(scope, id, fallback);
}
