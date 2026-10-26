// @ts-check
"use strict";

// Toasts: what was done, or what went wrong, dropping from under the title bar. The
// provider at the root holds them, and every page and stage (sprite-workbench's too,
// through the import map) reaches them through useBanner(). News leaves after a while;
// an error stays until it is closed, because it asks for something. The same message
// again counts up on the toast it already has instead of stacking.
//
//   const showBanner = useBanner();
//   showBanner.done(`removed ${name}`);
//   showBanner.error(e);                                   // text or an Error
//   showBanner.info("…", { action: { label: "show", onClick } });
//   const close = showBanner.warn("…", { key: "comfy" });  // a key: one toast, changed in place
//
// showBanner(what, true) and showBanner(what, { kind }) are the older spelling and still work.

import { createContext } from "../vendor/preact.module.js";
import { useCallback, useContext, useEffect, useMemo, useRef, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { IconAlert, IconCheck, IconInfo, IconWarn, IconX } from "./icons.js";
import { errorText, t } from "../lib/i18n.js";

/** @typedef {"info" | "done" | "warn" | "error"} ToastKind */
/** @typedef {{ label: string, onClick: () => void }} ToastAction */
/** @typedef {string | Error} ToastWhat */
/**
 * How a toast is shown; every field may be left out.
 * @typedef {object} ToastOptions
 * @property {ToastKind} [kind] info unless said, or error for an Error
 * @property {ToastAction | null} [action] one button beside the text; a click on it closes the toast
 * @property {boolean} [sticky] stays until closed (an error's default)
 * @property {number | null} [ms] how long it shows, instead of its kind's time
 * @property {string} [key] one toast per key: showing the key again changes that toast in place
 */
/**
 * A toast as the provider holds it.
 * @typedef {object} Toast
 * @property {number} id
 * @property {string} text
 * @property {ToastKind} kind
 * @property {ToastAction | null} action
 * @property {boolean} sticky
 * @property {number | null} ms
 * @property {string | null} key
 * @property {number} count how many times it was shown, drawn as ×N past one
 * @property {number} until when a timed one leaves
 * @property {number[]} leases the callers still holding it; it leaves when the last lets go
 */
/** @typedef {() => void} CloseToast */
/** @typedef {(what: ToastWhat, opts?: ToastOptions) => CloseToast} ShowKind */
/**
 * What useBanner() answers: call it, or one of its kinds. Every call answers how to take
 * that toast away again, for a caller whose news goes stale.
 * @typedef {((what: ToastWhat, how?: boolean | ToastOptions) => CloseToast)
 *   & { info: ShowKind, done: ShowKind, warn: ShowKind, error: ShowKind }} Toaster
 */

// How long each kind shows; an error has no time and waits for its ×.
/** @type {Record<ToastKind, number | null>} */
const SHOWN_MS = { info: 6000, done: 6000, warn: 10000, error: null };
// More than this and the oldest fold into "+N more".
const AT_ONCE = 3;
const ICONS = { info: IconInfo, done: IconCheck, warn: IconWarn, error: IconAlert };

let nextId = 1;
let nextLease = 1;

/**
 * What a call asked for: (text | Error, isError), or (text | Error, ToastOptions).
 * @param {ToastWhat} what
 * @param {boolean | ToastOptions} [how]
 */
export function toastOf(what, how) {
  const opts = typeof how === "object" && how !== null ? how : {};
  const error = typeof how === "boolean" ? how : what instanceof Error;
  const asked = opts.kind || (error ? "error" : "info");
  /** @type {ToastKind} */
  const kind = asked in ICONS ? asked : "info";
  return {
    text: what instanceof Error ? errorText(what) : String(what),
    kind,
    action: opts.action || null,
    sticky: opts.sticky ?? SHOWN_MS[kind] == null,
    ms: opts.ms || null,
    key: opts.key || null,
  };
}

/**
 * The callable with its kinds, around one show.
 * @param {(what: ToastWhat, how?: boolean | ToastOptions) => CloseToast} show
 * @returns {Toaster}
 */
function toaster(show) {
  const kinded = (/** @type {ToastKind} */ kind) => (/** @type {ToastWhat} */ what, /** @type {ToastOptions} */ opts = {}) =>
    show(what, { ...opts, kind });
  return Object.assign((/** @type {ToastWhat} */ what, /** @type {boolean | ToastOptions} */ how) => show(what, how), {
    info: kinded("info"), done: kinded("done"), warn: kinded("warn"), error: kinded("error"),
  });
}

const BannerContext = createContext(toaster(() => () => {}));

/** @param {{ children?: any }} props */
export function BannerProvider({ children }) {
  // The toasts live in the ref, so a show knows at once which toast it lands on; the state
  // only draws them.
  const live = useRef(/** @type {Toast[]} */ ([]));
  const [toasts, setToasts] = useState(live.current);
  const commit = useCallback((/** @type {Toast[]} */ next) => { live.current = next; setToasts(next); }, []);
  const hovered = useRef(false);

  // One clock for every timed toast; while the pointer is on them, none leaves.
  const timed = toasts.some((t) => !t.sticky);
  useEffect(() => {
    if (!timed) return undefined;
    const timer = setInterval(() => {
      if (hovered.current) return;
      const now = Date.now();
      if (live.current.some((t) => !t.sticky && t.until <= now)) commit(live.current.filter((t) => t.sticky || t.until > now));
    }, 250);
    return () => clearInterval(timer);
  }, [timed]);

  const close = useCallback((/** @type {number} */ id) => commit(live.current.filter((t) => t.id !== id)), []);
  // A caller letting go: the toast leaves once nobody else showed it too.
  const release = useCallback((/** @type {number} */ lease) => {
    const held = live.current.find((t) => t.leases.includes(lease));
    if (!held) return;
    const leases = held.leases.filter((l) => l !== lease);
    commit(leases.length ? live.current.map((t) => (t === held ? { ...t, leases } : t)) : live.current.filter((t) => t !== held));
  }, []);

  const show = useCallback((/** @type {ToastWhat} */ what, /** @type {boolean | ToastOptions | undefined} */ how) => {
    const toast = toastOf(what, how);
    const until = Date.now() + (toast.ms || SHOWN_MS[toast.kind] || SHOWN_MS.info || 0);
    const lease = nextLease++;
    const all = live.current;
    // A key names the toast; without one, the same words of the same kind are the same toast.
    const same = all.find((t) => (toast.key ? t.key === toast.key : !t.key && t.text === toast.text && t.kind === toast.kind));
    if (same) {
      // A keyed toast changed is that caller's news now; the same words again are one more holder.
      const repeat = same.text === toast.text && same.kind === toast.kind;
      commit([...all.filter((t) => t !== same), {
        ...same, ...toast, until,
        count: repeat ? same.count + 1 : 1,
        leases: toast.key ? [lease] : [...same.leases, lease],
      }]);
    } else {
      commit([...all, { ...toast, id: nextId++, count: 1, until, leases: [lease] }]);
    }
    return () => release(lease);
  }, []);

  const value = useMemo(() => toaster(show), [show]);
  const folded = Math.max(0, toasts.length - AT_ONCE);
  // The stack is always there, so what lands in it is read out; an error is an alert of its own.
  return html`<${BannerContext.Provider} value=${value}>
    ${children}
    <div class="toasts" aria-live="polite" onMouseEnter=${() => { hovered.current = true; }}
        onMouseLeave=${() => { hovered.current = false; }}>
      ${folded > 0 && html`<button type="button" class="btn tonal small toast-more" onClick=${() => commit([])}>
        ${t("+{n} more · clear all", { n: folded })}</button>`}
      ${toasts.slice(folded).map((toast) => html`<${ToastView} key=${toast.id} toast=${toast} onClose=${() => close(toast.id)} />`)}
    </div>
  <//>`;
}

/** @param {{ toast: Toast, onClose: () => void }} props */
function ToastView({ toast, onClose }) {
  const Icon = ICONS[toast.kind];
  const { action } = toast;
  return html`<div class=${"toast " + toast.kind} role=${toast.kind === "error" ? "alert" : undefined}>
    <span class="toast-icon"><${Icon} size="lg" /></span>
    <div class="toast-body">
      <span class="toast-text">${toast.text}</span>
      ${toast.count > 1 && html`<span class="toast-count">×${toast.count}</span>`}
      ${action && html`<button type="button" class="btn text small"
        onClick=${() => { action.onClick(); onClose(); }}>${action.label}</button>`}
    </div>
    <button type="button" class="icon-btn" aria-label=${t("dismiss")} title=${t("dismiss")} onClick=${onClose}><${IconX} size="sm" /></button>
  </div>`;
}

/**
 * The toaster: showBanner.done(text), .info, .warn, .error(text | Error), each with
 * ToastOptions; or showBanner(what, true | ToastOptions) as before. Each answers a CloseToast.
 * @returns {Toaster}
 */
export function useBanner() {
  return useContext(BannerContext);
}
