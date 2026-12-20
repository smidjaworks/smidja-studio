// A side drawer: a panel over the right edge of its page (the catalog's item and cell editors,
// the library's and the frame sets' item drawers, the prompt library on the prompts step, the
// activity rail and the board's chat when they are not pinned), with a head (an optional `lead`
// such as an avatar or a thumbnail, the title, a hint or `meta` lines, and close), a scrolling
// body and a foot of actions. Unlike a Dialog it leaves the page usable beside it; Escape closes
// it, also from a field inside it. It slides in from the right, and slides away again when it
// closes, as it came; `still` draws it in place (a drawer taking over from one already open, as
// the catalog's follows the tile picked).
//
// `side="bottom"` makes it a sheet over the foot of its page instead, rising from below (a
// board page, a swatch's colours). A sheet is for the one thing it opened on, so a press on the
// page around it closes it (and still reaches the page); a side drawer follows the tile picked.
// `pressAway={false}` keeps a sheet through such a press (the board's chat, which reads what is
// selected on the canvas beside it).
//
// `scrim` dims the page under it lightly. The dimming takes no clicks: a tile under it can still
// be picked, and the drawer follows; `scrimCloses` makes a click on the dimming close it instead
// (the activity rail, which nothing under it follows).
//
// Who closes it: by default the drawer is open while it is drawn, and its parent stops drawing it
// in `onClose`. Closed from itself (Escape, ×) it first slides away, then asks; closed from
// outside (a save that stops drawing it) it just goes. Given `open`, the drawer is drawn all the
// time and shows itself while `open` is true: `onClose` only asks, the parent sets `open` false,
// and the drawer slides away whoever closed it (the activity rail, closed by a jump from one of
// its rows; the board's chat).
//
// `docked` makes it a column of its page instead of a panel over it (a pinned activity rail or
// chat): drawn in place, as wide as it is, with no slide, no Escape and no scrim; its × still
// asks `onClose`.

import type { ComponentChildren, JSX, RefObject } from "preact";
import { useEffect, useLayoutEffect, useRef, useState } from "../vendor/hooks.module.js";
import { useKeys } from "../lib/keys.js";
import { IconX } from "./icons.js";
import { t } from "../lib/i18n.js";
import { classes } from "../lib/format.js";

// As long as style.css's rail-out and sheet-out run.
const EXIT_MS = 180;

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

// An uncontrolled drawer closing itself: it slides away first, then asks its parent. Unmounted
// meanwhile (its parent drew another in its place) the ask is dropped: that one is already gone.
function useSelfClose(onClose: () => void): { isLeaving: boolean; close: () => void } {
  const [isLeaving, setLeaving] = useState(false);
  const latest = useRef(onClose);
  latest.current = onClose;
  const away = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);
  useEffect(() => () => clearTimeout(away.current), []);
  const close = () => {
    if (isLeaving) return;
    setLeaving(true);
    away.current = setTimeout(() => latest.current(), EXIT_MS);
  };
  return { isLeaving, close };
}

// Whether the page drew a drawer the last time round: a drawer opened now is taking over from it
// (the catalog's, keyed by the thing picked), so it is drawn `still`, in place.
export function useWasOpen(isOpen: boolean): boolean {
  const was = useRef(false);
  const before = was.current;
  was.current = isOpen;
  return before;
}

// Whether the drawer is drawn and on its way out, and how it closes: see the head of this module.
// Docked, it is drawn as long as its parent draws it and goes at once.
function useDrawerClose(open: boolean | undefined, docked: boolean, onClose: () => void) {
  const isControlled = open !== undefined && !docked;
  const exit = useExit(isControlled ? !!open : true);
  const self = useSelfClose(onClose);
  if (docked) return { isShown: true, isLeaving: false, close: onClose };
  if (isControlled) return { isShown: exit.shown, isLeaving: exit.leaving, close: onClose };
  return { isShown: true, isLeaving: self.isLeaving, close: self.close };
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
// still   drawn in place, with no slide in (one taking over from a drawer already open); read as it mounts
// docked  a column (or a band) of its page, not a panel over it (see above)
// pressAway  false keeps a sheet open through a press on the page around it
// scrimCloses  a click on the scrim closes it (with `scrim`)
// escape  false leaves Escape to the caller's keymap (the activity rail's is the shell's)
// autoFocus  takes the focus when it opens, so the keyboard works in it at once
// closeLabel  close's name and tooltip ("close")
// grip    drawn first in the panel, over its top edge (a sheet's handle to resize it by)
// style   the panel's own style (a sheet's height, as a custom property)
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
  still?: boolean;
  docked?: boolean;
  pressAway?: boolean;
  side?: "right" | "bottom";
  className?: string;
  grip?: ComponentChildren;
  style?: string;
  children?: ComponentChildren;
};

// With `autoFocus` the drawer takes the focus as it shows, with preventScroll (without it the
// browser scrolls a clipped holder to the drawer while it is still off screen), and gives it back
// to what had it as it goes, as a Dialog does, unless the focus has meanwhile moved on outside it.
function useFocusInAndBack(aside: RefObject<HTMLElement | null>, isActive: boolean): void {
  useEffect(() => {
    if (!isActive) return;
    const before = document.activeElement as HTMLElement | null;
    aside.current?.focus({ preventScroll: true });
    return () => {
      const now = document.activeElement;
      const isInside = !now || now === document.body || Boolean(aside.current?.contains(now));
      if (isInside && before && before !== document.body && before.isConnected) before.focus({ preventScroll: true });
    };
  }, [isActive]);
}

const classesOf = (side: string, isLeaving: boolean, still: boolean, docked: boolean, className: string): string =>
  classes("cat-drawer", side === "bottom" && "bottom", isLeaving && "leaving", still && "still", docked && "docked", className);

export function Drawer({ title, titleTip, hint, meta = [], lead = null, actions = null, label, onClose, foot, scrim = false, scrimCloses = false,
  escape = true, autoFocus = false, closeLabel = "", open, still = false, docked = false, pressAway = true, side = "right", className = "", grip = null, style, children }: DrawerProps): JSX.Element | null {
  const { isShown, isLeaving, close } = useDrawerClose(open, docked, onClose);
  const [isStill] = useState(still);
  // Still Escape's while it slides away, so a second press does not fall through to the page.
  useKeys((_event: KeyboardEvent, key: string) => key === "escape" && (close(), true), { typing: "escape", active: isShown && escape && !docked });
  const aside = useRef<HTMLElement | null>(null);
  useSheetPressAway(aside, side === "bottom" && !docked && pressAway, isShown, close);
  useFocusInAndBack(aside, autoFocus && isShown && !isLeaving);
  if (!isShown) return null;
  const panel = (
    <section ref={aside} class={classesOf(side, isLeaving, isStill, docked, className)}
      role={docked ? "complementary" : "dialog"} aria-label={label || (title as string)} tabIndex={autoFocus ? -1 : undefined} style={style}>
      {grip}
      <DrawerHead title={title} titleTip={titleTip} hint={hint} meta={meta} lead={lead} actions={actions} closeLabel={closeLabel} onClose={close} />
      <div class="cat-drawer-body">{children}</div>
      {foot && <div class="cat-drawer-foot">{foot}</div>}
    </section>
  );
  if (!scrim || docked) return panel;
  const scrimClass = "drawer-scrim" + (scrimCloses ? " closes" : "") + (isLeaving ? " leaving" : "");
  return <><div class={scrimClass} aria-hidden="true" onClick={scrimCloses ? close : undefined}></div>{panel}</>;
}
