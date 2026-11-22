// The layers strip (edit's canvas 2026-10-25, B2; compose's 5B; the board's list, board sidebar
// canvas 2026-11-01, A): a head with + and the fold, one row per layer or thing, and a foot. A row
// is a thumbnail, its name (typed over on a double-click or when `nameAsk` asks), a line on what
// it is, then a lock when the caller has locks and the eye (alt+click shows only that row). Rows
// drag to a new place; a `fixed` row (edit's source) stays put, takes no drop and is not picked.
// A row may stand under another (`depth`) and a row that holds others folds (`fold`). Right-click
// a row for its menu, which the caller builds (ContextMenu). Props only: what the rows are and
// what they do is the caller's. The build stages wrap it with their opacity slider
// (stages/build/layers_strip.js). The rows are layers_row.tsx's.

import type { ComponentChildren, JSX } from "preact";
import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { t } from "../lib/i18n.js";
import { useReorder } from "../ui/reorder.js";
import { IconChevronLeft, IconChevronRight, IconMore, IconPlus } from "../ui/icons.js";
import { FixedRow, LayerRow } from "./layers_row.js";
import type { At, LayerRowData, NameTyping } from "./layers_row.js";

export type { LayerRowData } from "./layers_row.js";

type NamingOptions = {
  rows: ReadonlyArray<LayerRowData>; nameAsk: { id: string } | null; isOpen: boolean; onOpen: (isOpen: boolean) => void;
  nameMax: number; onRename: (id: string, name: string) => void; onDouble: ((id: string) => void) | null;
};

// The row whose name is being typed and its draft: a double-click starts it (on a row that
// renames), and so does `nameAsk` (F2, a menu), opening the strip when it is folded. The field
// takes the focus as it opens, whatever opened it.
function useNaming({ rows, nameAsk, isOpen, onOpen, nameMax, onRename, onDouble }: NamingOptions) {
  const [naming, setNaming] = useState<string | null>(null);
  const [draft, setDraft] = useState("");
  const inputRef = useRef<HTMLInputElement | null>(null);
  useEffect(() => {
    if (naming && inputRef.current) { inputRef.current.focus(); inputRef.current.select(); }
  }, [naming]);
  const begin = (row: LayerRowData) => { setNaming(row.id); setDraft(row.name); };
  useEffect(() => {
    const row = nameAsk && rows.find((each) => each.id === nameAsk.id && !each.fixed && each.renamable !== false);
    if (!row) return;
    if (!isOpen) onOpen(true);
    begin(row);
  }, [nameAsk]);
  const start = (row: LayerRowData) => {
    if (row.fixed || row.renamable === false) {
      if (onDouble) onDouble(row.id);
      return;
    }
    begin(row);
  };
  const end = (isKept: boolean) => {
    if (isKept && naming) onRename(naming, draft);
    setNaming(null);
  };
  const typingOf = (id: string): NameTyping | null =>
    naming === id ? { draft, nameMax, inputRef, onDraft: setDraft, onEnd: end } : null;
  return { start, typingOf };
}

type HeadProps = { head: string; addLabel?: string; addTitle?: string; onAdd?: (() => void) | null; foldLabel: string | null; onFold: () => void };

// The head: the strip's word, + when the caller adds, and the fold.
function StripHead({ head, addLabel, addTitle, onAdd, foldLabel, onFold }: HeadProps): JSX.Element {
  return <div class="layers-head">
    <span>{head}</span>
    {onAdd && <button type="button" class="layers-icon" title={addTitle} aria-label={addLabel} onClick={onAdd}>
      <IconPlus size="md" />
    </button>}
    <button type="button" class="layers-icon" title={foldLabel || t("fold the layers")} aria-label={foldLabel || t("fold the layers")}
      onClick={onFold}><IconChevronLeft size="md" /></button>
  </div>;
}

type FootProps = { footTop: ComponentChildren; buttons: ComponentChildren; selected: LayerRowData | null; onMore: ((id: string, at: At) => void) | null };

// The foot: the caller's first part and buttons, and ⋯ on the selected row.
function StripFoot({ footTop, buttons, selected, onMore }: FootProps): JSX.Element {
  return <div class="layers-foot">
    {footTop}
    {(buttons || onMore) && <div class="layers-buttons">
      {buttons}
      {onMore && <button type="button" class="layers-icon" aria-label={t("more layer actions")} title={t("more layer actions")}
              disabled={!selected} onClick={(event) => selected && onMore(selected.id, { x: event.clientX, y: event.clientY })}>
        <IconMore size="md" />
      </button>}
    </div>}
  </div>;
}

type LayersStripProps = {
  rows: LayerRowData[]; solo?: string | null; open: boolean; onOpen: (isOpen: boolean) => void; title?: string | null;
  addLabel?: string; addTitle?: string; onAdd?: (() => void) | null; onPick: (id: string, event: MouseEvent) => void;
  onDouble?: ((id: string) => void) | null; onHover?: ((id: string | null) => void) | null; onRename: (id: string, name: string) => void;
  onToggle?: ((id: string) => void) | null; onSolo?: ((id: string) => void) | null; onLock?: ((id: string) => void) | null;
  onMove?: ((from: number, to: number) => void) | null; onMenu: (id: string, at: At) => void; nameAsk?: { id: string } | null;
  top?: ComponentChildren; footTop?: ComponentChildren; buttons?: ComponentChildren; onMore?: ((id: string, at: At) => void) | null;
  lockHint?: string; className?: string; empty?: ComponentChildren; foldLabel?: string | null; showLabel?: string | null; nameMax?: number;
  width?: number | null; grip?: ComponentChildren;
};

const NONE = () => {};

/**
 * A row, top first: `id`, `name`, `kind` (the line under the name), `thumb` (drawn in place of an
 * empty `.layer-thumb`), `visible`, `on` (a selected one), `title` (the pick's), `locked`
 * (true or false draws the lock; left out, none), `fixed` with `fixedTitle` (a row that does not
 * move, pick or rename: its lock says why), `renamable` (default true), `eye` (default true),
 * `depth` (how far it stands in, 0 or 1), `fold` ({ open, onFold }: it holds the rows under it),
 * `className` (more classes on the row).
 *
 * `onPick(id, event)` picks a row; `onDouble(id)` hears a double-click on a row that is not
 * renamed by it. `onHover(id | null)` hears the pointer over a row. `onMove(from, to)` moves the
 * row at `from` to `to`, both counted from the top among every row; without it rows do not drag.
 * `onMenu(id, at)` opens a row's menu at the press, `at` = { x, y }. `title` is the head's word,
 * `top` what stands between the head and the rows (a find field), `footTop` the foot's first part
 * (a stage's opacity slider, the board's relations), `buttons` the foot's own, `onMore` its ⋯; the
 * foot is left out when there is none of them. `foldLabel` and `showLabel` name the fold and the
 * folded tab's button (the layers', unless given); `nameMax` caps a typed name; `empty` is said when
 * there are no rows. `lockHint` says what a lock does, after "lock:" or
 * "locked:". `width` is the open strip's own width in px (left out, its stylesheet's), `grip` what
 * stands over its right edge while open (a `PanelGrip`, the board's list).
 */
export function LayersStrip({
  rows, solo = null, open, onOpen, title = null, addLabel, addTitle, onAdd, onPick, onDouble = null, onHover = null,
  onRename, onToggle = null, onSolo = null, onLock = null, onMove = null, onMenu, nameAsk = null, top = null, footTop = null,
  buttons = null, onMore = null, lockHint = "", className = "", empty = null, foldLabel = null, showLabel = null, nameMax = 40,
  width = null, grip = null,
}: LayersStripProps): JSX.Element {
  const naming = useNaming({ rows, nameAsk, isOpen: open, onOpen, nameMax, onRename, onDouble });
  // Rows drag to a new place (ui/reorder.tsx): never onto a fixed row, by the mouse or alt+arrow.
  const reorder = useReorder((from, to) => { if (onMove && !rows[to]?.fixed) onMove(from, to); },
    { count: rows.length, disabled: !onMove });
  const head = title || t("layers");
  const stripClass = "layers-strip" + (className ? " " + className : "");
  if (!open) {
    return <div class={stripClass + " folded"}>
      <button type="button" class="layers-icon" title={head} aria-label={showLabel || t("show the layers")} onClick={() => onOpen(true)}><IconChevronRight size="md" /></button>
    </div>;
  }
  const hasLocks = rows.some((row) => row.locked !== undefined);
  const hasFolds = rows.some((row) => !!(row.fold || row.depth));
  const selected = rows.find((row) => row.on) || null;
  return <div class={stripClass} role="region" aria-label={head} style={width ? `width:${width}px` : undefined}>
    <StripHead head={head} addLabel={addLabel} addTitle={addTitle} onAdd={onAdd} foldLabel={foldLabel} onFold={() => onOpen(false)} />
    {top && <div class="layers-top">{top}</div>}
    <ul class="layers-list" onPointerLeave={() => onHover && onHover(null)}>
      {!rows.length && empty && <li class="layers-empty hint">{empty}</li>}
      {rows.map((row, at) => row.fixed
        ? <FixedRow key={row.id} row={row} hasFolds={hasFolds} />
        : <LayerRow key={row.id} row={row} reorderItem={reorder.item(at)} isSolo={solo === row.id} canDrag={!!onMove}
            hasFolds={hasFolds} hasLocks={hasLocks} lockHint={lockHint} typing={naming.typingOf(row.id)} onPick={onPick}
            onStartNaming={() => naming.start(row)} onHover={onHover} onMenu={onMenu} onLock={onLock}
            onToggle={onToggle || NONE} onSolo={onSolo || NONE} />)}
    </ul>
    {(footTop || buttons || onMore) && <StripFoot footTop={footTop} buttons={buttons} selected={selected} onMore={onMore} />}
    {grip}
  </div>;
}
