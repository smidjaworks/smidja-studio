// The one place keys are handled. Every part of the page that answers keys -- a dialog, the
// viewer, a drawer, a grid's cursor, the edit canvas -- is a layer. Layers stack in the order
// they were first drawn: a part drawn later (a dialog opened over the page, a picker inside the
// dialog) is above what was there, and hears a key first. A layer's handler returns true when it
// took the key, and the key goes no further; a modal layer (a dialog, the viewer) ends the search
// whether it took the key or not, so nothing under it answers while it is open.
//
// While the user is typing in a field a layer hears nothing, unless it asks: `typing: "escape"`
// hears Escape (a dialog closes from inside its own search box), `typing: true` hears every key.
// A key let go (`onUp`) reaches every layer, so a held key is never left down.
//
// The stack is kept on `window`, so a build page served on its own (sprite-workbench's stages)
// shares it with the app, and a dialog of this app covers a build page's keys too.

import { useLayoutEffect, useRef } from "../vendor/hooks.module.js";
import { useLatest } from "./hooks.js";

export type KeyHandler = (event: KeyboardEvent, key: string) => boolean | void;
type KeyUpHandler = (event: KeyboardEvent, key: string) => void;
export type KeysOptions = {
  modal?: boolean;
  typing?: boolean | "escape";
  active?: boolean;
  onUp?: KeyUpHandler | null;
};
type LayerState = { handler: KeyHandler; modal: boolean; typing: boolean | "escape"; active: boolean; onUp: KeyUpHandler | null };
type Layer = { latest: { current: LayerState }; seq: number };
type KeysRegistry = { layers: Layer[]; isListening: boolean; seq: number };

declare global {
  interface Window { __workbenchKeys?: KeysRegistry }
}

const KEYS: KeysRegistry = (() => {
  const fresh: KeysRegistry = { layers: [], isListening: false, seq: 0 };
  if (typeof window === "undefined") return fresh;
  if (!window.__workbenchKeys) window.__workbenchKeys = fresh;
  return window.__workbenchKeys;
})();

// Whether a key is going into a field rather than to the page.
export function isTyping(event: Event): boolean {
  const target = event.target as HTMLElement | null;
  return !!target && (/^(INPUT|TEXTAREA|SELECT)$/.test(target.tagName) || !!target.isContentEditable);
}

// Whether a key was pressed on a button or a link, which take space and Enter for themselves.
export const isOnControl = (event: KeyboardEvent): boolean =>
  !!event.target && /^(BUTTON|A)$/.test((event.target as HTMLElement).tagName);

const keyName = (event: KeyboardEvent): string => (event.key || "").toLowerCase();

function handleKeyDown(event: KeyboardEvent): void {
  const isInField = isTyping(event);
  const key = keyName(event);
  for (let i = KEYS.layers.length - 1; i >= 0; i--) {
    const layer = KEYS.layers[i].latest.current;
    if (layer.active === false) continue;
    const hears = !isInField || layer.typing === true || (layer.typing === "escape" && key === "escape");
    if (hears && layer.handler && layer.handler(event, key)) return;
    if (layer.modal) return;
  }
}

function handleKeyUp(event: KeyboardEvent): void {
  const key = keyName(event);
  for (const layer of [...KEYS.layers]) {
    const now = layer.latest.current;
    if (now.onUp) now.onUp(event, key);
  }
}

function listen(): void {
  if (KEYS.isListening || typeof window === "undefined") return;
  KEYS.isListening = true;
  window.addEventListener("keydown", handleKeyDown);
  window.addEventListener("keyup", handleKeyUp);
}

function place(layer: Layer): void {
  let at = KEYS.layers.length;
  while (at > 0 && KEYS.layers[at - 1].seq > layer.seq) at--;
  KEYS.layers.splice(at, 0, layer);
}

function remove(layer: Layer): void {
  const at = KEYS.layers.indexOf(layer);
  if (at >= 0) KEYS.layers.splice(at, 1);
}

// `handler(event, key)`, key lowercased ("escape", "arrowleft", "z"); return true when taken.
// The newest handler and options are always the ones used, so fresh closures are fine.
// Options: `modal`, `typing` (false, "escape" or true), `active` (false sets the layer aside),
// `onUp(event, key)` for a key let go.
export function useKeys(handler: KeyHandler, { modal = false, typing = false, active = true, onUp = null }: KeysOptions = {}): void {
  const latest = useLatest<LayerState>({ handler, modal, typing, active, onUp });
  // Numbered while drawing, which goes parent first, so a dialog sits under the keys of what it holds.
  const layer = useRef<Layer | null>(null);
  if (!layer.current) layer.current = { latest, seq: ++KEYS.seq };
  const ownLayer = layer.current;
  // From the first paint, so a key pressed the moment a dialog opens is the dialog's.
  useLayoutEffect(() => {
    listen();
    place(ownLayer);
    return () => remove(ownLayer);
  }, []);
  useNewestWhenActive(ownLayer, active);
}

// A layer set aside and back (a drawer opened, a viewer shown) is the newest again.
function useNewestWhenActive(layer: Layer, active: boolean): void {
  const wasActive = useRef(active);
  useLayoutEffect(() => {
    if (active && !wasActive.current) {
      remove(layer);
      layer.seq = ++KEYS.seq;
      place(layer);
    }
    wasActive.current = active;
  }, [active]);
}
