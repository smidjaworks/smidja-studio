// A setting's help (design canvas 2026-11-16, TA): a small "?" after a setting that is not
// obvious opens a popover with its name, one or two sentences, a line on what is wrong here when
// something is, and "read more in the guide →", which opens the guide drawer at the setting's
// section (lib/guide_link.ts; the shell draws the drawer, app/guide.ts).
//
// What it says is the guide's: `guide` names the setting's section, a page and a heading's id
// written as literals, and the popover shows the help line that section opens with
// (lib/guide_help.ts), so the sentence is written once, in docs/guide/src/. The caller gives
// `title`, the setting's name, and `note`, the line about this case, translated with its other
// words. Only where a setting needs words (docs/design/patterns.md, Help for a setting); never
// instead of a hint that fits on its row. tests/ui/test_guide_places.py holds every section named
// to a heading of the built guide with a help line.
//
// The popover is the lists' surface (`.dd-list`, fixed to the window by useAnchoredList, so a
// scrolling dialog cannot clip it), a `role=dialog` named by the setting. It takes the focus as it
// opens, so a screen reader reads it and Tab reaches the guide link; Escape, a press elsewhere or
// the focus leaving closes it, Escape giving the focus back to the "?". HoverTip (ui/hover_tip.tsx)
// opens the same popover, HelpPop, from a control hovered or focused, so help has one look.

import type { ComponentChildren, JSX, RefObject } from "preact";
import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { useClickAway } from "../lib/hooks.js";
import { t, tw } from "../lib/i18n.js";
import { openGuide } from "../lib/guide_link.js";
import type { GuideSection } from "../lib/guide_link.js";
import { useHelpLine } from "../lib/guide_help.js";
import { hasLeft } from "../lib/pointer.js";
import { nextId, useAnchoredList } from "./anchored_list.js";
import type { ListStyle } from "./anchored_list.js";
import { IconButton } from "./icon_button.js";
import { IconHelp, IconLibrary, IconWarn } from "./icons.js";

export type HelpTipProps = {
  title: string;
  guide: GuideSection;
  note?: ComponentChildren;
};

// `tooltip` is HoverTip's (ui/hover_tip.tsx): the popover takes no focus of its own, and the
// control it tells of names it in aria-describedby. `warn` draws the note as a warning, with the
// warn icon in --accent-warn: why the control is off here.
export type HelpPopProps = HelpTipProps & {
  id: string; popRef: RefObject<HTMLDivElement | null>; style: ListStyle; onGuide: () => void;
  tooltip?: boolean; warn?: boolean;
};

// The open popover: the setting's name, what it does, what is wrong here, and the guide link.
export function HelpPop({ id, popRef, style, title, note, guide, onGuide, tooltip = false, warn = false }: HelpPopProps): JSX.Element {
  const line = useHelpLine(guide);
  return (
    <div class="dd-list help-pop" ref={popRef} id={id} style={style} role={tooltip ? "tooltip" : "dialog"}
      aria-label={tooltip ? undefined : title} tabindex={tooltip ? undefined : -1}>
      <strong class="help-pop-title">{title}</strong>
      <p class="help-pop-text">{tw(line)}</p>
      {note && <p class={"help-pop-note" + (warn ? " warn" : "")}>{warn && <IconWarn size="sm" />}{note}</p>}
      <button type="button" class="help-pop-guide" onClick={onGuide}>
        <IconLibrary size="sm" />{t("read more in the guide →")}
      </button>
    </div>
  );
}

// Open and close, and closing on a press anywhere outside the "?" and its popover.
function useHelpOpen(wrapRef: RefObject<HTMLElement | null>, popRef: RefObject<HTMLElement | null>) {
  const [isOpen, setOpen] = useState(false);
  useEffect(() => { if (isOpen) popRef.current?.focus({ preventScroll: true }); }, [isOpen]);
  useClickAway(wrapRef, () => setOpen(false), isOpen);
  return { isOpen, setOpen };
}

export function HelpTip({ title, note, guide }: HelpTipProps): JSX.Element {
  const [id] = useState(() => nextId("help-pop"));
  const wrapRef = useRef<HTMLSpanElement | null>(null);
  const buttonRef = useRef<HTMLButtonElement | null>(null);
  const popRef = useRef<HTMLDivElement | null>(null);
  const { isOpen, setOpen } = useHelpOpen(wrapRef, popRef);
  const style = useAnchoredList(buttonRef, popRef, isOpen);
  const handleKeyDown = (event: KeyboardEvent) => {
    if (event.key !== "Escape" || !isOpen) return;
    event.preventDefault();
    event.stopPropagation();
    setOpen(false);
    buttonRef.current?.focus();
  };
  const handleFocusOut = (event: FocusEvent) => {
    if (isOpen && hasLeft(event, wrapRef.current)) setOpen(false);
  };
  const handleGuide = () => { setOpen(false); openGuide(guide); };
  return (
    <span class="help-tip" ref={wrapRef} onKeyDown={handleKeyDown} onFocusOut={handleFocusOut}>
      <IconButton icon={IconHelp} size="sm" buttonRef={buttonRef} className="help-tip-btn"
        label={t("about {setting}", { setting: title })} aria-haspopup="dialog" aria-expanded={isOpen} aria-controls={id}
        onClick={() => setOpen(!isOpen)} />
      {isOpen && <HelpPop id={id} popRef={popRef} style={style} title={title} note={note} guide={guide} onGuide={handleGuide} />}
    </span>
  );
}
