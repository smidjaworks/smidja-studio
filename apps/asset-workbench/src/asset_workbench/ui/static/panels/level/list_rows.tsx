// The level list's rows (list.tsx): a group's head that folds it, and one row with an optional drag
// handle, a picture, an eye, its name (the button that selects it) and a detail.

import type { JSX } from "preact";
import { IconChevronDown, IconChevronRight, IconGrip } from "../../ui/icons.js";
import type { ReorderRow } from "../../lib/hooks.js";
import { t } from "../../lib/i18n.js";

function Thumb({ image, isTile = false }: { image: string | null; isTile?: boolean }): JSX.Element {
  return <span class={"lv-thumb" + (image ? "" : " none") + (isTile ? " tile" : "")}
    style={image ? `background-image:url("${image}")` : ""} aria-hidden="true"></span>;
}

export function Chevron({ isOpen }: { isOpen: boolean }): JSX.Element {
  return <span class="lv-chev" aria-hidden="true">{isOpen ? <IconChevronDown size="xs" /> : <IconChevronRight size="xs" />}</span>;
}

type HeadProps = { label: string; detail: Children; isOpen: boolean; onToggle: () => void };

function Head({ label, detail, isOpen, onToggle }: HeadProps): JSX.Element {
  return (
    <button type="button" class="lv-group" aria-expanded={isOpen} onClick={onToggle}>
      <Chevron isOpen={isOpen} />
      <span class="lv-group-name">{label}</span>
      {detail != null && <span class="lv-row-detail">{detail}</span>}
    </button>
  );
}

type GroupProps = { label: string; rows: JSX.Element[]; detail?: Children; isOpen: boolean; isFinding: boolean; onToggle: () => void };

// A group of rows under its head; while finding, one with no row is left out.
export function Group({ label, rows, detail = rows.length, isOpen, isFinding, onToggle }: GroupProps): JSX.Element | null {
  if (isFinding && rows.length === 0) return null;
  return (
    <div class="lv-tree-group">
      <Head label={label} detail={detail} isOpen={isOpen} onToggle={onToggle} />
      {isOpen && rows}
    </div>
  );
}

export type RowProps = {
  isOn: boolean;
  label: string;
  detail?: Children;
  isWarn?: boolean;
  image?: string | null;
  isTile?: boolean;
  isHidden?: boolean;
  onToggle?: (() => void) | null;
  onClick: () => void;
  onMenu: (e: MouseEvent) => void;
  drag?: ReorderRow | null;
  depth?: number;
};

export function Row({ isOn, label, detail, isWarn, image, isTile, isHidden, onToggle, onClick, onMenu, drag, depth = 0 }: RowProps): JSX.Element {
  return (
    <div class={"lv-row" + (isOn ? " on" : "") + (drag?.over ? " drop" : "")} style={depth ? `padding-left:${depth * 14}px` : ""}
      draggable={!!drag} onDragStart={drag?.start} onDragOver={drag?.hover} onDrop={drag?.drop} onDragEnd={drag?.end}
      onContextMenu={onMenu}>
      {drag && <span class="lv-grip" aria-hidden="true" title={t("drag to reorder")}><IconGrip size="xs" /></span>}
      {image !== undefined && <Thumb image={image} isTile={isTile} />}
      {onToggle && <button type="button" class={"lv-eye" + (isHidden ? " off" : "")} aria-pressed={!isHidden}
        aria-label={isHidden ? t("show {name}", { name: label }) : t("hide {name}", { name: label })} title={isHidden ? t("show") : t("hide")} onClick={onToggle}></button>}
      <button type="button" class="lv-row-name" onClick={onClick}>{label}</button>
      {detail && <span class={"lv-row-detail" + (isWarn ? " warn" : "")}>{detail}</span>}
    </div>
  );
}
