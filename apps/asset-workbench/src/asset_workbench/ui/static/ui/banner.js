"use strict";

// Toasts: what was done, or what went wrong, dropping from under the title bar. The
// provider at the root holds them, and every page and stage (sprite-workbench's too,
// through the import map) reaches them through useBanner(). News leaves after a while;
// an error stays until it is closed, because it asks for something. The same message
// again counts up on the toast it already has instead of stacking.

import { createContext } from "../vendor/preact.module.js";
import { useCallback, useContext, useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { IconAlert, IconCheck, IconInfo, IconWarn, IconX } from "./icons.js";

const BannerContext = createContext(() => {});

// How long each kind shows; an error has no time and waits for its ×.
const SHOWN_MS = { info: 6000, done: 6000, warn: 10000, error: null };
// More than this and the oldest fold into "+N more".
const AT_ONCE = 3;
const ICONS = { info: IconInfo, done: IconCheck, warn: IconWarn, error: IconAlert };

let nextId = 1;

// What a call to showBanner asked for: (text | Error, isError) as it always was, or
// (text | Error, { kind, action: { label, onClick }, sticky, ms }).
export function toastOf(what, how) {
  const opts = typeof how === "object" && how !== null ? how : {};
  const error = typeof how === "boolean" ? how : what instanceof Error;
  const kind = opts.kind || (error ? "error" : "info");
  return {
    text: what instanceof Error ? what.message : String(what),
    kind: ICONS[kind] ? kind : "info",
    action: opts.action || null,
    sticky: opts.sticky ?? SHOWN_MS[kind] == null,
    ms: opts.ms || null,
  };
}

export function BannerProvider({ children }) {
  const [toasts, setToasts] = useState([]);
  const hovered = useRef(false);

  // One clock for every timed toast; while the pointer is on them, none leaves.
  const timed = toasts.some((t) => !t.sticky);
  useEffect(() => {
    if (!timed) return undefined;
    const timer = setInterval(() => {
      if (hovered.current) return;
      const now = Date.now();
      setToasts((all) => (all.some((t) => !t.sticky && t.until <= now) ? all.filter((t) => t.sticky || t.until > now) : all));
    }, 250);
    return () => clearInterval(timer);
  }, [timed]);

  const close = useCallback((id) => setToasts((all) => all.filter((t) => t.id !== id)), []);
  // Answers how to take this toast away again, for a caller whose news goes stale.
  const show = useCallback((what, how) => {
    const toast = toastOf(what, how);
    const until = Date.now() + (toast.ms || SHOWN_MS[toast.kind] || SHOWN_MS.info);
    let id = nextId++;
    setToasts((all) => {
      const same = all.find((t) => t.text === toast.text && t.kind === toast.kind);
      if (same) {
        id = same.id;
        return [...all.filter((t) => t !== same), { ...same, ...toast, count: same.count + 1, until }];
      }
      return [...all, { ...toast, id, count: 1, until }];
    });
    return () => close(id);
  }, []);

  const folded = Math.max(0, toasts.length - AT_ONCE);
  return html`<${BannerContext.Provider} value=${show}>
    ${children}
    ${toasts.length > 0 && html`<div class="toasts" onMouseEnter=${() => { hovered.current = true; }}
        onMouseLeave=${() => { hovered.current = false; }}>
      ${folded > 0 && html`<button type="button" class="btn tonal small toast-more" onClick=${() => setToasts([])}>
        +${folded} more · clear all</button>`}
      ${toasts.slice(folded).map((t) => html`<${Toast} key=${t.id} toast=${t} onClose=${() => close(t.id)} />`)}
    </div>`}
  <//>`;
}

function Toast({ toast, onClose }) {
  const Icon = ICONS[toast.kind];
  return html`<div class=${"toast " + toast.kind} role=${toast.kind === "error" ? "alert" : "status"}>
    <span class="toast-icon"><${Icon} size=${16} /></span>
    <div class="toast-body">
      <span class="toast-text">${toast.text}</span>
      ${toast.count > 1 && html`<span class="toast-count">×${toast.count}</span>`}
      ${toast.action && html`<button type="button" class="btn text small"
        onClick=${() => { toast.action.onClick(); onClose(); }}>${toast.action.label}</button>`}
    </div>
    <button type="button" class="icon-btn" aria-label="dismiss" title="dismiss" onClick=${onClose}><${IconX} size=${12} /></button>
  </div>`;
}

// The function that shows a toast: showBanner(text), showBanner(error), showBanner(text, true)
// for an error, or showBanner(text, { kind: "done" | "warn" | ..., action, sticky, ms }). It answers
// a function that closes the toast.
export function useBanner() {
  return useContext(BannerContext);
}
