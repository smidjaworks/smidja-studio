// @ts-check
"use strict";

// A number (NumberField), a line of text (TextField) and lines of text (TextArea).

import { useEffect, useRef } from "../vendor/hooks.module.js";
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

// Focus on mount, when asked. The `autofocus` attribute only works on the first page load, and
// these fields open later: in a dialog, a row that unfolds, a note clicked into.
/** @param {{ current: HTMLElement | null }} ref @param {boolean | undefined} autoFocus */
function useAutoFocus(ref, autoFocus) {
  useEffect(() => { if (autoFocus && ref.current) ref.current.focus({ preventScroll: true }); }, []);
}

// The element into the caller's ref and our own.
/** @param {{ current: any }} own @param {AnyRef | undefined} inputRef */
const both = (own, inputRef) => (/** @type {any} */ el) => {
  own.current = el;
  if (typeof inputRef === "function") inputRef(el);
  else if (inputRef) inputRef.current = el;
};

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
  const own = useRef(null);
  useAutoFocus(own, autoFocus);
  const keys = onEnter || onKeyDown
    ? (e) => {
      if (onEnter && e.key === "Enter") { e.preventDefault(); onEnter(e); return; }
      if (onKeyDown) onKeyDown(e);
    }
    : undefined;
  const input = html`<input type=${type} class=${className || undefined} value=${value} placeholder=${placeholder}
    ref=${both(own, inputRef)} aria-label=${ariaLabel || (bare ? label : undefined)} title=${bare ? title : undefined}
    disabled=${disabled} maxlength=${maxLength}
    onInput=${onInput} onKeyDown=${keys} onBlur=${onBlur} />`;
  return bare ? input : html`<label class="knob" title=${title}>${label}
    ${input}
  </label>`;
}

// Lines of text: a prompt, an instruction, a note. With `label` it is a captioned `.field` (the
// caption over the box, `hint` under it); `bare` draws the box alone, for a field the caller
// captions itself (then `label`, or `ariaLabel`, only names it). Enter is a new line; `onSubmit`
// hears ctrl+Enter (cmd+Enter on a Mac), the way a message box sends. `className` is the box's
// look where a place sizes it (`cat-notes`, `rf-edit`); anything else given (`rest`: the board
// page's combobox roles, a note's onPointerDown) goes on the element.
/**
 * @param {{
 *   label?: Children,
 *   title?: string,
 *   value: string | null | undefined,
 *   placeholder?: string,
 *   onInput?: (event: any) => void,
 *   rows?: number | string,
 *   bare?: boolean,
 *   className?: string,
 *   hint?: Children,
 *   onSubmit?: (event: KeyboardEvent) => void,
 *   onKeyDown?: (event: KeyboardEvent) => void,
 *   onBlur?: (event: FocusEvent) => void,
 *   onFocus?: (event: FocusEvent) => void,
 *   inputRef?: AnyRef,
 *   disabled?: boolean,
 *   maxLength?: number,
 *   ariaLabel?: string,
 *   autoFocus?: boolean,
 *   spellcheck?: boolean,
 * } & Record<string, any>} props
 */
export function TextArea({
  label, title, value, placeholder, onInput, rows, bare = false, className = "", hint,
  onSubmit, onKeyDown, onBlur, onFocus, inputRef, disabled, maxLength, ariaLabel, autoFocus, spellcheck, ...rest
}) {
  const own = useRef(null);
  useAutoFocus(own, autoFocus);
  const keys = onSubmit || onKeyDown
    ? (e) => {
      if (onSubmit && e.key === "Enter" && (e.ctrlKey || e.metaKey)) { e.preventDefault(); onSubmit(e); return; }
      if (onKeyDown) onKeyDown(e);
    }
    : undefined;
  // spellcheck is set only when asked: an undefined one would turn the browser's off.
  const box = html`<textarea class=${className || undefined} rows=${rows} value=${value} placeholder=${placeholder}
    ref=${both(own, inputRef)} aria-label=${ariaLabel || (bare ? label : undefined)} title=${bare ? title : undefined}
    disabled=${disabled} maxlength=${maxLength} ...${spellcheck === undefined ? {} : { spellcheck }}
    onInput=${onInput} onKeyDown=${keys} onBlur=${onBlur} onFocus=${onFocus} ...${rest}></textarea>`;
  return bare ? box : html`<label class="field" title=${title}><span>${label}</span>
    ${box}
    ${hint && html`<span class="hint">${hint}</span>`}
  </label>`;
}
