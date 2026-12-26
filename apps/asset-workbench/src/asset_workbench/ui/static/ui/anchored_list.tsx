// What the list controls share (select.tsx, menus.tsx, query_input.tsx, color_box.tsx): the options
// normalised, a list fixed to the window under its box, the highlighted row kept in view, the
// rows drawn one way, and the change event every control sends.
//
// Custom controls, because the native ones can't be themed the same on every OS
// (the dropdown list stays light in dark mode, the number spinner is tiny) and
// can't carry a description beside an option. They keep the props, and the
// change-event shape, of the elements they replace -- onChange / onInput are
// called with { currentTarget: { value }, target: { value } } -- so a stage
// reads e.currentTarget.value exactly as before.

import type { ComponentChildren, JSX, RefObject } from "preact";
import { useEffect, useLayoutEffect, useState } from "../vendor/hooks.module.js";
import { clamp } from "../lib/format.js";
import { IconButton } from "./icon_button.js";
import { IconCheck, IconX } from "./icons.js";

// The event a control sends as it changes: what InputHandler hears.
type ChangedEvent = { currentTarget: { value: string }; target: { value: string } };

export const changed = (value: string): ChangedEvent => ({ currentTarget: { value }, target: { value } });

// An option as the lists draw it, whatever shape it was given in.
export type OptionRow = {
  value: string;
  label: ComponentChildren;
  desc: string;
  // a second line under the label: words, or words with a part marked (a guide hit's snippet)
  detail?: ComponentChildren;
  search?: string;
  group?: string;
  action?: boolean;
  partial?: boolean;
  // a picture's address, drawn small before the label (a frame set's version)
  thumb?: string;
  // a small mark before the label (a pipeline's kind)
  icon?: ComponentChildren;
  // a standing dot before the label, and in the closed box (a ComfyUI host: whether it answers)
  dot?: DotTone;
  // an × at the row's end that removes what it is (a set's version), named by `label`
  remove?: RowRemove;
};

// The status bar's dot: it answers, it does not, not known.
export type DotTone = "ok" | "danger" | "unknown";

// A row's own remove: its words (`remove v5`) and what it does; the row is not chosen by it.
type RowRemove = { label: string; onRemove: () => void };

export type ListStyle = Record<string, string | number>;

// An option is "a", ["a", "Label", "description"], or { value, label, desc, detail, search, thumb, icon, dot, remove }:
// `detail` is a second line under the label, `search` more words it is found by, `thumb` a picture,
// `icon` a small mark before the label, `dot` how it stands (answers or not), `remove` an × at the
// row's end.
export function normalize(options: ReadonlyArray<Choice> | null | undefined): OptionRow[] {
  return (options || []).map((option): OptionRow =>
    Array.isArray(option)
      ? { value: String(option[0]), label: option[1] ?? String(option[0]), desc: option[2] || "" }
      : typeof option === "object" && option !== null
      ? { value: String(option.value), label: option.label ?? String(option.value), desc: option.desc || "", detail: option.detail || "",
          search: option.search || "", group: option.group || "", action: !!option.action, partial: !!option.partial,
          thumb: option.thumb || undefined, icon: option.icon || undefined, dot: option.dot || undefined, remove: option.remove || undefined }
      : { value: String(option), label: String(option), desc: "" }
  );
}

// Keep the highlighted row in view when arrowing through a long list. Only the list scrolls:
// scrollIntoView would scroll the page under it too, and a menu closes when the page scrolls.
export function useScrollToHighlight(listRef: RefObject<HTMLElement | null>, isOpen: boolean, highlight: number): void {
  useEffect(() => {
    const list = listRef.current;
    if (!isOpen || !list) return;
    const row = list.querySelector<HTMLElement>(".dd-opt.dd-hi");
    if (row) revealIn(list, row);
  }, [isOpen, highlight]);
}

// The list scrolled just enough that the row shows whole.
function revealIn(list: HTMLElement, row: HTMLElement): void {
  const box = list.getBoundingClientRect();
  const at = row.getBoundingClientRect();
  if (at.top < box.top) list.scrollTop -= box.top - at.top;
  else if (at.bottom > box.bottom) list.scrollTop += at.bottom - box.bottom;
}

export const LIST_MAX = 320; // tallest a list grows before it scrolls
const LEAST_ROOM = 60; // shortest a list is squeezed to
const ENOUGH_BELOW = 180; // with this much room under its box a list never goes over it
const LIST_WIDEST = 420; // widest a list grows; a long label is cut with …
const LIST_GAP = 4;
export const EDGE = 8; // kept clear of the window's edges
export const SEARCH_AFTER = 8; // a list longer than this opens with a search field

// Where a list goes for a box at `box`: under it, or over it when there is more room above, as
// tall as that room allows, no wider than `widest` or the window.
function listPlace(box: DOMRect, list: HTMLElement | null, widest: number): ListStyle {
  const windowWidth = window.innerWidth;
  const windowHeight = window.innerHeight;
  const below = windowHeight - box.bottom - LIST_GAP - EDGE;
  const above = box.top - LIST_GAP - EDGE;
  const isUp = below < ENOUGH_BELOW && above > below;
  const room = clamp(isUp ? above : below, LEAST_ROOM, LIST_MAX);
  const maxWidth = Math.min(widest, windowWidth - 2 * EDGE);
  const width = list ? Math.min(list.offsetWidth, maxWidth) : box.width;
  const left = clamp(box.left, EDGE, windowWidth - EDGE - width);
  return {
    left: `${left}px`, minWidth: `${Math.min(box.width, maxWidth)}px`, maxWidth: `${maxWidth}px`,
    maxHeight: `${room}px`,
    ...(isUp ? { bottom: `${windowHeight - box.top + LIST_GAP}px` } : { top: `${box.bottom + LIST_GAP}px` }),
  };
}

// Where an open list goes. It is fixed to the window rather than placed under its box in
// the page, so a dialog that scrolls (the refine panel) cannot clip it. It is placed again
// whenever anything scrolls or the window changes size. Until it is measured it is
// drawn transparent, so it never flashes in the wrong place. `widest` caps its width.
export function useAnchoredList(
  boxRef: RefObject<HTMLElement | null>, listRef: RefObject<HTMLElement | null>, isOpen: boolean, widest = LIST_WIDEST,
): ListStyle {
  const [style, setStyle] = useState<ListStyle | null>(null);
  // Before the browser paints, so the list is never seen, or found, where it was not put.
  useLayoutEffect(() => {
    if (!isOpen) { setStyle(null); return undefined; }
    const place = () => {
      const box = boxRef.current;
      if (box) setStyle(listPlace(box.getBoundingClientRect(), listRef.current, widest));
    };
    place();
    window.addEventListener("resize", place);
    window.addEventListener("scroll", place, true);
    return () => {
      window.removeEventListener("resize", place);
      window.removeEventListener("scroll", place, true);
    };
  }, [isOpen]);
  // Transparent rather than hidden, so the search field in it can take focus at once.
  return style || { opacity: 0, pointerEvents: "none", left: "0px", top: "0px" };
}

let listSeq = 0;

// A fresh id for an open list or popover, which its box names in aria-controls.
export const nextId = (prefix: string): string => `${prefix}-${++listSeq}`;

// The id of the row at `at` in the list `list`: the box or field names the lit row in
// aria-activedescendant, so a screen reader says each row as the arrows reach it.
export const optionId = (list: string, at: number): string => `${list}-${at}`;

// What a box or field names in aria-activedescendant: the lit row while its list is open, else nothing.
export const activeOption = (list: string, isOpen: boolean, at: number, count: number): string | undefined =>
  isOpen && at >= 0 && at < count ? optionId(list, at) : undefined;

// The row an arrow key (ArrowDown, else up) lights from `at` in a list of `count`, round its ends;
// with none lit yet (-1), down starts at the first and up at the last.
export const steppedRow = (key: string, at: number, count: number): number =>
  (key === "ArrowDown" ? at + 1 : (at < 0 ? 0 : at) - 1 + count) % count;

// A row's words, lower-cased, for typing ahead and narrowing; "" for a label that is not text.
export const labelText = (row: OptionRow): string => (typeof row.label === "string" ? row.label.toLowerCase() : "");

// An option matches a search when its label, its description or its second line holds it.
export const matches = (row: OptionRow, needle: string): boolean =>
  !needle || [row.label, row.desc, row.detail, row.search].some((text) => typeof text === "string" && text.toLowerCase().includes(needle));

// An option's picture, small and whole on the checker: before its label in the list (28px) and in
// a SelectBox's closed box (20px, `.dd-box .dd-thumb`).
export function OptionThumb({ src }: { src: string }): JSX.Element {
  return <span class="dd-thumb" aria-hidden="true"><img src={src} alt="" loading="lazy" /></span>;
}

// An option's standing dot, in the list and in a SelectBox's closed box; its words are the row's detail.
export const OptionDot = ({ tone }: { tone: DotTone }): JSX.Element => <span class={"dd-dot " + tone} aria-hidden="true"></span>;

// A row's label with the part the search found in bold.
function FoundLabel({ label, hit }: { label: ComponentChildren; hit: string }): JSX.Element {
  const text = typeof label === "string" ? label : "";
  const at = hit && text ? text.toLowerCase().indexOf(hit) : -1;
  if (at < 0) return <span class="dd-label">{label}</span>;
  return <span class="dd-label">{text.slice(0, at)}<b>{text.slice(at, at + hit.length)}</b>{text.slice(at + hit.length)}</span>;
}

// A row's ×: pressing it keeps the focus where it is (the list stays open) and never chooses the row.
// It is the pointer's way only: a button inside an option is out of the keys' reach and not allowed
// there, so it is hidden from assistive technology; the keys remove the lit row with shift+Delete.
function RemoveMark({ remove }: { remove: RowRemove }): JSX.Element {
  return (
    <IconButton icon={IconX} size="sm" className="dd-remove" label={remove.label} tabindex={-1} aria-hidden="true"
      onMouseDown={(event) => { event.preventDefault(); event.stopPropagation(); }}
      onClick={(event) => { event.stopPropagation(); remove.onRemove(); }} />
  );
}

type OptionLineProps = {
  id: string;
  row: OptionRow;
  isLit: boolean;
  isOn: boolean;
  hit: string;
  onHover: () => void;
  onPick: () => void;
};

function OptionLine({ id, row, isLit, isOn, hit, onHover, onPick }: OptionLineProps): JSX.Element {
  return (
    <div id={id} class={"dd-opt" + (row.detail ? " two" : "") + (row.action ? " dd-action" : "") + (isLit ? " dd-hi" : "") + (isOn ? " on" : "")}
      role="option" aria-selected={isOn}
      onMouseMove={() => !isLit && onHover()}
      onMouseDown={(event) => { event.preventDefault(); onPick(); }}>
      <span class="dd-main">
        {row.thumb && <OptionThumb src={row.thumb} />}
        {row.icon && <span class="dd-icon" aria-hidden="true">{row.icon}</span>}
        {row.dot && <OptionDot tone={row.dot} />}
        <FoundLabel label={row.label} hit={hit} />
        {row.desc && <span class="dd-desc">{row.desc}</span>}
        {isOn && <span class="dd-check"><IconCheck size="sm" /></span>}
        {row.remove && <RemoveMark remove={row.remove} />}
      </span>
      {row.detail && <span class="dd-detail">{row.detail}</span>}
    </div>
  );
}

type OptionsProps = {
  listRef: RefObject<HTMLDivElement | null>;
  id: string;
  style: ListStyle;
  rows: ReadonlyArray<OptionRow>;
  hi: number;
  isOn: (row: OptionRow) => boolean;
  onPick: (row: OptionRow) => void;
  onHover: (at: number) => void;
  hit?: string;
  search?: ComponentChildren;
  empty?: ComponentChildren;
  multiple?: boolean;
};

// The open list of a select or a search: the rows, a heading over the first row of each group (a
// frame set's source), the part a search found in bold.
export function Options({ listRef, id, style, rows, hi, isOn, onPick, onHover, hit = "", search, empty, multiple = false }: OptionsProps): JSX.Element {
  return (
    <div class="dd-list" ref={listRef} id={id + "-box"} style={style} tabindex={-1}>
      {search}
      <div role="listbox" id={id} aria-multiselectable={multiple ? "true" : undefined}>
        {rows.map((row, at) => {
          const heading = row.group && (at === 0 || rows[at - 1].group !== row.group)
            ? <div key={"g:" + row.group} class="dd-group" role="presentation">{row.group}</div> : null;
          return [heading, <OptionLine key={row.value} id={optionId(id, at)} row={row} isLit={at === hi} isOn={isOn(row)} hit={hit}
            onHover={() => onHover(at)} onPick={() => onPick(row)} />];
        })}
        {rows.length === 0 && <div class="dd-empty">{empty}</div>}
      </div>
    </div>
  );
}
