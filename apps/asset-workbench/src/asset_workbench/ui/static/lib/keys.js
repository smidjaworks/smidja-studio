"use strict";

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
// sprite-workbench's pages are served beside this app and keep a copy of this file (the two share
// no package); both copies share one stack through `window`, so a dialog of this app covers a
// build page's keys too. Keep the copies the same: tests/ui/test_keys_copy.py compares them.

import { useLayoutEffect, useRef } from "../vendor/hooks.module.js";

const KEYS = (() => {
  const fresh = { layers: [], listening: false, seq: 0 };
  if (typeof window === "undefined") return fresh;
  if (!window.__workbenchKeys) window.__workbenchKeys = fresh;
  return window.__workbenchKeys;
})();

// Whether a key is going into a field rather than to the page.
export function isTyping(event) {
  const target = event.target;
  return !!target && (/^(INPUT|TEXTAREA|SELECT)$/.test(target.tagName) || !!target.isContentEditable);
}

function down(event) {
  const typing = isTyping(event);
  const key = (event.key || "").toLowerCase();
  for (let i = KEYS.layers.length - 1; i >= 0; i--) {
    const now = KEYS.layers[i].latest.current;
    if (now.active === false) continue;
    const hears = !typing || now.typing === true || (now.typing === "escape" && key === "escape");
    if (hears && now.handler && now.handler(event, key)) return;
    if (now.modal) return;
  }
}

function up(event) {
  const key = (event.key || "").toLowerCase();
  for (const layer of [...KEYS.layers]) {
    const now = layer.latest.current;
    if (now.onUp) now.onUp(event, key);
  }
}

function listen() {
  if (KEYS.listening || typeof window === "undefined") return;
  KEYS.listening = true;
  window.addEventListener("keydown", down);
  window.addEventListener("keyup", up);
}

// `handler(event, key)`, key lowercased ("escape", "arrowleft", "z"); return true when taken.
// The newest handler and options are always the ones used, so fresh closures are fine.
// Options: `modal`, `typing` (false, "escape" or true), `active` (false sets the layer aside),
// `onUp(event, key)` for a key let go.
/**
 * @param {(event: KeyboardEvent, key: string) => boolean | void} handler
 * @param {{ modal?: boolean, typing?: boolean | "escape", active?: boolean, onUp?: ((event: KeyboardEvent, key: string) => void) | null }} [options]
 */
export function useKeys(handler, { modal = false, typing = false, active = true, onUp = null } = {}) {
  const latest = useRef(null);
  latest.current = { handler, modal, typing, active, onUp };
  // Numbered while drawing, which goes parent first, so a dialog sits under the keys of what it holds.
  const layer = useRef(null);
  if (!layer.current) layer.current = { latest, seq: ++KEYS.seq };
  // From the first paint, so a key pressed the moment a dialog opens is the dialog's.
  useLayoutEffect(() => {
    listen();
    place(layer.current);
    return () => remove(layer.current);
  }, []);
  // A layer set aside and back (a drawer opened, a viewer shown) is the newest again.
  const wasActive = useRef(active);
  useLayoutEffect(() => {
    if (active && !wasActive.current) {
      remove(layer.current);
      layer.current.seq = ++KEYS.seq;
      place(layer.current);
    }
    wasActive.current = active;
  }, [active]);
}

function place(layer) {
  let at = KEYS.layers.length;
  while (at > 0 && KEYS.layers[at - 1].seq > layer.seq) at--;
  KEYS.layers.splice(at, 0, layer);
}

function remove(layer) {
  const at = KEYS.layers.indexOf(layer);
  if (at >= 0) KEYS.layers.splice(at, 1);
}
