// A pane at a place's right that says what the one thing in focus is, or what several selected
// share (desktop look canvas 2026-12-04, L1 and L3): its picture (several: a strip of up to three),
// a title and a hint under it, its facts (`Facts`), then the place's own slots: `marks` (a star, a
// keep), `more` (what the place shows of it above its facts: the jobs page's pictures so far and
// how far), `tags`, `actions`, and a `note` at the foot. It stands beside the list, never over it: the
// list narrows. The place says what goes in; the pane knows nothing of what it shows.
//
// It folds to a thin strip with one button, and its key (`PANE_ACTIONS`, `i` by default, declared
// in the place's keymap scope) folds and unfolds it; `useDetailsPane(key)` remembers which, per
// place. With nothing in focus it draws `empty`.

import type { ComponentChildren, JSX } from "preact";
import { Facts } from "./facts.js";
import type { Fact } from "./facts.js";
import { IconButton } from "./icon_button.js";
import { IconChevronLeft, IconChevronRight } from "./icons.js";
import { isBoolean, usePref } from "../lib/prefs.js";
import { t, w } from "../lib/i18n.js";
import { classes } from "../lib/format.js";

export const PANE_ACTIONS = { pane: { keys: ["i"], label: w("details pane") } };

// [open, toggle]: the pane's fold, remembered under `key` (the place's own, `assets.pane`).
export function useDetailsPane(key: string): [boolean, () => void] {
  const [isOpen, setOpen] = usePref<boolean>(key, true, { valid: isBoolean });
  return [isOpen, () => setOpen(!isOpen)];
}

type DetailsPaneProps = {
  label: string;
  open: boolean;
  onFold: () => void;
  foldKey?: string;
  pictures?: ReadonlyArray<ComponentChildren>;
  title?: ComponentChildren;
  hint?: ComponentChildren;
  facts?: ReadonlyArray<Fact | null | undefined | false>;
  marks?: ComponentChildren;
  more?: ComponentChildren;
  tags?: ComponentChildren;
  actions?: ComponentChildren;
  note?: ComponentChildren;
  empty?: ComponentChildren;
  className?: string;
};

// The picture of one, or a strip of the first three of several.
function PanePictures({ pictures }: { pictures: ReadonlyArray<ComponentChildren> }): JSX.Element | null {
  if (pictures.length === 0) return null;
  if (pictures.length === 1) return <div class="dpane-picture">{pictures[0]}</div>;
  return <div class="dpane-strip">{pictures.slice(0, 3).map((picture, at) => <span key={at} class="dpane-strip-cell">{picture}</span>)}</div>;
}

function FoldButton({ open, onFold, foldKey }: Pick<DetailsPaneProps, "open" | "onFold" | "foldKey">): JSX.Element {
  const name = open ? t("fold the details pane") : t("show the details pane");
  return <IconButton icon={open ? IconChevronRight : IconChevronLeft} size="sm" className="dpane-fold" label={name} aria-expanded={open}
    hint={foldKey ? `${name} (${foldKey})` : name} onClick={onFold} />;
}

function PaneBody(props: DetailsPaneProps): JSX.Element {
  const { pictures = [], title, hint, facts = [], marks, more, tags, actions, note } = props;
  return <>
    <PanePictures pictures={pictures} />
    {title && <div class="dpane-title">{title}</div>}
    {hint && <div class="dpane-hint">{hint}</div>}
    {marks && <div class="dpane-marks row gap-8">{marks}</div>}
    {more}
    {facts.some(Boolean) && <Facts items={facts} columns={2} className="dpane-facts" />}
    {tags && <div class="dpane-tags">{tags}</div>}
    {actions && <div class="dpane-actions row gap-8">{actions}</div>}
    {note && <div class="dpane-note hint">{note}</div>}
  </>;
}

export function DetailsPane(props: DetailsPaneProps): JSX.Element {
  const { label, open, onFold, foldKey, title, pictures = [], empty = null, className = "" } = props;
  const hasSome = !!title || pictures.length > 0;
  return <aside class={classes("dpane", !open && "folded", className)} aria-label={label}>
    <div class="dpane-head">
      {open && <span class="dpane-label">{label}</span>}
      <FoldButton open={open} onFold={onFold} foldKey={foldKey} />
    </div>
    {open && <div class="dpane-body">{hasSome ? <PaneBody {...props} /> : empty}</div>}
  </aside>;
}
