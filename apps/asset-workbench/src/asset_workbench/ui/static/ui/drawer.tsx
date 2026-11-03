// A side drawer: a panel over the right edge of its page (the catalog's item and cell editors,
// the library's and the frame sets' item drawers, the prompt library on the prompts step, the
// activity rail when it is not pinned), with a head (an optional `lead` such as an avatar or a
// thumbnail, the title, a hint or `meta` lines, and close), a scrolling body and a foot of
// actions. Unlike a Dialog it leaves the page usable beside it; Escape closes it, also from a
// field inside it.
//
// `side="bottom"` makes it a sheet over the foot of its page instead, rising from below (a
// board page, a swatch's colours). A sheet is for the one thing it opened on, so a press on the
// page around it closes it (and still reaches the page); a side drawer follows the tile picked.
//
// `scrim` dims the page under it lightly. The dimming takes no clicks: a tile under it can still
// be picked, and the drawer follows; `scrimCloses` makes a click on the dimming close it instead
// (the activity rail, which nothing under it follows). With a scrim it slides in, and slides away
// again when it closes, as it came.
//
// Who closes it: by default the drawer is open while it is drawn, and its parent stops drawing it
// in `onClose`. Closed from itself (Escape, ×) a scrimmed drawer first slides away, then asks;
// closed from outside it just goes. Given `open`, the drawer is drawn all the time and shows
// itself while `open` is true: `onClose` only asks, the parent sets `open` false, and the drawer
// slides away whoever closed it (the activity rail, closed by a jump from one of its rows).

import type { ComponentChildren, JSX, RefObject } from "preact";
import { useEffect, useLayoutEffect, useRef, useState } from "../vendor/hooks.module.js";
import { useKeys } from "../lib/keys.js";
import { IconX } from "./icons.js";
import { t } from "../lib/i18n.js";

// As long as style.css's rail-out and sheet-out run.
export const EXIT_MS = 180;

// Something drawn while `open`, and for `ms` after it turns false, so it can slide away:
// `shown` says whether to draw it, `leaving` whether it is on its way out (its CSS class).
// Reopened on the way out, it stays and comes back.
export function useExit(open: boolean, ms: number = EXIT_MS): { shown: boolean; leaving: boolean } {
  const was = useRef(open);
  const [isLeaving, setLeaving] = useState(false);
  const timer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);
  // Turned false on this very drawing, it is already leaving: nothing flickers away first.
  const isClosing = !open && (isLeaving || was.current);
  useLayoutEffect(() => {
    const before = was.current;
    was.current = open;
    clearTimeout(timer.current);
    if (open) { setLeaving(false); return; }
    if (!before) return;
    setLeaving(true);
    timer.current = setTimeout(() => setLeaving(false), ms);
  }, [open]);
  useEffect(() => () => clearTimeout(timer.current), []);
  return { shown: open || isClosing, leaving: isClosing };
}

// Whether the drawer is drawn and on its way out, and how it closes: see the head of this module.
function useDrawerClose(open: boolean | undefined, hasScrim: boolean, onClose: () => void) {
  const isControlled = open !== undefined;
  const exit = useExit(isControlled ? !!open : true);
  const isShown = !isControlled || (hasScrim ? exit.shown : !!open);
  const [isSelfLeaving, setSelfLeaving] = useState(false);
  const isLeaving = isControlled ? hasScrim && exit.leaving : isSelfLeaving;
  const latest = useRef(onClose);
  latest.current = onClose;
  const away = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);
  useEffect(() => () => clearTimeout(away.current), []);
  const close = () => {
    if (isControlled || !hasScrim) { onClose(); return; }
    if (isSelfLeaving) return;
    setSelfLeaving(true);
    away.current = setTimeout(() => latest.current(), EXIT_MS);
  };
  return { isShown, isLeaving, close };
}

// A sheet: a press on its page, outside it, closes it. Its menus and pickers are drawn inside it.
// Listened for from the commit that shows it, not after the paint, so a press the moment it
// appears closes it too.
function useSheetPressAway(aside: RefObject<HTMLElement | null>, isSheet: boolean, isShown: boolean, close: () => void): void {
  const closer = useRef(close);
  closer.current = close;
  useLayoutEffect(() => {
    const page = isSheet && isShown ? aside.current?.parentElement : null;
    if (!page) return undefined;
    const away = (event: PointerEvent) => {
      if (event.button === 0 && !aside.current?.contains(event.target as Node)) closer.current();
    };
    page.addEventListener("pointerdown", away, true);
    return () => page.removeEventListener("pointerdown", away, true);
  }, [isSheet, isShown]);
}

type DrawerHeadProps = {
  title: ComponentChildren;
  titleTip?: string;
  hint?: ComponentChildren;
  meta: ReadonlyArray<ComponentChildren>;
  lead: ComponentChildren;
  actions: ComponentChildren;
  closeLabel: string;
  onClose: () => void;
};

function DrawerHead({ title, titleTip, hint, meta, lead, actions, closeLabel, onClose }: DrawerHeadProps): JSX.Element {
  return (
    <div class="cat-drawer-head">
      {lead}
      <div class="grow drawer-title"><h2 title={titleTip}>{title}</h2>{hint && <div class="hint">{hint}</div>}
        {meta.filter(Boolean).map((line, at) => <div class="hint" key={at}>{line}</div>)}</div>
      {actions}
      <button type="button" class="icon-btn" title={closeLabel || t("close")} aria-label={closeLabel || t("close")} onClick={onClose}><IconX size="md" /></button>
    </div>
  );
}

// label   the accessible name (defaults to the title, when that is text)
// meta    lines under the title, each a hint (or a node)
// titleTip  a tooltip on the title (the full name or path)
// actions controls drawn in the head before close (a board page's view switch)
// side    "right" (the default) or "bottom"
// open    when given, the drawer shows and hides itself by it (see above)
// scrimCloses  a click on the scrim closes it (with `scrim`)
// escape  false leaves Escape to the caller's keymap (the activity rail's is the shell's)
// autoFocus  takes the focus when it opens, so the keyboard works in it at once
// closeLabel  close's name and tooltip ("close")
type DrawerProps = {
  title: ComponentChildren;
  titleTip?: string;
  hint?: ComponentChildren;
  meta?: ReadonlyArray<ComponentChildren>;
  lead?: ComponentChildren;
  actions?: ComponentChildren;
  label?: string;
  onClose: () => void;
  foot?: ComponentChildren;
  scrim?: boolean;
  scrimCloses?: boolean;
  escape?: boolean;
  autoFocus?: boolean;
  closeLabel?: string;
  open?: boolean;
  side?: "right" | "bottom";
  className?: string;
  children?: ComponentChildren;
};

export function Drawer({ title, titleTip, hint, meta = [], lead = null, actions = null, label, onClose, foot, scrim = false,
  scrimCloses = false, escape = true, autoFocus = false, closeLabel = "", open, side = "right", className = "", children }: DrawerProps): JSX.Element | null {
  const { isShown, isLeaving, close } = useDrawerClose(open, scrim, onClose);
  // Still Escape's while it slides away, so a second press does not fall through to the page.
  useKeys((_event: KeyboardEvent, key: string) => key === "escape" && (close(), true), { typing: "escape", active: isShown && escape });
  const aside = useRef<HTMLElement | null>(null);
  useSheetPressAway(aside, side === "bottom", isShown, close);
  // Without preventScroll the browser scrolls a clipped holder to the drawer while it is still off screen.
  useEffect(() => {
    if (autoFocus && isShown && !isLeaving) aside.current?.focus({ preventScroll: true });
  }, [autoFocus, isShown && !isLeaving]);
  if (!isShown) return null;
  const panel = (
    <aside ref={aside} class={"cat-drawer" + (side === "bottom" ? " bottom" : "") + (isLeaving ? " leaving" : "") + (className ? " " + className : "")}
      role="dialog" aria-label={label || (title as string)} tabIndex={autoFocus ? -1 : undefined}>
      <DrawerHead title={title} titleTip={titleTip} hint={hint} meta={meta} lead={lead} actions={actions} closeLabel={closeLabel} onClose={close} />
      <div class="cat-drawer-body">{children}</div>
      {foot && <div class="cat-drawer-foot">{foot}</div>}
    </aside>
  );
  if (!scrim) return panel;
  const scrimClass = "drawer-scrim" + (scrimCloses ? " closes" : "") + (isLeaving ? " leaving" : "");
  return <><div class={scrimClass} aria-hidden="true" onClick={scrimCloses ? close : undefined}></div>{panel}</>;
}
