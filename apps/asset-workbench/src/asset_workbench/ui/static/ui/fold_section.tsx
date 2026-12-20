// A section that folds to one line saying what it is set to (`.fold`). The head is the button that
// opens it; its summary turns `--accent-info` when what the section holds is not at its default, so
// a folded section that changes a render is seen without opening it. A pin keeps it open: while
// pinned, the head does not fold it. `useFolds` keeps which are open and pinned as a pref, the
// person's own (global, like edit's docks), so a page comes back laid out as it was left.

import type { ComponentChildren, JSX } from "preact";
import { useState } from "../vendor/hooks.module.js";
import { usePref } from "../lib/prefs.js";
import { t } from "../lib/i18n.js";
import { IconChevronRight, IconPin } from "./icons.js";
import { classes } from "../lib/format.js";

export type FoldState = { open?: boolean; pinned?: boolean };
export type Folds = Record<string, FoldState>;

type FoldPinProps = { title: string; pinned: boolean; onPin: (pinned: boolean) => void };

function FoldPin({ title, pinned, onPin }: FoldPinProps): JSX.Element {
  const words = pinned ? t("unpin {what}", { what: title }) : t("pin {what} open", { what: title });
  return (
    <button type="button" class={"fold-pin" + (pinned ? " on" : "")} aria-pressed={pinned}
      aria-label={words} title={words} onClick={() => onPin(!pinned)}><IconPin size="sm" filled={pinned} /></button>
  );
}

type FoldSectionProps = {
  title: string;
  summary: string;
  changed?: boolean;
  open: boolean;
  pinned?: boolean;
  onOpen: (open: boolean) => void;
  onPin?: (pinned: boolean) => void;
  // A button at the bar's end, usable folded (the viewer's prompt's copy).
  aside?: ComponentChildren;
  className?: string;
  children?: ComponentChildren;
};

export function FoldSection({ title, summary, changed = false, open, pinned = false, onOpen, onPin, aside = null, className = "", children }: FoldSectionProps): JSX.Element {
  const isShown = open || pinned;
  const boxClass = classes("fold", isShown && "open", pinned && "pinned", className);
  return (
    <section class={boxClass} aria-label={title}>
      <div class="fold-bar">
        <button type="button" class="fold-head" aria-expanded={isShown}
          title={pinned ? t("pinned open; unpin it to fold it") : undefined}
          onClick={() => { if (!pinned) onOpen(!open); }}>
          <span class="fold-chev" aria-hidden="true"><IconChevronRight size="sm" /></span>
          <span class="fold-title">{title}</span>{" "}
          <span class={"fold-sum" + (changed ? " changed" : "")} title={summary}>{summary}</span>
        </button>
        {aside}
        {onPin && <FoldPin title={title} pinned={pinned} onPin={onPin} />}
      </div>
      {isShown && <div class="fold-body">{children}</div>}
    </section>
  );
}

type MoreFoldProps = { summary: string; changed?: boolean; open?: boolean; title?: string; children?: ComponentChildren };

// A dialog's rarely changed settings, folded under one line, *more*, that says what they are set to
// (desktop look canvas 2026-12-04, G). It starts folded each time; `open` holds it open while one of
// its choices must be made now (a taken name).
export function MoreFold({ summary, changed = false, open: isHeld = false, title = t("more"), children }: MoreFoldProps): JSX.Element {
  const [isOpen, setOpen] = useState(false);
  return (
    <FoldSection title={title} summary={summary} changed={changed} open={isOpen || isHeld} onOpen={setOpen} className="more-fold">
      {children}
    </FoldSection>
  );
}

const isFolds = (value: unknown): boolean => !!value && typeof value === "object" && !Array.isArray(value);

// The props a FoldSection takes for one fold.
export type FoldProps = { open: boolean; pinned: boolean; onOpen: (open: boolean) => void; onPin: (pinned: boolean) => void };

// `openAtFirst(id)` says whether a fold never opened or folded by hand starts open (folded when not given).
type UseFoldsOptions = { openAtFirst?: (id: string) => boolean };

// Which folds of a page are open and pinned, remembered under `key` for every project.
// `fold(id)` answers the props a FoldSection takes for it; `openFold(id)` opens one (a blocker
// pointing into it).
export function useFolds(key: string, { openAtFirst }: UseFoldsOptions = {}): { fold: (id: string) => FoldProps; openFold: (id: string) => void } {
  const [folds, setFolds] = usePref(key, {} as Folds, { valid: isFolds, scope: "global" });
  const patch = (id: string, change: FoldState) => setFolds((all: Folds) => ({ ...all, [id]: { ...(all[id] || {}), ...change } }));
  const fold = (id: string): FoldProps => {
    const state: FoldState = (folds as Folds)[id] || {};
    const isOpen = state.open ?? (openAtFirst ? openAtFirst(id) : false);
    return {
      open: isOpen || !!state.pinned,
      pinned: !!state.pinned,
      onOpen: (open) => patch(id, { open }),
      // A pin opens what it pins; unpinning leaves it open, to fold by hand.
      onPin: (pinned) => patch(id, pinned ? { pinned, open: true } : { pinned }),
    };
  };
  const openFold = (id: string) => patch(id, { open: true });
  return { fold, openFold };
}
