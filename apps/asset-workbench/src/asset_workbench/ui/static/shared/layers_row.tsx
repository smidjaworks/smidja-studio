// One row of the layers strip (layers_strip.tsx): a thumbnail, its name (or the field it is typed
// in), a line on what it is, then a lock when the strip has locks and the eye. A `fixed` row
// (edit's source) is drawn apart: it does not move, pick or rename, and its lock says why.

import type { ComponentChildren, JSX } from "preact";
import type { Ref } from "preact";
import { t } from "../lib/i18n.js";
import { TextField } from "../ui/fields.js";
import type { ReorderItem } from "../ui/reorder.js";
import { IconChevronDown, IconChevronRight, IconEye, IconEyeOff, IconLock, IconUnlock } from "../ui/icons.js";

// A row, top first. See LayersStrip for what each says.
export type LayerRowData = {
  id: string;
  name: string;
  kind?: ComponentChildren;
  thumb?: ComponentChildren;
  visible?: boolean;
  on?: boolean;
  title?: string;
  locked?: boolean;
  fixed?: boolean;
  fixedTitle?: string;
  renamable?: boolean;
  eye?: boolean;
  depth?: number;
  fold?: { open: boolean; onFold: (isOpen: boolean) => void } | null;
  className?: string;
};

export type At = { x: number; y: number };

// The fold's place: a chevron on a row that holds others, a blank on the rest so the names line
// up (`hasFolds`: some row folds or stands in), nothing when no row does.
export function FoldButton({ row, hasFolds }: { row: LayerRowData; hasFolds: boolean }): JSX.Element | null {
  const fold = row.fold;
  if (!fold) return hasFolds ? <span class="layer-fold blank" aria-hidden="true"></span> : null;
  return <button type="button" class="layers-icon layer-fold" aria-expanded={fold.open}
      aria-label={fold.open ? t("fold {name}", { name: row.name }) : t("unfold {name}", { name: row.name })}
      onClick={() => fold.onFold(!fold.open)}>
    {fold.open ? <IconChevronDown size="sm" /> : <IconChevronRight size="sm" />}
  </button>;
}

// The name and the line in full, the pick's tooltip when the row cuts them short.
const fullText = (row: LayerRowData) => (typeof row.kind === "string" && row.kind ? `${row.name} · ${row.kind}` : row.name);
const depthClass = (row: LayerRowData) => (row.depth ? " depth-" + row.depth : "");
const ownClass = (row: LayerRowData) => (row.className ? " " + row.className : "");

// A row that stays put: no drag, no pick, no rename; its lock says why.
export function FixedRow({ row, hasFolds }: { row: LayerRowData; hasFolds: boolean }): JSX.Element {
  return <li class={"layer-row fixed" + depthClass(row) + ownClass(row)}>
    <FoldButton row={row} hasFolds={hasFolds} />
    <span class="layer-pick">
      {row.thumb || <span class="layer-thumb"></span>}
      <span class="layer-text">
        <span class="layer-name">{row.name}</span>
        <span class="layer-kind">{row.kind}</span>
      </span>
    </span>
    <span class="layers-icon" title={row.fixedTitle}><IconLock size="sm" /></span>
  </li>;
}

type LockButtonProps = { row: LayerRowData; hasLocks: boolean; lockHint: string; onLock?: ((id: string) => void) | null };

// The row's lock, a blank when the strip has locks and this row has none, else nothing.
function LockButton({ row, hasLocks, lockHint, onLock }: LockButtonProps): JSX.Element | null {
  if (row.locked === undefined) return hasLocks ? <span class="layers-icon blank" aria-hidden="true"></span> : null;
  const title = row.locked ? t("locked: {hint}", { hint: lockHint }) : t("lock: {hint}", { hint: lockHint });
  return <button type="button" class={"layers-icon lock" + (row.locked ? " on" : "")}
      aria-label={row.locked ? t("unlock {name}", { name: row.name }) : t("lock {name}", { name: row.name })}
      aria-pressed={row.locked} title={title} onClick={() => onLock && onLock(row.id)}>
    {row.locked ? <IconLock size="sm" /> : <IconUnlock size="sm" />}
  </button>;
}

type EyeButtonProps = { row: LayerRowData; isSolo: boolean; onToggle: (id: string) => void; onSolo: (id: string) => void };

// The row's eye: shows or hides it, alt+click shows only it.
function EyeButton({ row, isSolo, onToggle, onSolo }: EyeButtonProps): JSX.Element {
  return <button type="button" class={"layers-icon eye" + (isSolo ? " on" : "")}
      aria-label={row.visible ? t("hide {name}", { name: row.name }) : t("show {name}", { name: row.name })}
      title={row.visible ? t("hide (alt+click: show only this)") : t("show (alt+click: show only this)")}
      onClick={(event) => (event.altKey ? onSolo(row.id) : onToggle(row.id))}>
    {row.visible ? <IconEye size="md" /> : <IconEyeOff size="md" />}
  </button>;
}

// The name being typed over: the draft and its field's ref, and how the typing ends.
export type NameTyping = {
  draft: string; nameMax: number; inputRef: Ref<HTMLInputElement>;
  onDraft: (draft: string) => void; onEnd: (isKept: boolean) => void;
};

// The row's name, or the field it is typed in.
function RowName({ row, typing }: { row: LayerRowData; typing: NameTyping | null }): JSX.Element {
  if (!typing) return <span class="layer-name">{row.name}</span>;
  return <TextField bare label={t("layer name")} value={typing.draft} maxLength={typing.nameMax} inputRef={typing.inputRef} className="layer-name-input"
    onInput={(event) => typing.onDraft(event.currentTarget.value)} onEnter={() => typing.onEnd(true)}
    onKeyDown={(event) => event.key === "Escape" && typing.onEnd(false)} onBlur={() => typing.onEnd(true)} />;
}

export type LayerRowProps = {
  row: LayerRowData; reorderItem: ReorderItem; isSolo: boolean; canDrag: boolean; hasFolds: boolean; hasLocks: boolean;
  lockHint: string; typing: NameTyping | null; onPick: (id: string, event: MouseEvent) => void; onStartNaming: () => void;
  onHover?: ((id: string | null) => void) | null; onMenu: (id: string, at: At) => void;
  onLock?: ((id: string) => void) | null; onToggle: (id: string) => void; onSolo: (id: string) => void;
};

// A row that drags, picks, renames, locks and hides.
export function LayerRow({ row, reorderItem, isSolo, canDrag, hasFolds, hasLocks, lockHint, typing, onPick, onStartNaming,
  onHover, onMenu, onLock, onToggle, onSolo }: LayerRowProps): JSX.Element {
  // The drag's handlers, and whether it drags at all, as the strings ui/reorder.tsx spreads.
  const dragProps: Record<string, unknown> = { ...reorderItem.props, draggable: canDrag && !typing ? "true" : "false" };
  return <li
    class={"layer-row" + depthClass(row) + (row.on ? " on" : "") + (row.visible === false ? " hidden" : "") + (isSolo ? " solo" : "")
      + (row.locked ? " locked" : "") + reorderItem.className + ownClass(row)}
    {...dragProps}
    onPointerEnter={() => onHover && onHover(row.id)}
    onContextMenu={(event) => { event.preventDefault(); onMenu(row.id, { x: event.clientX, y: event.clientY }); }}>
    <FoldButton row={row} hasFolds={hasFolds} />
    <button type="button" class="layer-pick" aria-pressed={!!row.on} title={row.title || fullText(row)}
        onClick={(event) => onPick(row.id, event)} onDblClick={onStartNaming}>
      {row.thumb || <span class="layer-thumb"></span>}
      <span class="layer-text">
        <RowName row={row} typing={typing} />
        <span class="layer-kind">{row.kind}</span>
      </span>
    </button>
    <LockButton row={row} hasLocks={hasLocks} lockHint={lockHint} onLock={onLock} />
    {row.eye !== false && <EyeButton row={row} isSolo={isSolo} onToggle={onToggle} onSolo={onSolo} />}
  </li>;
}
