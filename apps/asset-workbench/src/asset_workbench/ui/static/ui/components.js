// @ts-check
"use strict";

// The pieces the stages are built from, as preact components: the inline
// "knob" row (Switch, Select, Combo, NumberField, TextField) that the prompts and
// generate forms use, matching sprite-workbench's shared vocabulary. Kept
// deliberately small -- add a widget here when a second stage needs it, not
// before.

import { useEffect, useLayoutEffect, useRef, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { IconCheck, IconChevronDown, IconMinus, IconPipette, IconPlus, IconX } from "./icons.js";
import { hintsFor, useKeymapVersion } from "../lib/keymap.js";
import { useKnob } from "../lib/knobs.js";
import { t, w } from "../lib/i18n.js";

// `ariaLabel` names a switch that has no caption of its own (one in a table row).
/**
 * @param {{
 *   label?: Children,
 *   title?: string,
 *   checked: boolean,
 *   onChange: (event: Event) => void,
 *   ariaLabel?: string,
 * }} props
 */
export function Switch({ label, title, checked, onChange, ariaLabel }) {
  return html`<label class="switch" title=${title}>
    <input type="checkbox" checked=${checked} aria-label=${ariaLabel} onChange=${onChange} />
    <span class="track"><span class="thumb"></span></span>
    <span class="switch-label">${label}</span>
  </label>`;
}

// A plain tick box, for choosing rows in a list (a Switch is for a setting that is on or off).
// It stays a visible native input, so it is found and ticked like one.
/**
 * @param {{
 *   label?: Children,
 *   title?: string,
 *   checked: boolean,
 *   onChange: (event: Event) => void,
 *   ariaLabel?: string,
 *   disabled?: boolean,
 * }} props
 */
export function Check({ label, title, checked, onChange, ariaLabel, disabled = false }) {
  return html`<label class="check-row" title=${title}>
    <input type="checkbox" checked=${checked} disabled=${disabled} aria-label=${ariaLabel} onChange=${onChange} />
    ${label && html`<span>${label}</span>`}
  </label>`;
}

// Two to four views of the same thing, one on at a time: the `.fseg` group. `options` are
// [value, label] pairs, or {value, label, disabled, title, className} when an option needs
// more; a label may be a node (a count beside the words). `onChange(value)` gets the
// option's own value, so numbers stay numbers. `label` is the group's accessible name.
/**
 * @param {{
 *   label: string,
 *   value: any,
 *   options: ReadonlyArray<Segment>,
 *   onChange: (value: any) => void,
 *   wide?: boolean,
 *   className?: string,
 *   disabled?: boolean,
 * }} props
 */
export function Segmented({ label, value, options, onChange, wide = false, className = "", disabled = false }) {
  return html`<div class=${"fseg" + (wide ? " wide" : "") + (className ? " " + className : "")} role="group" aria-label=${label}>
    ${options.map((o) => {
      const option = Array.isArray(o) ? { value: o[0], label: o[1] } : o;
      const on = option.value === value;
      return html`<button type="button" key=${String(option.value)} class=${(on ? "on " : "") + (option.className || "")}
        aria-pressed=${on} disabled=${disabled || option.disabled} title=${option.title}
        aria-label=${typeof option.label === "string" ? undefined : option.title}
        onClick=${() => onChange(option.value)}>${option.label}</button>`;
    })}
  </div>`;
}

// The bar of keyboard shortcuts pinned under a grid or a view. `scope` draws the keymap's actions
// of that scope as they are bound now (lib/keymap.js; `only` picks and orders them by id);
// `lead` and `keys` are [[key, what]] drawn before and after them (a gesture: "dbl-click", "drag").
// `className` adds to `.key-hints` (the compare view un-pins it). `dock` (a selection bar) floats
// just above the bar, out of the flow, so showing it moves no tile.
/**
 * @param {{
 *   keys?: ReadonlyArray<[Children, Children]>,
 *   scope?: string | null,
 *   only?: ReadonlyArray<string> | null,
 *   lead?: ReadonlyArray<[Children, Children]>,
 *   className?: string,
 *   dock?: Children,
 * }} props
 */
export function KeyHints({ keys = [], scope = null, only = null, lead = [], className = "", dock }) {
  useKeymapVersion();
  // Settings › behaviour can turn the hints off; the bar then only carries its dock.
  const shown = useKnob("shell", "hints", true);
  if (!shown && !dock) return null;
  const all = shown ? [...lead, ...(scope ? hintsFor(scope, only) : []), ...keys] : [];
  return html`<div class=${"key-hints" + (shown ? "" : " quiet") + (className ? " " + className : "")} aria-label=${t("keyboard shortcuts")}>
    ${all.map(([key, what], i) => html`<span key=${i}><kbd>${key}</kbd> ${what}</span>`)}
    ${dock && html`<div class="bulk-dock">${dock}</div>`}
  </div>`;
}

// ---- Select, Combo, NumberField -------------------------------------------
//
// Custom controls, because the native ones can't be themed the same on every OS
// (the dropdown list stays light in dark mode, the number spinner is tiny) and
// can't carry a description beside an option. They keep the props, and the
// change-event shape, of the elements they replace -- onChange / onInput are
// called with { currentTarget: { value }, target: { value } } -- so a stage
// reads e.currentTarget.value exactly as before.

// The two prompt formats prompt-forge can write; the prompts stage and the settings
// dialog offer the same choice.
export const TARGET_MODELS = [
  ["qwen", "qwen", w("short image prompts")],
  ["h3", "h3", w("video + audio documents")],
  ["music", "music", w("Music 3 songs: a caption and lyrics")],
];

const changed = (value) => ({ currentTarget: { value }, target: { value } });

// What a field's onInput hears: the input's event, or `changed(value)` from a stepper or a pick.
/** @typedef {(event: { target: { value: string }, currentTarget: { value: string } }) => void} InputHandler */
// A choice in a list: a value, [value, label, desc?] or { value, label, desc, detail, search, group, action, disabled }.
/** @typedef {string | number | [any, Children?, string?] | { value: any, label?: Children, desc?: string, detail?: string, search?: string, group?: string, action?: boolean, disabled?: boolean, title?: string, className?: string }} Choice */
// A Segmented option: [value, label] or { value, label, disabled, title, className }.
/** @typedef {[any, Children] | { value: any, label: Children, disabled?: boolean, title?: string, className?: string }} Segment */
// A MenuButton or ContextMenu row: an action, or "divider".
/** @typedef {"divider" | { id: string, label: Children, desc?: string, danger?: boolean, disabled?: boolean, mark?: string, icon?: any, on?: boolean, key?: string }} MenuItem */

// An option is "a", ["a", "Label", "description"], or { value, label, desc, detail, search }:
// `detail` is a second line under the label, `search` more words it is found by.
function normalize(options) {
  return (options || []).map((o) =>
    Array.isArray(o)
      ? { value: String(o[0]), label: o[1] ?? String(o[0]), desc: o[2] || "" }
      : typeof o === "object" && o !== null
      ? { value: String(o.value), label: o.label ?? String(o.value), desc: o.desc || "", detail: o.detail || "", search: o.search || "",
          group: o.group || "", action: !!o.action }
      : { value: String(o), label: String(o), desc: "" }
  );
}

// Keep the highlighted row in view when arrowing through a long list.
function useScrollToHighlight(listRef, open, hi) {
  useEffect(() => {
    if (!open || !listRef.current) return;
    const row = listRef.current.querySelector(".dd-opt.dd-hi");
    if (row && row.scrollIntoView) row.scrollIntoView({ block: "nearest" });
  }, [open, hi]);
}

const LIST_MAX = 320; // tallest a list grows before it scrolls
const LIST_GAP = 4;
const EDGE = 8; // kept clear of the window's edges
const SEARCH_AFTER = 8; // a list longer than this opens with a search field

// Where an open list goes. It is fixed to the window rather than placed under its box in
// the page, so a dialog that scrolls (the refine panel) cannot clip it. It opens under the
// box, or over it when there is more room above, as tall as that room allows, and is placed
// again whenever anything scrolls or the window changes size. Until it is measured it is
// drawn transparent, so it never flashes in the wrong place.
export function useAnchoredList(boxRef, listRef, open) {
  const [style, setStyle] = useState(null);
  // Before the browser paints, so the list is never seen, or found, where it was not put.
  useLayoutEffect(() => {
    if (!open) { setStyle(null); return undefined; }
    const place = () => {
      const box = boxRef.current;
      if (!box) return;
      const r = box.getBoundingClientRect();
      const vw = window.innerWidth;
      const vh = window.innerHeight;
      const below = vh - r.bottom - LIST_GAP - EDGE;
      const above = r.top - LIST_GAP - EDGE;
      const up = below < Math.min(LIST_MAX, 180) && above > below;
      const room = Math.max(60, Math.min(LIST_MAX, up ? above : below));
      const maxWidth = Math.min(420, vw - 2 * EDGE);
      const width = listRef.current ? Math.min(listRef.current.offsetWidth, maxWidth) : r.width;
      const left = Math.max(EDGE, Math.min(r.left, vw - EDGE - width));
      setStyle({
        left: `${left}px`, minWidth: `${Math.min(r.width, maxWidth)}px`, maxWidth: `${maxWidth}px`,
        maxHeight: `${room}px`,
        ...(up ? { bottom: `${vh - r.top + LIST_GAP}px` } : { top: `${r.bottom + LIST_GAP}px` }),
      });
    };
    place();
    window.addEventListener("resize", place);
    window.addEventListener("scroll", place, true);
    return () => {
      window.removeEventListener("resize", place);
      window.removeEventListener("scroll", place, true);
    };
  }, [open]);
  // Transparent rather than hidden, so the search field in it can take focus at once.
  return style || { opacity: 0, pointerEvents: "none", left: "0px", top: "0px" };
}

let listSeq = 0;

// An option matches a search when its label, its description or its second line holds it.
const matches = (row, needle) =>
  !needle || [row.label, row.desc, row.detail, row.search].some((t) => t && t.toLowerCase().includes(needle));

function Options({ listRef, id, style, rows, hi, isOn, onPick, onHover, hit, search, empty }) {
  return html`<div class="dd-list" ref=${listRef} id=${id} style=${style} tabindex="-1">
    ${search}
    <div role="listbox">
      ${rows.map((row, i) => {
        const at = hit ? row.label.toLowerCase().indexOf(hit) : -1;
        // A heading over the first row of each group (a frame set's source).
        const heading = row.group && (i === 0 || rows[i - 1].group !== row.group)
          ? html`<div key=${"g:" + row.group} class="dd-group" role="presentation">${row.group}</div>` : null;
        return [heading, html`<div key=${row.value}
          class=${"dd-opt" + (row.detail ? " two" : "") + (row.action ? " dd-action" : "") + (i === hi ? " dd-hi" : "") + (isOn(row) ? " on" : "")}
          role="option" aria-selected=${isOn(row)}
          onMouseMove=${() => i !== hi && onHover(i)}
          onMouseDown=${(e) => { e.preventDefault(); onPick(row); }}>
          <span class="dd-main">
            <span class="dd-label">${at >= 0
              ? html`${row.label.slice(0, at)}<b>${row.label.slice(at, at + hit.length)}</b>${row.label.slice(at + hit.length)}`
              : row.label}</span>
            ${row.desc && html`<span class="dd-desc">${row.desc}</span>`}
            ${isOn(row) && html`<span class="dd-check"><${IconCheck} size="sm" /></span>`}
          </span>
          ${row.detail && html`<span class="dd-detail">${row.detail}</span>`}
        </div>`];
      })}
      ${rows.length === 0 && html`<div class="dd-empty">${empty}</div>`}
    </div>
  </div>`;
}

// The bare select, for forms that lay out their own label (the settings dialog). An option
// may carry a second line (`detail`), words it is found by (`search`), a `group` it is headed
// under (rows of a group follow each other) and `action` for a last row that does rather than chooses. A long list opens
// with a search field (`searchable` forces it either way). `variant="chip"` draws the box as
// a filter-bar chip, lit when a value other than "" is chosen; `placeholder` names "".
/**
 * @param {{
 *   value: any,
 *   options: ReadonlyArray<Choice>,
 *   onChange: InputHandler,
 *   label?: string,
 *   disabled?: boolean,
 *   searchable?: boolean,
 *   variant?: "box" | "chip",
 *   placeholder?: string,
 *   className?: string,
 * }} props
 */
export function SelectBox({
  value, options, onChange, label, disabled, searchable, variant = "box", placeholder = "", className = "",
}) {
  const rows = normalize(options);
  const [open, setOpen] = useState(false);
  const [hi, setHi] = useState(0);
  const [query, setQuery] = useState("");
  const [id] = useState(() => `dd-list-${++listSeq}`);
  const wrapRef = useRef(null);
  const boxRef = useRef(null);
  const listRef = useRef(null);
  const searchRef = useRef(null);
  const typed = useRef({ text: "", at: 0 });
  const withSearch = searchable ?? rows.length > SEARCH_AFTER;
  const needle = query.trim().toLowerCase();
  const shown = withSearch ? rows.filter((r) => matches(r, needle)) : rows;
  useScrollToHighlight(listRef, open, hi);
  const style = useAnchoredList(boxRef, listRef, open);

  const current = rows.findIndex((r) => r.value === String(value));
  const show = (start = "") => {
    setQuery(start);
    const from = start ? rows.filter((r) => matches(r, start.toLowerCase())) : rows;
    setHi(Math.max(0, start ? 0 : from.findIndex((r) => r.value === String(value))));
    setOpen(true);
  };
  const close = (refocus) => {
    setOpen(false);
    setQuery("");
    if (refocus && boxRef.current) boxRef.current.focus();
  };
  const pick = (row) => { onChange(changed(row.value)); close(true); };
  useEffect(() => { if (open && withSearch && searchRef.current) searchRef.current.focus(); }, [open]);

  const keys = (e) => {
    if (disabled) return;
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault();
      if (!open) return show();
      if (shown.length) setHi((h) => (h + (e.key === "ArrowDown" ? 1 : -1) + shown.length) % shown.length);
    } else if ((e.key === "Home" || e.key === "End") && open && !withSearch) {
      e.preventDefault();
      setHi(e.key === "Home" ? 0 : shown.length - 1);
    } else if (e.key === "Enter" && open) {
      e.preventDefault();
      if (shown[hi]) pick(shown[hi]);
    } else if (e.key === " " && open && !withSearch) {
      e.preventDefault();
      if (shown[hi]) pick(shown[hi]);
    } else if (e.key === "Escape" && open) {
      e.preventDefault();
      e.stopPropagation(); // a dialog under it closes on Escape too
      close(true);
    } else if (e.key === "Tab" && open) {
      close(false);
    } else if (!open && e.key.length === 1 && !e.ctrlKey && !e.metaKey && !e.altKey && e.key !== " ") {
      if (withSearch) { e.preventDefault(); return show(e.key); }
      // Typing jumps to the next row starting with what was typed, like a native select.
      const now = Date.now();
      const sofar = typed.current;
      sofar.text = now - sofar.at < 700 ? sofar.text + e.key.toLowerCase() : e.key.toLowerCase();
      sofar.at = now;
      const found = rows.findIndex((r) => r.label.toLowerCase().startsWith(sofar.text));
      if (found >= 0) onChange(changed(rows[found].value));
    }
  };

  const chip = variant === "chip";
  const text = current >= 0 ? rows[current].label : String(value ?? "") || placeholder;
  const search = withSearch && html`<input ref=${searchRef} type="text" class="dd-search" value=${query}
    placeholder=${t("search")} aria-label=${t("search {what}", { what: label || t("options") })} aria-controls=${id}
    onInput=${(e) => { setQuery(e.currentTarget.value); setHi(0); }} />`;

  // Focus leaving the whole control (a click elsewhere, Tab) closes the list; the list itself
  // takes focus when its scrollbar is used, so that does not.
  return html`<div class=${"dd" + (chip ? " chip" : "") + (className ? " " + className : "")} ref=${wrapRef}
      onKeyDown=${keys}
      onFocusOut=${(e) => { if (open && !(wrapRef.current && wrapRef.current.contains(e.relatedTarget))) close(false); }}>
    <button type="button" ref=${boxRef} disabled=${disabled} role="combobox"
      class=${chip ? "fchip dd-chipbox" + (value ? " on" : "") + (open ? " open" : "") : "dd-box" + (open ? " open" : "")}
      aria-haspopup="listbox" aria-expanded=${open} aria-controls=${id} aria-label=${label} data-value=${String(value ?? "")}
      onClick=${() => (open ? close(false) : show())}>
      <span class="dd-value">${text}</span>
      <span class=${"dd-chev" + (open ? " up" : "")}><${IconChevronDown} size=${chip ? "sm" : "md"} /></span>
    </button>
    ${open && rows.length > 0 &&
    html`<${Options} listRef=${listRef} id=${id} style=${style} rows=${shown} hi=${hi} onPick=${pick} onHover=${setHi}
      hit=${needle} search=${search} empty=${t("nothing matches “{query}”", { query: query.trim() })}
      isOn=${(r) => r.value === String(value)} />`}
  </div>`;
}

// A button that opens a list of actions (not a value to choose, which is SelectBox): the set
// bar's "+ import…" and "this set". An item is { id, label, desc, danger, disabled, mark, icon, on }
// or "divider"; `mark` is a short tag drawn before the label and `on` ticks the item that was
// used last, which is where the list opens. `onPick(id)` hears the chosen one. Placed, closed
// and keyed like SelectBox. With `icon` the trigger is a bare icon button (named by `label`,
// which is then only for assistive technology) instead of a tonal one; `caret` draws a chevron
// after the label, for a menu named in words ("this set", "+ add").
/**
 * @param {{
 *   label: Children,
 *   title?: string,
 *   items: ReadonlyArray<MenuItem>,
 *   onPick: (id: string) => void,
 *   disabled?: boolean,
 *   className?: string,
 *   icon?: any,
 *   caret?: boolean,
 * }} props
 */
export function MenuButton({ label, title, items, onPick, disabled, className = "", icon = null, caret = false }) {
  const [open, setOpen] = useState(false);
  const [hi, setHi] = useState(0);
  const [id] = useState(() => `dd-menu-${++listSeq}`);
  const wrapRef = useRef(null);
  const boxRef = useRef(null);
  const listRef = useRef(null);
  const style = useAnchoredList(boxRef, listRef, open);
  const acts = items.filter((i) => i !== "divider");
  const enabled = (i) => !acts[i].disabled;
  const close = (refocus) => { setOpen(false); if (refocus && boxRef.current) boxRef.current.focus(); };
  const show = () => {
    const last = acts.findIndex((a) => a.on && !a.disabled);
    setHi(last >= 0 ? last : Math.max(0, acts.findIndex((a) => !a.disabled)));
    setOpen(true);
  };
  const pick = (item) => { if (item.disabled) return; close(true); onPick(item.id); };
  const step = (by) => {
    let at = hi;
    for (let n = 0; n < acts.length; n++) {
      at = (at + by + acts.length) % acts.length;
      if (enabled(at)) return setHi(at);
    }
  };
  const keys = (e) => {
    if (disabled) return;
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault();
      if (!open) return show();
      step(e.key === "ArrowDown" ? 1 : -1);
    } else if ((e.key === "Enter" || e.key === " ") && open) {
      e.preventDefault();
      if (acts[hi]) pick(acts[hi]);
    } else if (e.key === "Escape" && open) {
      e.preventDefault();
      e.stopPropagation();
      close(true);
    } else if (e.key === "Tab" && open) {
      close(false);
    }
  };
  useScrollToHighlight(listRef, open, hi);
  let at = -1;
  return html`<div class=${"dd menu-btn" + (className ? " " + className : "")} ref=${wrapRef} onKeyDown=${keys}
      onFocusOut=${(e) => { if (open && !(wrapRef.current && wrapRef.current.contains(e.relatedTarget))) close(false); }}>
    <button type="button" ref=${boxRef} class=${(icon ? "icon-btn" : "btn tonal small") + (open ? " open" : "")} disabled=${disabled} title=${title}
      aria-haspopup="menu" aria-expanded=${open} aria-controls=${id} aria-label=${icon ? label : undefined}
      onClick=${() => (open ? close(false) : show())}>${icon || label}${!icon && caret && html`<${IconChevronDown} size="sm" />`}</button>
    ${open && html`<div class="dd-list" ref=${listRef} id=${id} style=${style} tabindex="-1" role="menu" aria-label=${typeof label === "string" ? label : title}>
      ${items.map((item, n) => {
        if (item === "divider") return html`<div key=${"d" + n} class="dd-divider" role="separator"></div>`;
        const mine = ++at;
        return html`<div key=${item.id} role="menuitem" aria-disabled=${!!item.disabled}
          class=${"dd-opt two" + (mine === hi ? " dd-hi" : "") + (item.danger ? " danger" : "") + (item.disabled ? " off" : "")}
          onMouseMove=${() => !item.disabled && mine !== hi && setHi(mine)}
          onMouseDown=${(e) => { e.preventDefault(); pick(item); }}>
          <span class="dd-main">
            ${item.mark && html`<span class="dd-mark" aria-hidden="true">${item.mark}</span>`}
            ${item.icon && html`<span class="dd-icon" aria-hidden="true">${item.icon}</span>`}
            <span class="dd-label">${item.label}</span>
            ${item.on && html`<span class="dd-check"><${IconCheck} size="sm" /></span>`}
          </span>
          ${item.desc && html`<span class="dd-detail">${item.desc}</span>`}
        </div>`;
      })}
    </div>`}
  </div>`;
}

// MenuButton's list opened at the pointer instead of under a button: a right-click's. `at` is the
// press in the window ({ x, y }); items are MenuButton's, plus `key`, the shortcut drawn at the
// right, and `on`, a tick. An item's `desc` is a second line under its label, as in MenuButton,
// so the label is never cut short for it. `head` is drawn above them (what the menu is about). The list takes the
// focus as it opens and moves away from the window's edges; Esc, a press outside it, a scroll or
// another window closes it, and `onClose` hears that as it hears a pick.
/**
 * @param {{
 *   at: { x: number, y: number },
 *   label: string,
 *   items: ReadonlyArray<MenuItem>,
 *   head?: Children,
 *   onPick: (id: string) => void,
 *   onClose: () => void,
 * }} props
 */
export function ContextMenu({ at, label, items, head = null, onPick, onClose }) {
  const listRef = useRef(null);
  const acts = items.filter((i) => i !== "divider");
  const [hi, setHi] = useState(() => Math.max(0, acts.findIndex((a) => !a.disabled)));
  const [style, setStyle] = useState(/** @type {Record<string, string | number>} */ ({ left: `${at.x}px`, top: `${at.y}px`, opacity: 0 }));
  const live = useRef(onClose);
  live.current = onClose;

  useLayoutEffect(() => {
    const list = listRef.current;
    if (!list) return;
    const vw = window.innerWidth;
    const vh = window.innerHeight;
    const w = list.offsetWidth;
    const h = Math.min(list.offsetHeight, vh - 2 * EDGE);
    const left = at.x + w + EDGE > vw ? Math.max(EDGE, at.x - w) : at.x;
    const top = at.y + h + EDGE > vh ? Math.max(EDGE, Math.min(at.y, vh - EDGE) - h) : at.y;
    setStyle({ left: `${left}px`, top: `${top}px`, maxHeight: `${vh - 2 * EDGE}px` });
    list.focus({ preventScroll: true });
  }, [at.x, at.y]);

  useEffect(() => {
    const away = (e) => { if (!(listRef.current && listRef.current.contains(e.target))) live.current(); };
    const gone = () => live.current();
    window.addEventListener("pointerdown", away, true);
    window.addEventListener("resize", gone);
    window.addEventListener("blur", gone);
    window.addEventListener("scroll", gone, true);
    return () => {
      window.removeEventListener("pointerdown", away, true);
      window.removeEventListener("resize", gone);
      window.removeEventListener("blur", gone);
      window.removeEventListener("scroll", gone, true);
    };
  }, []);

  const pick = (item) => { if (item.disabled) return; onClose(); onPick(item.id); };
  const step = (by) => {
    let n = hi;
    for (let k = 0; k < acts.length; k++) {
      n = (n + by + acts.length) % acts.length;
      if (!acts[n].disabled) return setHi(n);
    }
  };
  // Every key stops here, so the page under the menu does not act on it as well.
  const keys = (e) => {
    e.stopPropagation();
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault();
      step(e.key === "ArrowDown" ? 1 : -1);
    } else if (e.key === "Enter" || e.key === " ") {
      e.preventDefault();
      if (acts[hi]) pick(acts[hi]);
    } else if (e.key === "Escape" || e.key === "Tab") {
      e.preventDefault();
      onClose();
    }
  };
  useScrollToHighlight(listRef, true, hi);
  let n = -1;
  return html`<div class="dd-list ctx-menu" ref=${listRef} style=${style} tabindex="-1" role="menu" aria-label=${label}
      onKeyDown=${keys} onContextMenu=${(e) => e.preventDefault()}>
    ${head && html`<div class="ctx-head">${head}</div>`}
    ${items.map((item, i) => {
      if (item === "divider") return html`<div key=${"d" + i} class="dd-divider" role="separator"></div>`;
      const mine = ++n;
      return html`<div key=${item.id} role="menuitem" aria-disabled=${!!item.disabled}
        class=${"dd-opt" + (item.desc ? " two" : "") + (mine === hi ? " dd-hi" : "") + (item.danger ? " danger" : "") + (item.disabled ? " off" : "")}
        onMouseMove=${() => !item.disabled && mine !== hi && setHi(mine)}
        onMouseDown=${(e) => { e.preventDefault(); if (e.button === 0) pick(item); }}>
        <span class="dd-main">
          ${item.icon && html`<span class="dd-icon" aria-hidden="true">${item.icon}</span>`}
          <span class="dd-label">${item.label}</span>
          ${item.on && html`<span class="dd-check"><${IconCheck} size="sm" /></span>`}
          ${item.key && html`<span class="ctx-key">${item.key}</span>`}
        </span>
        ${item.desc && html`<span class="dd-detail">${item.desc}</span>`}
      </div>`;
    })}
  </div>`;
}

/**
 * @param {{
 *   label: Children,
 *   title?: string,
 *   value: any,
 *   options: ReadonlyArray<Choice>,
 *   onChange: InputHandler,
 *   disabled?: boolean,
 *   searchable?: boolean,
 * }} props
 */
export function Select({ label, title, value, options, onChange, disabled, searchable }) {
  return html`<div class="knob" title=${title}>
    <span class="knob-label">${label}</span>
    <${SelectBox} value=${value} options=${options} onChange=${onChange}
      label=${label} disabled=${disabled} searchable=${searchable} />
  </div>`;
}

// A text field with a list of suggestions. What is typed is the value, so a name
// that isn't on the list is accepted as it stands and tagged "custom".
/**
 * @param {{
 *   value: string,
 *   options: ReadonlyArray<Choice>,
 *   onInput: InputHandler,
 *   placeholder?: string,
 *   label?: string,
 * }} props
 */
export function ComboBox({ value, options, onInput, placeholder, label }) {
  const rows = normalize(options);
  const text = String(value ?? "");
  const [open, setOpen] = useState(false);
  const [hi, setHi] = useState(-1);
  // Opened by the chevron (or arrow key) lists everything; typing narrows it.
  const [all, setAll] = useState(false);
  const [id] = useState(() => `dd-list-${++listSeq}`);
  const wrapRef = useRef(null);
  const boxRef = useRef(null);
  const listRef = useRef(null);
  useScrollToHighlight(listRef, open, hi);
  const style = useAnchoredList(boxRef, listRef, open);

  const needle = all ? "" : text.trim().toLowerCase();
  const shown = needle ? rows.filter((r) => r.label.toLowerCase().includes(needle)) : rows;
  const known = rows.some((r) => r.value === text);
  const pick = (row) => { onInput(changed(row.value)); setOpen(false); setAll(false); };

  const keys = (e) => {
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault();
      if (!open) { setAll(true); setOpen(true); setHi(-1); return; }
      if (shown.length) setHi((h) => (h + (e.key === "ArrowDown" ? 1 : -1) + shown.length) % shown.length);
    } else if (e.key === "Enter") {
      if (open && hi >= 0 && shown[hi]) { e.preventDefault(); pick(shown[hi]); }
      else setOpen(false);
    } else if (e.key === "Escape" && open) {
      e.preventDefault();
      e.stopPropagation();
      setOpen(false);
    }
  };

  return html`<div class="dd" ref=${wrapRef}
      onFocusOut=${(e) => { if (!(wrapRef.current && wrapRef.current.contains(e.relatedTarget))) { setOpen(false); setAll(false); } }}>
    <div class=${"dd-box combo" + (open ? " open" : "")} ref=${boxRef}>
      <input type="text" class="dd-input" value=${text} placeholder=${placeholder}
        role="combobox" aria-expanded=${open} aria-controls=${id} aria-label=${label}
        onInput=${(e) => { onInput(changed(e.currentTarget.value)); setAll(false); setHi(-1); setOpen(rows.length > 0); }}
        onKeyDown=${keys} />
      ${text && !known && !open && rows.length > 0 && html`<span class="dd-tag">${t("custom")}</span>`}
      ${rows.length > 0 &&
      html`<button type="button" class=${"dd-chev split" + (open ? " up" : "")} tabindex="-1"
        aria-label=${t("show options")}
        onMouseDown=${(e) => { e.preventDefault(); setAll(true); setHi(-1); setOpen(!open); }}>
        <${IconChevronDown} size="md" /></button>`}
    </div>
    ${open && shown.length > 0 &&
    html`<${Options} listRef=${listRef} id=${id} style=${style} rows=${shown} hi=${hi} onPick=${pick} onHover=${setHi}
      hit=${needle} isOn=${(r) => r.value === text} />`}
  </div>`;
}

/**
 * @param {{
 *   label: Children,
 *   title?: string,
 *   value: string,
 *   options: ReadonlyArray<Choice>,
 *   onInput: InputHandler,
 *   placeholder?: string,
 * }} props
 */
export function Combo({ label, title, value, options, onInput, placeholder }) {
  return html`<div class="knob" title=${title}>
    <span class="knob-label">${label}</span>
    <${ComboBox} value=${value} options=${options} onInput=${onInput}
      placeholder=${placeholder} label=${label} />
  </div>`;
}

// A search box whose `key:value` terms (`tag:idle`, `-tag:old`, `project:"fox girl"`) stand as
// chips, each with an x, ahead of the free words being typed. The text is the value: `onChange`
// gets the whole search string, chips and words, and the same string typed in by hand means
// the same. A term becomes a chip when it is finished (a space after it, Enter, or picked from
// the list); Backspace in an empty box turns the last chip back into text to edit. `keys` are
// the words that make a term a chip; `suggestions` are options ("tag:idle", with a `desc` such
// as a count) offered under the box as the last word is typed.
const QUERY_TERM = /(-?)(?:([A-Za-z]+):)?(?:"([^"]*)"|(\S+))/g;

function splitQuery(text, keys) {
  const chips = [];
  const rest = [];
  for (const [raw, minus, key, quoted, bare] of String(text ?? "").matchAll(QUERY_TERM)) {
    const name = (key || "").toLowerCase();
    const value = (quoted ?? bare ?? "").trim();
    (keys.includes(name) && value && (!minus || name !== "label") ? chips : rest).push(raw);
  }
  return { chips, rest: rest.join(" ") };
}

const flatten = (text) => String(text ?? "").trim().split(/\s+/).join(" ");

/**
 * @param {{
 *   value: string,
 *   onChange: (value: string) => void,
 *   keys?: ReadonlyArray<string>,
 *   suggestions?: any,
 *   placeholder?: string,
 *   label?: string,
 * }} props
 */
export function QueryInput({ value, onChange, keys, suggestions, placeholder, label }) {
  const [chips, setChips] = useState(() => splitQuery(value, keys).chips);
  const [draft, setDraft] = useState(() => splitQuery(value, keys).rest);
  const [open, setOpen] = useState(false);
  const [hi, setHi] = useState(-1);
  const [all, setAll] = useState(false);
  const [id] = useState(() => `dd-list-${++listSeq}`);
  const wrapRef = useRef(null);
  const boxRef = useRef(null);
  const listRef = useRef(null);
  const inputRef = useRef(null);
  const whole = (c, d) => flatten([...c, d].join(" "));
  // A search set from outside (a saved one applied, the last one restored) replaces what is here.
  useEffect(() => {
    if (flatten(value) === whole(chips, draft)) return;
    const next = splitQuery(value, keys);
    setChips(next.chips);
    setDraft(next.rest);
  }, [value]);

  const fragment = /(\S*)$/.exec(draft)?.[1] ?? "";
  const needle = fragment.toLowerCase();
  // A "-" typed first turns the suggestions into their negations ("-tag:idle").
  const sign = needle.startsWith("-") ? "-" : "";
  const shown = normalize(suggestions)
    .map((r) => (sign ? { ...r, value: sign + r.value, label: sign + r.label } : r))
    .filter((r) => !chips.includes(r.value) && (all || (needle && r.value.toLowerCase().includes(needle))))
    .slice(0, 8);
  const visible = open && shown.length > 0;
  useScrollToHighlight(listRef, visible, hi);
  const style = useAnchoredList(boxRef, listRef, visible);

  const set = (nextChips, nextDraft) => {
    setChips(nextChips);
    setDraft(nextDraft);
    onChange(whole(nextChips, nextDraft));
  };
  // Finished terms in `text` become chips; an open quote means the term is not finished.
  const settle = (text) => {
    if ((text.match(/"/g) || []).length % 2) return set(chips, text);
    const made = splitQuery(text, keys);
    set([...chips, ...made.chips], made.rest ? made.rest + " " : "");
  };
  const pick = (row) => {
    set([...chips, row.value], draft.slice(0, draft.length - fragment.length));
    setOpen(false); setAll(false); setHi(-1);
  };
  const typed = (text) => {
    if (/\s$/.test(text)) settle(text); else set(chips, text);
    setAll(false); setHi(-1); setOpen(true);
  };
  const drop = (chip) => {
    set(chips.filter((c) => c !== chip), draft);
    if (inputRef.current) inputRef.current.focus();
  };

  const keysDown = (e) => {
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      if (!suggestions || !suggestions.length) return;
      e.preventDefault();
      if (!visible) { setAll(true); setOpen(true); setHi(-1); return; }
      setHi((h) => (h + (e.key === "ArrowDown" ? 1 : -1) + shown.length) % shown.length);
    } else if (e.key === "Enter") {
      e.preventDefault();
      if (visible && hi >= 0 && shown[hi]) pick(shown[hi]);
      else if (draft.trim()) settle(draft + " ");
      setOpen(false);
    } else if (e.key === "Escape" && open) {
      e.preventDefault();
      e.stopPropagation();
      setOpen(false);
    } else if (e.key === "Backspace" && draft === "" && chips.length > 0) {
      e.preventDefault();
      set(chips.slice(0, -1), chips[chips.length - 1]);
    }
  };

  return html`<div class="dd query" ref=${wrapRef}
      onFocusOut=${(e) => { if (!(wrapRef.current && wrapRef.current.contains(e.relatedTarget))) { setOpen(false); setAll(false); } }}>
    <div class=${"dd-box combo query-box" + (visible ? " open" : "")} ref=${boxRef}
      onClick=${() => inputRef.current && inputRef.current.focus()}>
      ${chips.map((chip) => html`<span class="tag-chip live" key=${chip}>${chip}
        <button type="button" aria-label=${t("remove {what}", { what: chip })} onClick=${(e) => { e.stopPropagation(); drop(chip); }}>
          <${IconX} size="xs" /></button></span>`)}
      <input type="text" class="dd-input" ref=${inputRef} value=${draft}
        placeholder=${chips.length ? "" : placeholder} role="combobox" aria-expanded=${visible}
        aria-controls=${id} aria-label=${label} autocomplete="off" spellcheck="false"
        onInput=${(e) => typed(e.currentTarget.value)} onKeyDown=${keysDown} />
    </div>
    ${visible && html`<${Options} listRef=${listRef} id=${id} style=${style} rows=${shown} hi=${hi}
      onPick=${pick} onHover=${setHi} hit=${needle} isOn=${() => false} />`}
  </div>`;
}

const number = (text) => {
  const t = String(text ?? "").trim().replace(",", ".");
  return t !== "" && !Number.isNaN(Number(t)) ? Number(t) : null;
};

// A number box with - / + steppers. Typed text is passed up as typed; it is
// clamped to min/max, and rounded to the step's decimals, when the field loses
// focus. Out-of-range text shows the limit instead of silently changing.
/**
 * @param {{
 *   label?: Children,
 *   title?: string,
 *   value: string | number | null | undefined,
 *   min?: number | string,
 *   max?: number | string,
 *   step?: number | string,
 *   unit?: Children,
 *   placeholder?: string,
 *   onInput: InputHandler,
 *   stepper?: boolean,
 *   disabled?: boolean,
 *   action?: { label: string, icon: any, onClick: () => void, disabled?: boolean } | null,
 * }} props
 */
export function NumberField({
  label, title, value, min, max, step, unit, placeholder, onInput, stepper = true, disabled, action,
}) {
  const lo = min === undefined || min === "" ? -Infinity : Number(min);
  const hi = max === undefined || max === "" ? Infinity : Number(max);
  const by = Number(step) || 1;
  const places = by < 1 ? String(by).split(".")[1].length : 0;
  const fix = (n) => Number(Math.min(hi, Math.max(lo, n)).toFixed(places));
  const text = String(value ?? "");
  const n = number(text);
  const bad = text.trim() !== "" && (n === null || n < lo || n > hi);
  const range = Number.isFinite(lo) && Number.isFinite(hi) ? t("{lo} to {hi}", { lo, hi })
    : Number.isFinite(lo) ? t("{lo} or more", { lo }) : Number.isFinite(hi) ? t("{hi} or less", { hi }) : "";
  const nudge = (dir, big) =>
    onInput(changed(String(fix((n ?? (Number.isFinite(lo) ? lo : 0)) + dir * by * (big ? 10 : 1)))));

  return html`<div class="knob" title=${title || (range ? t("{range}, step {by}", { range, by }) : "")}>
    <span class="knob-label">${label}</span>
    <div class="dd">
      <div class=${"dd-box num" + (bad ? " err" : "")} aria-disabled=${disabled}
        style=${disabled ? "opacity:.5;pointer-events:none" : ""}>
        ${stepper && html`<button type="button" class="num-btn" tabindex="-1" aria-label="decrease"
          disabled=${n !== null && n <= lo}
          onMouseDown=${(e) => e.preventDefault()} onClick=${() => nudge(-1, false)}>
          <${IconMinus} size="sm" /></button>`}
        <input type="text" inputmode="decimal" class=${"num-input" + (stepper ? "" : " left")}
          value=${text} placeholder=${placeholder} aria-label=${label} aria-invalid=${bad}
          disabled=${disabled}
          onInput=${(e) => onInput(changed(e.currentTarget.value))}
          onBlur=${() => { if (n !== null) { const f = String(fix(n)); if (f !== text) onInput(changed(f)); } }}
          onKeyDown=${(e) => {
            if (!stepper || (e.key !== "ArrowUp" && e.key !== "ArrowDown")) return;
            e.preventDefault();
            nudge(e.key === "ArrowUp" ? 1 : -1, e.shiftKey);
          }} />
        ${unit && html`<span class="num-unit">${unit}</span>`}
        ${stepper && html`<button type="button" class="num-btn" tabindex="-1" aria-label="increase"
          disabled=${n !== null && n >= hi}
          onMouseDown=${(e) => e.preventDefault()} onClick=${() => nudge(1, false)}>
          <${IconPlus} size="sm" /></button>`}
        ${action && html`<button type="button" class="num-btn" title=${action.label} aria-label=${action.label}
          disabled=${action.disabled} onClick=${action.onClick}><${action.icon} size="md" /></button>`}
      </div>
      ${bad && html`<span class="dd-err">${n === null ? t("enter a number") : t("must be {range}", { range })}</span>`}
    </div>
  </div>`;
}

// A line of text. With `label` it is a captioned `.knob` row; `bare` draws the input alone, for a
// field the caller captions itself (then `label`, or `ariaLabel`, only names it). `type` is "text",
// "search" or "password"; `onEnter` hears Enter and takes it; `className` is the input's look
// ("select text" by default; `plib-search`, `fbar-search`, "" for a field's own).
/**
 * @param {{
 *   label?: Children,
 *   title?: string,
 *   value: string | number | null | undefined,
 *   placeholder?: string,
 *   onInput?: (event: any) => void,
 *   type?: "text" | "search" | "password",
 *   bare?: boolean,
 *   className?: string,
 *   onEnter?: (event: KeyboardEvent) => void,
 *   onKeyDown?: (event: KeyboardEvent) => void,
 *   onBlur?: (event: FocusEvent) => void,
 *   inputRef?: AnyRef,
 *   disabled?: boolean,
 *   maxLength?: number,
 *   ariaLabel?: string,
 *   autoFocus?: boolean,
 * }} props
 */
export function TextField({
  label, title, value, placeholder, onInput, type = "text", bare = false, className = "select text",
  onEnter, onKeyDown, onBlur, inputRef, disabled, maxLength, ariaLabel, autoFocus,
}) {
  const keys = onEnter || onKeyDown
    ? (e) => {
      if (onEnter && e.key === "Enter") { e.preventDefault(); onEnter(e); return; }
      if (onKeyDown) onKeyDown(e);
    }
    : undefined;
  const input = html`<input type=${type} class=${className || undefined} value=${value} placeholder=${placeholder}
    ref=${inputRef} aria-label=${ariaLabel || (bare ? label : undefined)} title=${bare ? title : undefined}
    disabled=${disabled} maxlength=${maxLength} autofocus=${autoFocus}
    onInput=${onInput} onKeyDown=${keys} onBlur=${onBlur} />`;
  return bare ? input : html`<label class="knob" title=${title}>${label}
    ${input}
  </label>`;
}

// ---- ColorBox ---------------------------------------------------------------
//
// A colour, as a swatch that opens a picker under it: a saturation x value square, a slider
// with a number for each of H, S and V (or R, G and B), the hex, the colours of what is being
// edited and the last ones picked anywhere. `value` is "#rrggbb"; `onInput` hears every move,
// in the event shape the other controls send. `palette` is called as the picker opens and
// returns the "#rrggbb" colours it offers under `paletteLabel` (none: the row is left out).
// `onSample`, from a page with pixels to pick from (edit), puts a pipette beside the hex. Pressed,
// it hands the page `{ preview(hex), take(hex), cancel() }` for the pointer moving over a pixel,
// clicking one or giving up; the picker stays open and shows the colour under the pointer. When
// the picker ends it itself (Esc, a press elsewhere, the pipette again, closing) the page hears
// `onSample(null)`.

const RECENTS_KEY = "colour-recents";
const RECENTS_MAX = 10;
const HUES = "#f00, #ff0, #0f0, #0ff, #00f, #f0f, #f00";

const clamp = (n, lo, hi) => Math.min(hi, Math.max(lo, n));
const hex2 = (n) => Math.round(n).toString(16).padStart(2, "0");
const toHex = ({ r, g, b }) => `#${hex2(r)}${hex2(g)}${hex2(b)}`;

function parseHex(text) {
  const m = /^#?([0-9a-f]{3}|[0-9a-f]{6})$/i.exec(String(text ?? "").trim());
  if (!m) return null;
  const h = m[1].length === 3 ? [...m[1]].map((c) => c + c).join("") : m[1];
  return { r: parseInt(h.slice(0, 2), 16), g: parseInt(h.slice(2, 4), 16), b: parseInt(h.slice(4, 6), 16) };
}

// h in degrees, s and v from 0 to 100.
function rgbToHsv({ r, g, b }) {
  const [R, G, B] = [r / 255, g / 255, b / 255];
  const max = Math.max(R, G, B);
  const d = max - Math.min(R, G, B);
  let h = 0;
  if (d) h = max === R ? ((G - B) / d) % 6 : max === G ? (B - R) / d + 2 : (R - G) / d + 4;
  return { h: (h * 60 + 360) % 360, s: max ? (d / max) * 100 : 0, v: max * 100 };
}

function hsvToRgb({ h, s, v }) {
  const S = s / 100;
  const V = v / 100;
  const f = (n) => {
    const k = (n + h / 60) % 6;
    return 255 * (V - V * S * Math.max(0, Math.min(k, 4 - k, 1)));
  };
  return { r: f(5), g: f(3), b: f(1) };
}

// A grey has no hue and black no saturation either, so those are kept from where the picker was.
function hsvToward(rgb, was) {
  const next = rgbToHsv(rgb);
  if (next.v === 0) return { ...was, v: 0 };
  return next.s === 0 ? { ...next, h: was.h } : next;
}

function loadRecents() {
  try {
    const list = JSON.parse(localStorage.getItem(RECENTS_KEY) ?? "null");
    return Array.isArray(list) ? list.filter((c) => parseHex(c)) : [];
  } catch {
    return [];
  }
}

function keepRecent(hex) {
  const list = [hex, ...loadRecents().filter((c) => c !== hex)].slice(0, RECENTS_MAX);
  try { localStorage.setItem(RECENTS_KEY, JSON.stringify(list)); } catch { /* storage off: this session only */ }
  return list;
}

// Follows a press on `e.currentTarget` until release, as fractions of its width and height.
function dragOn(e, onMove) {
  e.preventDefault();
  const el = e.currentTarget;
  el.focus();
  const at = (ev) => {
    const r = el.getBoundingClientRect();
    onMove(clamp((ev.clientX - r.left) / r.width, 0, 1), clamp((ev.clientY - r.top) / r.height, 0, 1));
  };
  el.setPointerCapture(e.pointerId);
  at(e);
  el.onpointermove = at;
  el.onpointerup = el.onpointercancel = () => { el.onpointermove = null; };
}

// Arrow keys as a step on two axes: [x, y], y up; shift steps ten. Handled keys go no further,
// so the page under the picker does not move its frame as well.
function arrowStep(e) {
  const step = { ArrowRight: [1, 0], ArrowLeft: [-1, 0], ArrowUp: [0, 1], ArrowDown: [0, -1] }[e.key];
  if (!step) return null;
  e.preventDefault();
  e.stopPropagation();
  return step.map((n) => n * (e.shiftKey ? 10 : 1));
}

function ColorTrack({ label, value, max, background, onChange }) {
  return html`<div class="color-track" style=${{ background }} role="slider" tabindex="0" aria-label=${label}
      aria-valuemin="0" aria-valuemax=${max} aria-valuenow=${Math.round(value)}
      onPointerDown=${(e) => dragOn(e, (x) => onChange(x * max))}
      onKeyDown=${(e) => { const s = arrowStep(e); if (s) onChange(clamp(value + s[0] + s[1], 0, max)); }}>
    <span class="color-knob" style=${{ left: `${(value / max) * 100}%` }}></span>
  </div>`;
}

function ColorChips({ colours, onPick }) {
  return html`<div class="color-chips">
    ${colours.map((c) => html`<button type="button" key=${c} class="color-chip" style=${{ background: c }}
      title=${c} aria-label=${c} onClick=${() => onPick(c)}></button>`)}
  </div>`;
}

/**
 * @param {{
 *   value: string | null | undefined,
 *   onInput: InputHandler,
 *   label?: string,
 *   palette?: (() => string[]) | null,
 *   paletteLabel?: string,
 *   disabled?: boolean,
 *   onSample?: ((sampler: { preview: (colour: string) => void, take: (colour: string) => void, cancel: () => void } | null) => void) | null,
 * }} props
 */
export function ColorBox({ value, onInput, label = t("colour"), palette = null, paletteLabel = t("in this frame"), disabled, onSample = null }) {
  const [open, setOpen] = useState(false);
  const [hsv, setHsv] = useState(() => rgbToHsv(parseHex(value) || { r: 0, g: 0, b: 0 }));
  const [hexText, setHexText] = useState(String(value ?? ""));
  const [mode, setMode] = useState("hsv");
  const [recents, setRecents] = useState([]);
  const [colours, setColours] = useState([]);
  const [id] = useState(() => `color-pop-${++listSeq}`);
  const wrapRef = useRef(null);
  const boxRef = useRef(null);
  const popRef = useRef(null);
  const opened = useRef(value);
  const style = useAnchoredList(boxRef, popRef, open);
  const rgb = hsvToRgb(hsv);
  const hex = toHex(rgb);
  const current = String(value ?? "").toLowerCase();
  const [sampling, setSampling] = useState(false);
  // The sampler's calls come later, from the page: they read these rather than a render's values.
  const latest = useRef(/** @type {{ current: string, onInput: InputHandler, onSample: any, sampling: boolean }} */ ({}));
  latest.current = { current, onInput, onSample, sampling };

  // A colour set from outside (the picker tool, undo) moves the picker.
  useEffect(() => {
    const c = parseHex(value);
    if (!c || current === hex) return;
    setHsv((was) => hsvToward(c, was));
    setHexText(String(value));
  }, [value]);

  const set = (next) => {
    const h = { ...hsv, ...next };
    const out = toHex(hsvToRgb(h));
    setHsv(h);
    setHexText(out);
    if (out !== current) onInput(changed(out));
  };
  const take = (c) => set(hsvToward(parseHex(c), hsv));
  const typedHex = (text) => {
    setHexText(text);
    const c = parseHex(text);
    if (!c) return;
    setHsv(hsvToward(c, hsv));
    if (toHex(c) !== current) onInput(changed(toHex(c)));
  };

  // The pipette: the colour as it was when armed, put back if the pick is given up.
  const before = useRef(null);
  const stopSampling = (back, tell) => {
    setSampling(false);
    latest.current.sampling = false;
    if (back) { setHsv(back); setHexText(toHex(hsvToRgb(back))); }
    if (tell && latest.current.onSample) latest.current.onSample(null);
  };
  const arm = () => {
    if (sampling) { stopSampling(before.current, true); return; }
    if (!onSample) return;
    const back = hsv;
    before.current = hsv;
    const live = () => latest.current.sampling;
    setSampling(true);
    latest.current.sampling = true;
    onSample({
      preview: (c) => {
        const p = live() && parseHex(c);
        if (p) { setHsv((was) => hsvToward(p, was)); setHexText(toHex(p)); }
      },
      take: (c) => {
        const p = live() && parseHex(c);
        if (!p) return;
        stopSampling(null, false);
        setHsv((was) => hsvToward(p, was));
        setHexText(toHex(p));
        if (toHex(p) !== latest.current.current) latest.current.onInput(changed(toHex(p)));
        if (popRef.current) popRef.current.focus();
      },
      cancel: () => { if (live()) stopSampling(back, false); },
    });
  };
  // A press anywhere the page did not take as the pick gives it up. On the way back up, so the
  // page's own handler (which takes the pixel) has run first.
  useEffect(() => {
    if (!sampling) return undefined;
    const away = (e) => {
      if (latest.current.sampling && !(wrapRef.current && wrapRef.current.contains(e.target))) stopSampling(before.current, true);
    };
    window.addEventListener("pointerdown", away);
    return () => window.removeEventListener("pointerdown", away);
  }, [sampling]);
  useEffect(() => () => { if (latest.current.sampling && latest.current.onSample) latest.current.onSample(null); }, []);

  const show = () => {
    opened.current = current;
    setRecents(loadRecents());
    setColours(palette ? palette() : []);
    setOpen(true);
  };
  const close = (refocus) => {
    if (latest.current.sampling) stopSampling(before.current, true);
    setOpen(false);
    setHexText(hex);
    if (hex !== opened.current) keepRecent(hex);
    if (refocus && boxRef.current) boxRef.current.focus();
  };

  const grad = (from, to) => `linear-gradient(to right, ${toHex(from)}, ${toHex(to)})`;
  const rows = mode === "hsv"
    ? [
      ["H", "hue", hsv.h, 360, `linear-gradient(to right, ${HUES})`, (h) => set({ h })],
      ["S", "saturation", hsv.s, 100, grad(hsvToRgb({ ...hsv, s: 0 }), hsvToRgb({ ...hsv, s: 100 })), (s) => set({ s })],
      ["V", "value", hsv.v, 100, grad(hsvToRgb({ ...hsv, v: 0 }), hsvToRgb({ ...hsv, v: 100 })), (v) => set({ v })],
    ]
    : ["r", "g", "b"].map((k) => [
      k.toUpperCase(), { r: "red", g: "green", b: "blue" }[k], rgb[k], 255,
      grad({ ...rgb, [k]: 0 }, { ...rgb, [k]: 255 }), (n) => set(hsvToward({ ...rgb, [k]: n }, hsv)),
    ]);

  return html`<span class="color-field" ref=${wrapRef}
      onKeyDown=${(e) => {
        if (e.key !== "Escape" || !open) return;
        e.preventDefault();
        e.stopPropagation();
        if (sampling) stopSampling(before.current, true);
        else close(true);
      }}
      onFocusOut=${(e) => {
        if (open && !sampling && !(wrapRef.current && wrapRef.current.contains(e.relatedTarget))) close(false);
      }}>
    <button type="button" ref=${boxRef} class=${"color-box" + (open ? " open" : "")} style=${{ background: value }}
      disabled=${disabled} title=${value} aria-label=${`${label} ${value}`}
      aria-haspopup="dialog" aria-expanded=${open} aria-controls=${id}
      onClick=${() => (open ? close(false) : show())}></button>
    ${open && html`<div class="dd-list color-pop" ref=${popRef} id=${id} style=${style} tabindex="-1"
        role="dialog" aria-label=${label}>
      <div class="color-top">
        <div class="color-square" role="slider" tabindex="0" aria-label=${t("saturation and value")}
          aria-valuemin="0" aria-valuemax="100" aria-valuenow=${Math.round(hsv.s)}
          aria-valuetext=${t("saturation {s}, value {v}", { s: Math.round(hsv.s), v: Math.round(hsv.v) })}
          style=${{ background: `linear-gradient(to top, #000, transparent), linear-gradient(to right, #fff, ${toHex(hsvToRgb({ h: hsv.h, s: 100, v: 100 }))})` }}
          onPointerDown=${(e) => dragOn(e, (x, y) => set({ s: x * 100, v: (1 - y) * 100 }))}
          onKeyDown=${(e) => { const s = arrowStep(e); if (s) set({ s: clamp(hsv.s + s[0], 0, 100), v: clamp(hsv.v + s[1], 0, 100) }); }}>
          <span class="color-knob" style=${{ left: `${hsv.s}%`, top: `${100 - hsv.v}%` }}></span>
        </div>
        ${colours.length > 0 && html`<div class="color-side">
          <span class="color-caption">${paletteLabel}</span>
          <${ColorChips} colours=${colours} onPick=${take} />
        </div>`}
      </div>
      ${rows.map(([short, name, n, max, background, onChange]) => html`<div class="color-row" key=${short}>
        <${ColorTrack} label=${name} value=${n} max=${max} background=${background} onChange=${onChange} />
        <${NumberField} label=${short} title=${name} value=${String(Math.round(n))} min="0" max=${max} stepper=${false}
          onInput=${(e) => { const t = number(e.currentTarget.value); if (t !== null) onChange(clamp(t, 0, max)); }} />
      </div>`)}
      <div class="color-hex">
        <${TextField} label="hex" value=${hexText} onInput=${(e) => typedHex(e.currentTarget.value)} />
        ${onSample && html`<button type="button" class=${"icon-btn color-sample" + (sampling ? " on" : "")} aria-pressed=${sampling}
          title=${sampling ? t("click a pixel to take its colour · esc puts the colour back") : t("pick the colour from the frame")}
          aria-label=${t("pick from the frame")} onClick=${arm}><${IconPipette} size="md" /></button>`}
        <${Segmented} label=${t("sliders")} value=${mode} options=${[["hsv", "HSV"], ["rgb", "RGB"]]} onChange=${setMode} />
      </div>
      ${sampling && html`<span class="color-caption color-sampling">${t("picking: click a pixel · esc puts it back")}</span>`}
      ${recents.length > 0 && html`<span class="color-caption">${t("recent")}</span>
        <${ColorChips} colours=${recents} onPick=${take} />`}
    </div>`}
  </span>`;
}

// A row of tabs over one panel at a time: for a dialog whose parts are different things, where
// .fseg (two to four views of the same thing) would be the wrong shape. Left and right move
// between the tabs, as a tablist does. `tabs` is [[id, label, marked?]]; a marked tab shows a dot.
// `vertical` stands them in a column (a settings side list): up and down move, and a string in
// `tabs` is a group's head over the tabs after it.
/**
 * @param {{
 *   label: string,
 *   tabs: ReadonlyArray<[string, Children, boolean?] | string>,
 *   value: string,
 *   onChange: (id: string) => void,
 *   className?: string,
 *   vertical?: boolean,
 * }} props
 */
export function Tabs({ label, tabs, value, onChange, className = "", vertical = false }) {
  const ids = tabs.flatMap((tab) => (typeof tab === "string" ? [] : [tab[0]]));
  const move = (e, id) => {
    const on = vertical ? ["ArrowDown", "ArrowUp"] : ["ArrowRight", "ArrowLeft"];
    const step = e.key === on[0] ? 1 : e.key === on[1] ? -1 : 0;
    if (!step) return;
    e.preventDefault();
    const next = ids[(ids.indexOf(id) + step + ids.length) % ids.length];
    onChange(next);
    e.currentTarget.parentElement.querySelector(`[data-tab="${next}"]`)?.focus();
  };
  return html`<div class=${"tabstrip" + (vertical ? " vertical" : "") + (className ? " " + className : "")} role="tablist"
    aria-label=${label} aria-orientation=${vertical ? "vertical" : undefined}>
    ${tabs.map((tab) => typeof tab === "string"
      ? html`<span key=${"head:" + tab} class="tabstrip-head" role="presentation">${tab}</span>`
      : html`<button type="button" role="tab" key=${tab[0]} data-tab=${tab[0]}
      class=${"tabstrip-tab" + (tab[0] === value ? " on" : "")} aria-selected=${tab[0] === value}
      tabindex=${tab[0] === value ? 0 : -1} onClick=${() => onChange(tab[0])} onKeyDown=${(e) => move(e, tab[0])}>
      ${tab[1]}${tab[2] && html`<span class="tabstrip-dot" title=${t("unsaved changes")}></span>`}</button>`)}
  </div>`;
}
