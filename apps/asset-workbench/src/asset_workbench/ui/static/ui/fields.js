// @ts-check
"use strict";

// A number (NumberField) and a line of text (TextField).

import { html } from "../lib/html.js";
import { IconMinus, IconPlus } from "./icons.js";
import { t } from "../lib/i18n.js";
import { changed } from "./anchored_list.js";

// Typed text as a number ("1,5" too), or null when it is not one.
export const number = (text) => {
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
