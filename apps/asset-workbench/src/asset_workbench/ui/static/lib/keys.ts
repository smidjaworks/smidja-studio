// The one place keys are handled. Every part of the page that answers keys -- a dialog, the
// viewer, a drawer, a grid's cursor, the edit canvas -- is a layer. Layers stack in the order
// they were first drawn: a part drawn later (a dialog opened over the page, a picker inside the
// dialog) is above what was there, and hears a key first. A layer's handler returns true when it
// took the key, and the key goes no further; a modal layer (a dialog, the viewer) ends the search
// whether it took the key or not, so nothing under it answers while it is open. A part of the page
// first drawn while a modal is open (a place still loading as settings was opened) goes under it:
// only what the modal holds (`InsideModal`, which `Dialog` and `ViewerShell` say) goes on top.
//
// While the user is typing in a field a layer hears nothing, unless it asks: `typing: "escape"`
// hears Escape (a dialog closes from inside its own search box), `typing: true` hears every key.
// A tick box or a slider keeps only the keys that move it; the page has the rest.
// A key let go (`onUp`) reaches every layer, so a held key is never left down; when the window
// loses the focus the keys still down count as let go, since their keyup goes to another window.
//
// The stack is kept on `window`, so a build page served on its own (sprite-workbench's stages)
// shares it with the app, and a dialog of this app covers a build page's keys too.

import { createContext } from "../vendor/preact.module.js";
import { useContext, useLayoutEffect, useRef } from "../vendor/hooks.module.js";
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

// Whether the part being drawn is held by a modal: what draws one wraps what it holds in it.
export const InsideModal = createContext(false);

const ARROWS = ["arrowleft", "arrowright", "arrowup", "arrowdown"];

// The inputs that take no text, and the keys each keeps for itself.
const KEYS_OF_INPUT: Record<string, ReadonlyArray<string>> = {
  range: [...ARROWS, "home", "end", "pageup", "pagedown"],
  checkbox: [" "],
  radio: [" ", ...ARROWS],
};

// Whether a key is going into a field rather than to the page. A click leaves a slider or a tick
// box focused, so only its own keys are its; any other event there (a paste) is the page's.
export function isTyping(event: Event): boolean {
  const target = event.target as HTMLElement | null;
  if (!target) return false;
  const own = target.tagName === "INPUT" ? KEYS_OF_INPUT[(target as HTMLInputElement).type] : undefined;
  if (own) return own.includes(keyName(event as KeyboardEvent));
  return /^(INPUT|TEXTAREA|SELECT)$/.test(target.tagName) || !!target.isContentEditable;
}

// Whether a key was pressed on a button or a link, which take space and Enter for themselves.
export const isOnControl = (event: KeyboardEvent): boolean =>
  !!event.target && /^(BUTTON|A)$/.test((event.target as HTMLElement).tagName);

const keyName = (event: KeyboardEvent): string => (event.key || "").toLowerCase();

// The keys down now, each with the event that pressed it.
const DOWN = new Map<string, KeyboardEvent>();
const downName = (event: KeyboardEvent): string => event.code || keyName(event);

function handleKeyDown(event: KeyboardEvent): void {
  DOWN.set(downName(event), event);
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
  DOWN.delete(downName(event));
  letGo(event);
}

function letGoOfAll(): void {
  const held = [...DOWN.values()];
  DOWN.clear();
  held.forEach(letGo);
}

function letGo(event: KeyboardEvent): void {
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
  window.addEventListener("blur", letGoOfAll);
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

const UNDER_STEP = 1e-6; // numbers between a modal and the layer before it, in the order given

// The number of a layer drawn now: the newest, or for one that is `isUnder` what is open, just
// before the first open modal.
function nextSeq(isUnder: boolean): number {
  const newest = ++KEYS.seq;
  const modal = isUnder ? KEYS.layers.find(({ latest }) => latest.current.modal && latest.current.active !== false) : undefined;
  return modal ? modal.seq - 1 + newest * UNDER_STEP : newest;
}

// `handler(event, key)`, key lowercased ("escape", "arrowleft", "z"); return true when taken.
// The newest handler and options are always the ones used, so fresh closures are fine.
// Options: `modal`, `typing` (false, "escape" or true), `active` (false sets the layer aside),
// `onUp(event, key)` for a key let go (the event that pressed it, when the window lost the focus).
export function useKeys(handler: KeyHandler, { modal = false, typing = false, active = true, onUp = null }: KeysOptions = {}): void {
  const latest = useLatest<LayerState>({ handler, modal, typing, active, onUp });
  // Numbered while drawing, which goes parent first, so a dialog sits under the keys of what it holds.
  const layer = useRef<Layer | null>(null);
  const isUnder = !useContext(InsideModal) && !modal;
  if (!layer.current) layer.current = { latest, seq: nextSeq(isUnder) };
  const ownLayer = layer.current;
  // From the first paint, so a key pressed the moment a dialog opens is the dialog's.
  useLayoutEffect(() => {
    listen();
    place(ownLayer);
    return () => remove(ownLayer);
  }, []);
  useNewestWhenActive(ownLayer, active, isUnder);
}

// A layer set aside and back (a drawer opened, a viewer shown) is the newest again.
function useNewestWhenActive(layer: Layer, active: boolean, isUnder: boolean): void {
  const wasActive = useRef(active);
  useLayoutEffect(() => {
    if (active && !wasActive.current) {
      remove(layer);
      layer.seq = nextSeq(isUnder);
      place(layer);
    }
    wasActive.current = active;
  }, [active]);
}
