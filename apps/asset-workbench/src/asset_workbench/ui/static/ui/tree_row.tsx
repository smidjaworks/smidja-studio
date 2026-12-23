// A row of a tree (sets and characters canvas 2026-11-23, C1): a `.layer-row`-like line, indented by
// its `depth`, with FoldSection's chevron (`.fold-chev`, turned while open) on a row that holds
// others and a blank on a leaf, so the names line up. The body is a thumbnail, a name, a small mono
// mark (`v6 current`, `from v6`) and what it holds at the right (`17 frames`); `quiet` draws a row
// that is a line about its parent (a set's versions, what uses it) in the secondary colour.
//
// `onOpen` makes the body one button; `onMenu` answers a right-click where it happened (a
// `ContextMenu`); `children` are the row's own buttons at its end (an `ItemMenu`). Whether a row is
// open is the caller's: the tree holds the folds, a row only asks. `TreeRows` is the list.

import type { ComponentChildren, JSX } from "preact";
import { IconChevronRight } from "./icons.js";
import { t } from "../lib/i18n.js";
import { classes } from "../lib/format.js";

export type TreePoint = { x: number; y: number };

type TreeRowProps = {
  depth?: number;
  name: ComponentChildren;
  // A name for the fold's button and the row's tooltip when `name` is not words alone.
  label?: string;
  // true or false: the row holds others, open or folded; left out: a leaf.
  open?: boolean;
  onFold?: (open: boolean) => void;
  thumb?: ComponentChildren;
  mark?: ComponentChildren;
  what?: ComponentChildren;
  quiet?: boolean;
  title?: string;
  onOpen?: (() => void) | null;
  onMenu?: ((at: TreePoint) => void) | null;
  children?: ComponentChildren;
};

// The deepest indent drawn; a deeper row stands at it.
const DEEPEST = 4;

// The chevron that folds a row; a table whose rows hold others draws it too (shared/godot_table.tsx).
export function TreeFold({ open, onFold, label }: { open?: boolean; onFold?: (open: boolean) => void; label: string }): JSX.Element {
  if (open === undefined || !onFold) return <span class="tree-fold blank" aria-hidden="true"></span>;
  return (
    <button type="button" class="tree-fold" aria-expanded={open}
      aria-label={open ? t("fold {name}", { name: label }) : t("unfold {name}", { name: label })} onClick={() => onFold(!open)}>
      <span class="fold-chev" aria-hidden="true"><IconChevronRight size="sm" /></span>
    </button>
  );
}

export function TreeRow({ depth = 0, name, label, open, onFold, thumb, mark, what, quiet = false, title, onOpen, onMenu, children }: TreeRowProps): JSX.Element {
  const words = label ?? (typeof name === "string" ? name : "");
  const body = (
    <>
      {thumb}
      <span class="tree-name">{name}</span>
      {mark && <span class="tree-mark">{mark}</span>}
      {what && <span class="tree-what">{what}</span>}
    </>
  );
  const handleMenu = onMenu ? (event: MouseEvent) => { event.preventDefault(); onMenu({ x: event.clientX, y: event.clientY }); } : undefined;
  const classes = "tree-row depth-" + Math.min(depth, DEEPEST) + (open ? " open" : "") + (quiet ? " quiet" : "");
  return (
    <li class={classes} onContextMenu={handleMenu}>
      <TreeFold open={open} onFold={onFold} label={words} />
      {onOpen
        ? <button type="button" class="tree-pick" title={title ?? words} onClick={onOpen}>{body}</button>
        : <span class="tree-pick" title={title}>{body}</span>}
      {children}
    </li>
  );
}

export function TreeRows({ label, className = "", children }: { label: string; className?: string; children?: ComponentChildren }): JSX.Element {
  return <ul class={classes("tree-rows", className)} aria-label={label}>{children}</ul>;
}
