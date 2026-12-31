// Toasts: what was done, or what went wrong, dropping from under the title bar. The
// provider at the root holds them, and every page and stage reaches them through
// useBanner(). News leaves after a while;
// an error stays until it is closed, because it asks for something. The same message
// again counts up on the toast it already has instead of stacking.
//
//   const showBanner = useBanner();
//   showBanner.done(`removed ${name}`);
//   showBanner.error(e);                                   // text or an Error
//   showBanner.info("…", { action: { label: "show", onClick } });
//   const close = showBanner.warn("…", { key: "comfy" });  // a key: one toast, changed in place
//   const done = showBanner.working("picking frames…", { progress: 34, detail: "124 of ~360" });
//   workingWhile(showBanner, "opening deer-walk…", promise);  // only once it has run a moment
//
// A working toast says what runs (a ring, a bar when `progress` is given, null while it is not
// known): it stays until its caller takes it away, and its action is the work's stop; its `link`,
// *jobs →*, goes to the work's row on the jobs page and leaves the toast where it is.

import type { ComponentChildren, JSX } from "preact";
import { createContext } from "../vendor/preact.module.js";
import { useCallback, useContext, useEffect, useMemo, useRef, useState } from "../vendor/hooks.module.js";
import { IconButton } from "./icon_button.js";
import { IconAlert, IconCheck, IconInfo, IconRing, IconWarn, IconX } from "./icons.js";
import type { IconProps } from "./icons.js";
import { ProgressBar } from "./progress_bar.js";
import { ServerError } from "../lib/api.js";
import { errorText, t } from "../lib/i18n.js";
import { classes } from "../lib/format.js";

type ToastKind = "info" | "done" | "warn" | "error" | "working";
export type ToastAction = { label: string; onClick: () => void };
export type ToastWhat = string | Error;
// How a toast is shown; every field may be left out.
export type ToastOptions = {
  kind?: ToastKind; // info unless said, or error for an Error
  action?: ToastAction | null; // one button beside the text; a click on it closes the toast
  link?: ToastAction | null; // a way to where the work is shown, before the action; the toast stays
  sticky?: boolean; // stays until closed (an error's default)
  ms?: number | null; // how long it shows, instead of its kind's time
  key?: string; // one toast per key: showing the key again changes that toast in place
  progress?: number | null; // a working toast's bar: 0-100, null while how far is not known
  detail?: string | null; // a working toast's second line: the count, the time
};
// What a call asked for, before the provider holds it.
type ToastAsked = { text: string; kind: ToastKind; action: ToastAction | null; link: ToastAction | null; sticky: boolean; ms: number | null; key: string | null;
  progress: number | null | undefined; detail: string | null };
// A toast as the provider holds it.
type Toast = ToastAsked & {
  id: number;
  count: number; // how many times it was shown, drawn as ×N past one
  until: number; // when a timed one leaves
  leases: number[]; // the callers still holding it; it leaves when the last lets go
};
export type CloseToast = () => void;
type Show = (what: ToastWhat) => CloseToast;
type ShowKind = (what: ToastWhat, opts?: ToastOptions) => CloseToast;
// What useBanner() answers: call it, or one of its kinds. Every call answers how to take
// that toast away again, for a caller whose news goes stale.
export type Toaster = Show & { info: ShowKind; done: ShowKind; warn: ShowKind; error: ShowKind; working: ShowKind };

// How long each kind shows; an error has no time and waits for its ×, a working one for its caller.
const SHOWN_MS: Record<ToastKind, number | null> = { info: 6000, done: 6000, warn: 10000, error: null, working: null };
// A done toast whose action is the way on to what was made: long enough to read it and take it.
export const ACTION_TOAST_MS = 15000;
// More than this and the oldest fold into "+N more".
const AT_ONCE = 3;
const IconWorking = ({ size }: IconProps) => <IconRing spin size={size} className="load-ring" />;
const ICONS = { info: IconInfo, done: IconCheck, warn: IconWarn, error: IconAlert, working: IconWorking };
// How long a wait runs before it is said: a quick one never flashes a toast.
export const WORKING_DELAY = 400;

let nextId = 1;
let nextLease = 1;

function toastOf(what: ToastWhat, opts: ToastOptions = {}): ToastAsked {
  const asked = opts.kind || (what instanceof Error ? "error" : "info");
  const kind: ToastKind = asked in ICONS ? asked : "info";
  return {
    text: what instanceof Error ? errorText(what) : String(what),
    kind,
    action: opts.action || null,
    link: opts.link || null,
    sticky: opts.sticky ?? SHOWN_MS[kind] == null,
    ms: opts.ms || null,
    key: opts.key || null,
    progress: opts.progress,
    detail: opts.detail || null,
  };
}

// The callable with its kinds, around one show.
function toaster(show: ShowKind): Toaster {
  const kinded = (kind: ToastKind): ShowKind => (what, opts = {}) => show(what, { ...opts, kind });
  return Object.assign((what: ToastWhat) => show(what), {
    info: kinded("info"), done: kinded("done"), warn: kinded("warn"), error: kinded("error"), working: kinded("working"),
  });
}

// `work` said as a working toast once it has run a moment (WORKING_DELAY), taken away when it
// settles. What it ends with (done, an error) is the caller's to say.
export function workingWhile<T>(toaster: Toaster, text: string, work: Promise<T>): Promise<T> {
  let close: CloseToast | null = null;
  const timer = setTimeout(() => { close = toaster.working(text); }, WORKING_DELAY);
  const settle = () => { clearTimeout(timer); close?.(); };
  work.then(settle, settle);
  return work;
}

const BannerContext = createContext<Toaster>(toaster(() => () => {}));

// The toasts with `toast` shown once more under `lease`. A key names the toast; without one, the
// same words of the same kind are the same toast. A keyed toast changed is that caller's news
// now; the same words again are one more holder.
function withShown(all: Toast[], toast: ToastAsked, lease: number): Toast[] {
  const until = Date.now() + (toast.ms || SHOWN_MS[toast.kind] || SHOWN_MS.info || 0);
  const same = all.find((held) => (toast.key ? held.key === toast.key : !held.key && held.text === toast.text && held.kind === toast.kind));
  if (!same) return [...all, { ...toast, id: nextId++, count: 1, until, leases: [lease] }];
  // A working toast changed is its count moving on, never the same news again.
  const isRepeat = same.text === toast.text && same.kind === toast.kind && toast.kind !== "working";
  return [...all.filter((held) => held !== same), {
    ...same, ...toast, until,
    count: isRepeat ? same.count + 1 : 1,
    leases: toast.key ? [lease] : [...same.leases, lease],
  }];
}

// The toasts with `lease` let go: a toast leaves once nobody else showed it too.
function withReleased(all: Toast[], lease: number): Toast[] {
  const held = all.find((toast) => toast.leases.includes(lease));
  if (!held) return all;
  const leases = held.leases.filter((kept) => kept !== lease);
  return leases.length ? all.map((toast) => (toast === held ? { ...toast, leases } : toast)) : all.filter((toast) => toast !== held);
}

// The toasts, and the ways to show, close and clear them. They live in the ref, so a show knows
// at once which toast it lands on; the state only draws them. One clock serves every timed
// toast; while the pointer is on them or the focus is in them (`holds`: tabbed to an undo), none
// leaves, and once both have left each timed toast is given a moment more, one after another, so
// none vanishes as the pointer or the focus goes.
type Holds = { pointer: boolean; focus: boolean };
const AFTER_HOVER = 2000; // ms a timed toast stays at least once the pointer and the focus leave the stack
const CLOCK_MS = 250; // how often the timed ones are looked at
const STAGGER = 600; // ms between the toasts leaving after it

function useToasts() {
  const live = useRef<Toast[]>([]);
  const [toasts, setToasts] = useState(live.current);
  const commit = useCallback((next: Toast[]) => { live.current = next; setToasts(next); }, []);
  const holds = useRef<Holds>({ pointer: false, focus: false });
  const hasTimed = toasts.some((toast) => !toast.sticky);
  useEffect(() => {
    if (!hasTimed) return undefined;
    const timer = setInterval(() => {
      if (holds.current.pointer || holds.current.focus) return;
      const now = Date.now();
      if (live.current.some((toast) => !toast.sticky && toast.until <= now)) commit(live.current.filter((toast) => toast.sticky || toast.until > now));
    }, CLOCK_MS);
    return () => clearInterval(timer);
  }, [hasTimed]);
  const close = useCallback((id: number) => commit(live.current.filter((toast) => toast.id !== id)), []);
  const show = useCallback((what: ToastWhat, opts?: ToastOptions) => {
    const lease = nextLease++;
    commit(withShown(live.current, toastOf(what, opts), lease));
    return () => {
      const next = withReleased(live.current, lease);
      if (next !== live.current) commit(next);
    };
  }, []);
  const hold = useCallback((by: keyof Holds) => { holds.current[by] = true; }, []);
  const unhold = useCallback((by: keyof Holds) => {
    holds.current[by] = false;
    if (holds.current.pointer || holds.current.focus) return;
    const now = Date.now();
    let at = 0;
    commit(live.current.map((toast) => (toast.sticky ? toast : { ...toast, until: Math.max(toast.until, now + AFTER_HOVER + STAGGER * at++) })));
  }, []);
  return { toasts, hold, unhold, commit, close, show };
}

export function BannerProvider({ children }: { children?: ComponentChildren }): JSX.Element {
  const { toasts, hold, unhold, commit, close, show } = useToasts();
  const value = useMemo(() => toaster(show), [show]);
  const folded = Math.max(0, toasts.length - AT_ONCE);
  // The stack is always there and polite, so what lands in it is read out, once: an error is no
  // alert of its own inside it, which would be read twice.
  return (
    <BannerContext.Provider value={value}>
      {children}
      <div class="toasts" aria-live="polite" onMouseEnter={() => hold("pointer")} onMouseLeave={() => unhold("pointer")}
        onFocusIn={() => hold("focus")} onFocusOut={(event) => leftStack(event) && unhold("focus")}>
        {folded > 0 && (
          <button type="button" class="btn tonal small toast-more" onClick={() => commit([])}>
            {t("+{n} more · clear all", { n: folded })}</button>
        )}
        {toasts.slice(folded).map((toast) => <ToastView key={toast.id} toast={toast} onClose={() => close(toast.id)} />)}
      </div>
    </BannerContext.Provider>
  );
}

// The focus went somewhere outside the stack (not to another of its toasts' buttons).
function leftStack(event: FocusEvent): boolean {
  const to = event.relatedTarget as Node | null;
  return !to || !(event.currentTarget as HTMLElement).contains(to);
}

function ToastView({ toast, onClose }: { toast: Toast; onClose: () => void }): JSX.Element {
  const Icon = ICONS[toast.kind];
  const { action, link } = toast;
  return (
    <div class={classes("toast", toast.kind)}>
      <span class="toast-icon"><Icon size="lg" /></span>
      <div class="toast-body">
        <span class="toast-text">{toast.text}</span>
        {toast.count > 1 && <span class="toast-count">×{toast.count}</span>}
        {toast.progress !== undefined && <ProgressBar percent={toast.progress} label={toast.text} className="toast-bar" />}
        {toast.detail && <span class="toast-count">{toast.detail}</span>}
        {link && <button type="button" class="btn text small toast-link" onClick={link.onClick}>{link.label}</button>}
        {action && (
          <button type="button" class="btn text small"
            onClick={() => { action.onClick(); onClose(); }}>{action.label}</button>
        )}
      </div>
      <IconButton icon={IconX} size="sm" label={t("dismiss")} onClick={onClose} />
    </div>
  );
}

// The catch of a step its caller waits on (a remove dialog's): the refusal is said, and false
// keeps the caller open. `api.remove(id).then(…).catch(refusedBy(showBanner))`
export const refusedBy = (showBanner: Toaster) => (error: Error): false => { showBanner.error(error); return false; };

// How a read of the one thing a place shows says that it failed (useAnswer's options): a thing that is
// gone is said and gone back from; a first read's failure is the place's own to draw (`CouldNotLoad`),
// a later one's a toast. `useAnswer(() => api.x(id), [id], goneOr(showBanner, onBack))`
export const goneOr = (showBanner: Toaster, onBack: () => void) => ({
  onError: (error: Error): void => { if (isGone(error)) { showBanner.error(error); onBack(); } },
  onErrorShown: (error: Error): void => { if (!isGone(error)) showBanner.error(error); },
});
const isGone = (error: Error): boolean => error instanceof ServerError && error.status === 404;

// The toaster: showBanner.done(text), .info, .warn, .error(text | Error), each with
// ToastOptions, or showBanner(text | Error) as news or an error. Each answers a CloseToast.
export function useBanner(): Toaster {
  return useContext(BannerContext);
}
