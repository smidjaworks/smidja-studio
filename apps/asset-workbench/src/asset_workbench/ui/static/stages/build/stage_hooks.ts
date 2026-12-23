// Hooks the build stages share: the knob pattern every settings-driven stage follows (on
// lib/hooks' debounce), and the knobs remembered between visits. The undo history pick, animate
// and compose keep is lib/history.ts's; the loop every player runs is lib/player.ts's usePlayer.

import { useEffect, useState } from "../../vendor/hooks.module.js";
import { useDebounced } from "../../lib/hooks.js";
import { prefStore } from "../../lib/prefs.js";

// How long a dialog's knobs rest before the server is asked what they would do.
export const ASK_WAIT_MS = 200;

type Remembered = { global?: boolean };

// `defaults` with what the host remembers under `key` laid over it: only the
// names the defaults have, and only values of the same type (a number knob
// also takes the text its field held), so a knob that was renamed or retyped
// falls back rather than reaching the server.
// `global` for how things are looked at (a zoom): every project shares it (audit canvas
// 2026-10-23, 6A); what is made stays the project's.
export function remembered<T extends object>(key: string | null, defaults: T, { global = false }: Remembered = {}): T {
  return layOver(defaults, key ? prefStore.get(key, { global }) : null);
}

export function layOver<T extends object>(defaults: T, saved: unknown): T {
  if (!saved || typeof saved !== "object" || Array.isArray(saved)) return defaults;
  const merged = { ...defaults } as Record<string, unknown>;
  const want = { ...defaults } as Record<string, unknown>;
  for (const [name, value] of Object.entries(saved)) {
    if (!(name in want)) continue;
    const was = want[name];
    // Number fields hold text while typed in, so a number knob takes either.
    const numeric = typeof was === "number" && (typeof value === "string" || typeof value === "number");
    const same = was === null || numeric || (Array.isArray(was) ? Array.isArray(value) : typeof value === typeof was);
    if (same) merged[name] = value;
  }
  return merged as T;
}

export function remember(key: string | null, value: unknown, { global = false }: Remembered = {}): void {
  if (key) prefStore.set(key, value, { global });
}

type KnobOptions = { ms?: number; initial?: boolean; key?: string | null };

export type Knobs<K, A extends unknown[]> = {
  knobs: K;
  set: <N extends keyof K>(name: N, value: K[N]) => void;
  setKnobs: (knobs: K) => void;
  notify: (knobs: K, ...more: A) => void;
};

// A stage's knobs: the values as the fields hold them (strings for number
// fields, so an empty one can mean "auto"), a setter that stores one value
// and tells onChange the whole set a moment later, and the raw setter for
// when the server hands the knobs back. With `initial`, onChange also hears
// the starting knobs once on mount. With `key`, they start from what the host
// remembers under it, and each one set is remembered. `notify` may hand onChange more than the
// knobs (animate's repeats and runs).
export function useKnobs<K extends object, A extends unknown[] = []>(
  defaults: K,
  onChange: (knobs: K, ...more: A) => unknown,
  { ms = 250, initial = false, key = null }: KnobOptions = {},
): Knobs<K, A> {
  const [knobs, setKnobs] = useState<K>(() => remembered(key, defaults));
  const notify = useDebounced(onChange, ms) as (knobs: K, ...more: A) => void;
  useEffect(() => {
    if (initial) (notify as unknown as (knobs: K) => void)(knobs);
  }, []);
  const set = <N extends keyof K>(name: N, value: K[N]) => {
    const next = { ...knobs, [name]: value };
    setKnobs(next);
    remember(key, next);
    (notify as unknown as (knobs: K) => void)(next);
  };
  return { knobs, set, setKnobs, notify };
}
