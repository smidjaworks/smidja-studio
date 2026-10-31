// @ts-check
"use strict";

// One value from a list: SelectBox (bare) and Select (in a .knob row with its caption), and free
// text with suggestions: ComboBox and Combo. Placed and keyed as anchored_list.js says.

import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { IconChevronDown } from "./icons.js";
import { t, tx } from "../lib/i18n.js";
import {
  Options, SEARCH_AFTER, changed, matches, nextId, normalize, useAnchoredList, useScrollToHighlight,
} from "./anchored_list.js";

// The bare select, for forms that lay out their own label (the settings dialog). An option
// may carry a second line (`detail`), words it is found by (`search`), a `group` it is headed
// under (rows of a group follow each other) and `action` for a last row that does rather than chooses. A long list opens
// with a search field (`searchable` forces it either way). `variant="chip"` draws the box as
// a filter-bar chip, lit when a value other than "" is chosen; `placeholder` names "".
// `multiple` takes and answers an array of values: a pick ticks or unticks its row and the list
// stays open, the row whose value is "" (when there is one) clears them all, and the box reads
// the one chosen, or the first and how many more.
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
 *   multiple?: boolean,
 * }} props
 */
export function SelectBox({
  value, options, onChange, label, disabled, searchable, variant = "box", placeholder = "", className = "", multiple = false,
}) {
  const rows = normalize(options);
  const [open, setOpen] = useState(false);
  const [hi, setHi] = useState(0);
  const [query, setQuery] = useState("");
  const [id] = useState(() => nextId("dd-list"));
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

  const values = multiple ? (Array.isArray(value) ? value : []).map(String) : [];
  const isOn = (row) => (multiple ? (row.value === "" ? values.length === 0 : values.includes(row.value)) : row.value === String(value));
  const current = multiple ? -1 : rows.findIndex((r) => r.value === String(value));
  const show = (start = "") => {
    setQuery(start);
    const from = start ? rows.filter((r) => matches(r, start.toLowerCase())) : rows;
    setHi(Math.max(0, start ? 0 : from.findIndex(isOn)));
    setOpen(true);
  };
  const close = (refocus) => {
    setOpen(false);
    setQuery("");
    if (refocus && boxRef.current) boxRef.current.focus();
  };
  const pick = (row) => {
    if (!multiple) { onChange(changed(row.value)); close(true); return; }
    // Several values: a row ticks or unticks, the "" row clears; the list stays open for more.
    onChange(changed(row.value === "" ? [] : values.includes(row.value) ? values.filter((v) => v !== row.value) : [...values, row.value]));
  };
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
      if (multiple) return; // typing never ticks a row by itself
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
  const chosen = rows.filter((r) => r.value !== "" && values.includes(r.value));
  const text = multiple
    ? chosen.length === 0 ? placeholder
      : chosen.length === 1 ? chosen[0].label : tx("{first} +{n}", { first: chosen[0].label, n: chosen.length - 1 })
    : current >= 0 ? rows[current].label : String(value ?? "") || placeholder;
  const lit = multiple ? values.length > 0 : !!value;
  const search = withSearch && html`<input ref=${searchRef} type="text" class="dd-search" value=${query}
    placeholder=${t("search")} aria-label=${t("search {what}", { what: label || t("options") })} aria-controls=${id}
    onInput=${(e) => { setQuery(e.currentTarget.value); setHi(0); }} />`;

  // Focus leaving the whole control (a click elsewhere, Tab) closes the list; the list itself
  // takes focus when its scrollbar is used, so that does not.
  return html`<div class=${"dd" + (chip ? " dd-chip" : "") + (className ? " " + className : "")} ref=${wrapRef}
      onKeyDown=${keys}
      onFocusOut=${(e) => { if (open && !(wrapRef.current && wrapRef.current.contains(e.relatedTarget))) close(false); }}>
    <button type="button" ref=${boxRef} disabled=${disabled} role="combobox"
      class=${chip ? "fchip dd-chipbox" + (lit ? " on" : "") + (open ? " open" : "") : "dd-box" + (open ? " open" : "")}
      aria-haspopup="listbox" aria-expanded=${open} aria-controls=${id} aria-label=${label} data-value=${multiple ? values.join(",") : String(value ?? "")}
      onClick=${() => (open ? close(false) : show())}>
      <span class="dd-value">${text}</span>
      <span class=${"dd-chev" + (open ? " up" : "")}><${IconChevronDown} size=${chip ? "sm" : "md"} /></span>
    </button>
    ${open && rows.length > 0 &&
    html`<${Options} listRef=${listRef} id=${id} style=${style} rows=${shown} hi=${hi} onPick=${pick} onHover=${setHi}
      hit=${needle} search=${search} empty=${t("nothing matches “{query}”", { query: query.trim() })}
      isOn=${isOn} multiple=${multiple} />`}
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
  const [id] = useState(() => nextId("dd-list"));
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
