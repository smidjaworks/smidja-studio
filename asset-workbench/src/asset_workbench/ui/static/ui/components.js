"use strict";

// The pieces the stages are built from, as preact components: the inline
// "knob" row (Switch, Select, Combo, NumberField, TextField) that the prompts and
// generate forms use, matching sprite-workbench's shared vocabulary. Kept
// deliberately small -- add a widget here when a second stage needs it, not
// before.

import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { IconCheck, IconChevronDown, IconMinus, IconPlus } from "./icons.js";

export function Switch({ label, title, checked, onChange }) {
  return html`<label class="switch" title=${title}>
    <input type="checkbox" checked=${checked} onChange=${onChange} />
    <span class="track"><span class="thumb"></span></span>
    <span class="switch-label">${label}</span>
  </label>`;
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
  ["qwen", "qwen", "short image prompts"],
  ["h3", "h3", "video + audio documents"],
];

const changed = (value) => ({ currentTarget: { value }, target: { value } });

// An option is "a", ["a", "Label", "description"], or { value, label, desc }.
function normalize(options) {
  return (options || []).map((o) =>
    Array.isArray(o)
      ? { value: String(o[0]), label: o[1] ?? String(o[0]), desc: o[2] || "" }
      : typeof o === "object" && o !== null
      ? { value: String(o.value), label: o.label ?? String(o.value), desc: o.desc || "" }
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

function Options({ listRef, rows, hi, isOn, onPick, onHover, hit }) {
  return html`<div class="dd-list" role="listbox" ref=${listRef}>
    ${rows.map((row, i) => {
      const at = hit ? row.label.toLowerCase().indexOf(hit) : -1;
      return html`<div key=${row.value}
        class=${"dd-opt" + (i === hi ? " dd-hi" : "") + (isOn(row) ? " on" : "")}
        role="option" aria-selected=${isOn(row)}
        onMouseMove=${() => i !== hi && onHover(i)}
        onMouseDown=${(e) => { e.preventDefault(); onPick(row); }}>
        <span class="dd-label">${at >= 0
          ? html`${row.label.slice(0, at)}<b>${row.label.slice(at, at + hit.length)}</b>${row.label.slice(at + hit.length)}`
          : row.label}</span>
        ${row.desc && html`<span class="dd-desc">${row.desc}</span>`}
        ${isOn(row) && html`<span class="dd-check"><${IconCheck} size=${13} /></span>`}
      </div>`;
    })}
  </div>`;
}

// The bare select, for forms that lay out their own label (the settings dialog).
export function SelectBox({ value, options, onChange, label, disabled }) {
  const rows = normalize(options);
  const [open, setOpen] = useState(false);
  const [hi, setHi] = useState(0);
  const listRef = useRef(null);
  const typed = useRef({ text: "", at: 0 });
  useScrollToHighlight(listRef, open, hi);

  const current = rows.findIndex((r) => r.value === String(value));
  const show = () => { setHi(Math.max(0, current)); setOpen(true); };
  const pick = (row) => { onChange(changed(row.value)); setOpen(false); };

  const keys = (e) => {
    if (disabled) return;
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault();
      if (!open) return show();
      setHi((h) => (h + (e.key === "ArrowDown" ? 1 : -1) + rows.length) % rows.length);
    } else if (e.key === "Home" || e.key === "End") {
      if (open) { e.preventDefault(); setHi(e.key === "Home" ? 0 : rows.length - 1); }
    } else if ((e.key === "Enter" || e.key === " ") && open) {
      e.preventDefault();
      if (rows[hi]) pick(rows[hi]);
    } else if (e.key === "Escape" && open) {
      e.preventDefault();
      setOpen(false);
    } else if (e.key.length === 1 && !e.ctrlKey && !e.metaKey && e.key !== " ") {
      // Typing jumps to the next row starting with what was typed, like a native select.
      const now = Date.now();
      const t = typed.current;
      t.text = now - t.at < 700 ? t.text + e.key.toLowerCase() : e.key.toLowerCase();
      t.at = now;
      const found = rows.findIndex((r) => r.label.toLowerCase().startsWith(t.text));
      if (found >= 0) { setHi(found); if (!open) onChange(changed(rows[found].value)); }
    }
  };

  return html`<div class="dd">
    <button type="button" class=${"dd-box" + (open ? " open" : "")} disabled=${disabled}
      aria-haspopup="listbox" aria-expanded=${open} aria-label=${label}
      onClick=${() => (open ? setOpen(false) : show())}
      onKeyDown=${keys} onBlur=${() => setOpen(false)}>
      <span class="dd-value">${current >= 0 ? rows[current].label : String(value ?? "")}</span>
      <span class=${"dd-chev" + (open ? " up" : "")}><${IconChevronDown} size=${14} /></span>
    </button>
    ${open && rows.length > 0 &&
    html`<${Options} listRef=${listRef} rows=${rows} hi=${hi} onPick=${pick} onHover=${setHi}
      isOn=${(r) => r.value === String(value)} />`}
  </div>`;
}

export function Select({ label, title, value, options, onChange, disabled }) {
  return html`<div class="knob" title=${title}>
    <span class="knob-label">${label}</span>
    <${SelectBox} value=${value} options=${options} onChange=${onChange}
      label=${label} disabled=${disabled} />
  </div>`;
}

// A text field with a list of suggestions. What is typed is the value, so a name
// that isn't on the list is accepted as it stands and tagged "custom".
export function ComboBox({ value, options, onInput, placeholder, label }) {
  const rows = normalize(options);
  const text = String(value ?? "");
  const [open, setOpen] = useState(false);
  const [hi, setHi] = useState(-1);
  // Opened by the chevron (or arrow key) lists everything; typing narrows it.
  const [all, setAll] = useState(false);
  const listRef = useRef(null);
  useScrollToHighlight(listRef, open, hi);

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
      setOpen(false);
    }
  };

  return html`<div class="dd">
    <div class=${"dd-box combo" + (open ? " open" : "")}>
      <input type="text" class="dd-input" value=${text} placeholder=${placeholder}
        role="combobox" aria-expanded=${open} aria-label=${label}
        onInput=${(e) => { onInput(changed(e.currentTarget.value)); setAll(false); setHi(-1); setOpen(rows.length > 0); }}
        onKeyDown=${keys} onBlur=${() => { setOpen(false); setAll(false); }} />
      ${text && !known && !open && rows.length > 0 && html`<span class="dd-tag">custom</span>`}
      ${rows.length > 0 &&
      html`<button type="button" class=${"dd-chev split" + (open ? " up" : "")} tabindex="-1"
        aria-label="show options"
        onMouseDown=${(e) => { e.preventDefault(); setAll(true); setHi(-1); setOpen(!open); }}>
        <${IconChevronDown} size=${14} /></button>`}
    </div>
    ${open && shown.length > 0 &&
    html`<${Options} listRef=${listRef} rows=${shown} hi=${hi} onPick=${pick} onHover=${setHi}
      hit=${needle} isOn=${(r) => r.value === text} />`}
  </div>`;
}

export function Combo({ label, title, value, options, onInput, placeholder }) {
  return html`<div class="knob" title=${title}>
    <span class="knob-label">${label}</span>
    <${ComboBox} value=${value} options=${options} onInput=${onInput}
      placeholder=${placeholder} label=${label} />
  </div>`;
}

const number = (text) => {
  const t = String(text ?? "").trim().replace(",", ".");
  return t !== "" && !Number.isNaN(Number(t)) ? Number(t) : null;
};

// A number box with - / + steppers. Typed text is passed up as typed; it is
// clamped to min/max, and rounded to the step's decimals, when the field loses
// focus. Out-of-range text shows the limit instead of silently changing.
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
  const range = Number.isFinite(lo) && Number.isFinite(hi) ? `${lo} to ${hi}`
    : Number.isFinite(lo) ? `${lo} or more` : Number.isFinite(hi) ? `${hi} or less` : "";
  const nudge = (dir, big) =>
    onInput(changed(String(fix((n ?? (Number.isFinite(lo) ? lo : 0)) + dir * by * (big ? 10 : 1)))));

  return html`<div class="knob" title=${title || (range ? `${range}, step ${by}` : "")}>
    <span class="knob-label">${label}</span>
    <div class="dd">
      <div class=${"dd-box num" + (bad ? " err" : "")} aria-disabled=${disabled}
        style=${disabled ? "opacity:.5;pointer-events:none" : ""}>
        ${stepper && html`<button type="button" class="num-btn" tabindex="-1" aria-label="decrease"
          disabled=${n !== null && n <= lo}
          onMouseDown=${(e) => e.preventDefault()} onClick=${() => nudge(-1, false)}>
          <${IconMinus} size=${12} /></button>`}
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
          <${IconPlus} size=${12} /></button>`}
        ${action && html`<button type="button" class="num-btn" title=${action.label} aria-label=${action.label}
          disabled=${action.disabled} onClick=${action.onClick}><${action.icon} size=${14} /></button>`}
      </div>
      ${bad && html`<span class="dd-err">${n === null ? "enter a number" : `must be ${range}`}</span>`}
    </div>
  </div>`;
}

export function TextField({ label, title, value, placeholder, onInput }) {
  return html`<label class="knob" title=${title}>${label}
    <input type="text" class="select text" value=${value}
           placeholder=${placeholder} onInput=${onInput} />
  </label>`;
}
