// A choice's hover card (TODO canvas 2026-11-24, 2A): what a choice does before it is chosen, and
// why it is off here when it is. It wraps one control; resting the pointer on it a moment, or
// reaching it with the keyboard, opens HelpTip's popover (HelpPop, the same `.dd-list.help-pop`, so
// help has one look) under it: `title`, the help line `guide`'s section of the guide opens with,
// `note` (a warning when `warn`: the reason the control is greyed) and "read more in the guide →",
// which closes it and opens the guide drawer at that section.
//
// The card is a `role=tooltip` the control names in aria-describedby while it shows; it takes no
// focus, and Tab from the control reaches its guide link. It stays open while the pointer crosses
// from the control into the card (a short grace), so the link can be pressed; the pointer leaving
// both, a press on the control, Escape or the focus leaving closes it. A click's focus opens
// nothing (only a focus the keyboard gave, `:focus-visible`). Nothing animates.
//
// The wrapper is `display: contents`, so the control keeps its place in its row or grid; the card
// is placed under the control itself (its first element). The control carries no `title`: the
// card is its words. A disabled control that has a card stays focusable (aria-disabled), or it
// could never say why (Segmented does this for an option with a `wrap`).

import type { JSX, RefObject } from "preact";
import { cloneElement } from "../vendor/preact.module.js";
import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { openGuide } from "../lib/guide_link.js";
import { nextId, useAnchoredList } from "./anchored_list.js";
import { HelpPop } from "./help_tip.js";
import type { HelpTipProps } from "./help_tip.js";

const OPEN_MS = 400; // how long the pointer rests on the control before its card opens
const GRACE_MS = 200; // how long the pointer has to cross from the control into the card

export type HoverTipProps = HelpTipProps & { warn?: boolean; children: JSX.Element };

type Timer = ReturnType<typeof setTimeout> | null;

// Whether the card shows, set now or after a wait; a new wish cancels the one still waiting.
function useTipOpen() {
  const [isOpen, setOpen] = useState(false);
  const timer = useRef<Timer>(null);
  const cancel = () => {
    if (timer.current) clearTimeout(timer.current);
    timer.current = null;
  };
  const later = (open: boolean, ms: number) => {
    cancel();
    timer.current = setTimeout(() => { timer.current = null; setOpen(open); }, ms);
  };
  const now = (open: boolean) => { cancel(); setOpen(open); };
  useEffect(() => cancel, []);
  return { isOpen, later, now, cancel };
}

type TipOpen = ReturnType<typeof useTipOpen>;

// The wrapper's handlers: the pointer coming and going (moving between the control's own parts,
// or into the card, is neither), a press on the control, the keyboard's focus, and Escape.
function tipHandlers(wrapRef: RefObject<HTMLElement | null>, popRef: RefObject<HTMLElement | null>, tip: TipOpen) {
  const within = (node: EventTarget | null) => node instanceof Node && !!wrapRef.current?.contains(node);
  return {
    onPointerOver: (event: PointerEvent) => {
      if (within(event.relatedTarget)) return;
      if (tip.isOpen) tip.cancel();
      else tip.later(true, OPEN_MS);
    },
    onPointerOut: (event: PointerEvent) => {
      if (within(event.relatedTarget)) return;
      if (tip.isOpen) tip.later(false, GRACE_MS);
      else tip.cancel();
    },
    onPointerDown: (event: PointerEvent) => {
      if (!(event.target instanceof Node && popRef.current?.contains(event.target))) tip.now(false);
    },
    onFocusIn: (event: FocusEvent) => {
      const control = wrapRef.current?.firstElementChild;
      if (control && event.target === control && control.matches(":focus-visible")) tip.now(true);
    },
    onFocusOut: (event: FocusEvent) => { if (!within(event.relatedTarget)) tip.now(false); },
    onKeyDown: (event: KeyboardEvent) => {
      if (event.key !== "Escape" || !tip.isOpen) return;
      event.preventDefault();
      event.stopPropagation();
      tip.now(false);
    },
  };
}

export function HoverTip({ title, guide, note, warn = false, children }: HoverTipProps): JSX.Element {
  const [id] = useState(() => nextId("hover-tip"));
  const wrapRef = useRef<HTMLSpanElement | null>(null);
  const popRef = useRef<HTMLDivElement | null>(null);
  const tip = useTipOpen();
  // The card goes under the control, the wrapper's first element (the wrapper itself has no box).
  const controlRef = { get current() { return (wrapRef.current?.firstElementChild as HTMLElement | null) ?? null; } };
  const style = useAnchoredList(controlRef, popRef, tip.isOpen);
  const handleGuide = () => { tip.now(false); openGuide(guide); };
  return (
    <span class="hover-tip" ref={wrapRef} {...tipHandlers(wrapRef, popRef, tip)}>
      {cloneElement(children, { "aria-describedby": tip.isOpen ? id : undefined })}
      {tip.isOpen && <HelpPop id={id} popRef={popRef} style={style} title={title} note={note} warn={warn} guide={guide}
        onGuide={handleGuide} tooltip />}
    </span>
  );
}
