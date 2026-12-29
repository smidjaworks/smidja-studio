// A number (NumberField), a line of text (TextField), lines of text (TextArea), a caption over a
// control that has none of its own (Captioned), and a name that is renamed where it stands
// (InlineName, in ui/inline_name.tsx, imported through here).

import type { ComponentChildren, ComponentType, JSX, Ref, RefObject, TargetedEvent } from "preact";
import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { IconMinus, IconPlus } from "./icons.js";
import type { IconProps } from "./icons.js";
import { t } from "../lib/i18n.js";
import { classes } from "../lib/format.js";
import { changed, nextId } from "./anchored_list.js";

export { InlineName } from "./inline_name.js";

// Typed text as a number ("1,5" and "−20" with a true minus too), or null when it is not one.
export const number = (text: unknown): number | null => {
  const typed = String(text ?? "").trim().replace(",", ".").replace("\u2212", "-");
  return typed !== "" && !Number.isNaN(Number(typed)) ? Number(typed) : null;
};

// The limits a NumberField keeps to, and a value put inside them at the step's decimals.
function numberLimits(min: number | string | undefined, max: number | string | undefined, step: number | string | undefined) {
  const low = min === undefined || min === "" ? -Infinity : Number(min);
  const high = max === undefined || max === "" ? Infinity : Number(max);
  const by = Number(step) || 1;
  const places = by < 1 ? String(by).split(".")[1].length : 0;
  const fit = (value: number) => Number(Math.min(high, Math.max(low, value)).toFixed(places));
  const range = Number.isFinite(low) && Number.isFinite(high) ? t("{lo} to {hi}", { lo: low, hi: high })
    : Number.isFinite(low) ? t("{lo} or more", { lo: low }) : Number.isFinite(high) ? t("{hi} or less", { hi: high }) : "";
  return { low, high, by, fit, range };
}

type StepButtonProps = { label: string; disabled: boolean; onClick: () => void; children: ComponentChildren };

// A − or + beside the number; it never takes the focus from the field.
function StepButton({ label, disabled, onClick, children }: StepButtonProps): JSX.Element {
  return (
    <button type="button" class="num-btn" tabindex={-1} aria-label={label} disabled={disabled}
      onMouseDown={(event) => event.preventDefault()} onClick={onClick}>
      {children}
    </button>
  );
}

type FieldAction = { label: string; icon: ComponentType<IconProps>; onClick: () => void; disabled?: boolean };

type NumberFieldProps = {
  label?: Children;
  title?: string;
  value: string | number | null | undefined;
  min?: number | string;
  max?: number | string;
  step?: number | string;
  unit?: Children;
  placeholder?: string;
  onInput: InputHandler;
  onStep?: InputHandler;
  from?: number;
  stepper?: boolean;
  disabled?: boolean;
  action?: FieldAction | null;
  hideLabel?: boolean;
  size?: "sm" | "md";
  help?: Children;
};

// A number box with - / + steppers. Typed text is passed up as typed; it is
// clamped to min/max, and rounded to the step's decimals, when the field loses
// focus. Out-of-range text shows the limit instead of silently changing. `hideLabel` keeps the
// label for the reader only, where the row's own word captions it. `size` is SelectBox's; `help`
// stands after the caption, as Select's does. A number that may be left out says in `placeholder`
// what it is then, and `from` is where the first step of the empty field starts. `onStep` hears a
// step apart from typing, for a field that keeps what is typed only once it is left.
export function NumberField({
  label, title, value, min, max, step, unit, placeholder, onInput, onStep = onInput, from, stepper = true, disabled, action, hideLabel = false, size = "md", help,
}: NumberFieldProps): JSX.Element {
  const { low, high, by, fit, range } = numberLimits(min, max, step);
  const text = String(value ?? "");
  const typed = number(text);
  const isBad = text.trim() !== "" && (typed === null || typed < low || typed > high);
  const [errId] = useState(() => nextId("num-err"));
  const nudge = (direction: number, isBig: boolean) =>
    onStep(changed(String(fit((typed ?? from ?? (Number.isFinite(low) ? low : 0)) + direction * by * (isBig ? 10 : 1)))));
  const handleBlur = () => {
    if (typed === null) return;
    const fitted = String(fit(typed));
    if (fitted !== text) onInput(changed(fitted));
  };
  const handleKeyDown = (event: KeyboardEvent) => {
    if (!stepper || (event.key !== "ArrowUp" && event.key !== "ArrowDown")) return;
    event.preventDefault();
    nudge(event.key === "ArrowUp" ? 1 : -1, event.shiftKey);
  };
  return (
    <div class="knob" title={title || (range ? t("{range}, step {by}", { range, by }) : "")}>
      <span class={classes("knob-label", hideLabel && "sr-only")}>{label}{help}</span>
      <div class="dd">
        <div class={"dd-box num" + (size === "sm" ? " small" : "") + (isBad ? " err" : "") + (disabled ? " off" : "")}>
          {stepper && <StepButton label={t("decrease")} disabled={disabled || (typed !== null && typed <= low)} onClick={() => nudge(-1, false)}><IconMinus size="sm" /></StepButton>}
          <input type="text" inputmode="decimal" class={"num-input" + (stepper ? "" : " left")}
            value={text} placeholder={placeholder} aria-label={label as string} aria-invalid={isBad}
            aria-describedby={isBad ? errId : undefined} disabled={disabled}
            onInput={(event) => onInput(changed(event.currentTarget.value))} onBlur={handleBlur} onKeyDown={handleKeyDown} />
          {unit && <span class="num-unit">{unit}</span>}
          {stepper && <StepButton label={t("increase")} disabled={disabled || (typed !== null && typed >= high)} onClick={() => nudge(1, false)}><IconPlus size="sm" /></StepButton>}
          {action && (
            <button type="button" class="num-btn" title={action.label} aria-label={action.label}
              disabled={action.disabled} onClick={action.onClick}><action.icon size="md" /></button>
          )}
        </div>
        {isBad && <span class="dd-err" id={errId}>{typed === null ? t("enter a number") : t("must be {range}", { range })}</span>}
      </div>
    </div>
  );
}

// Focus on mount, when asked. The `autofocus` attribute only works on the first page load, and
// these fields open later: in a dialog, a row that unfolds, a note clicked into.
function useAutoFocus(ref: RefObject<HTMLElement | null>, autoFocus: boolean | undefined): void {
  useEffect(() => { if (autoFocus && ref.current) ref.current.focus({ preventScroll: true }); }, []);
}

// The element into the caller's ref and our own.
const both = <T,>(own: RefObject<T | null>, inputRef: Ref<T> | undefined) => (element: T | null) => {
  own.current = element;
  if (typeof inputRef === "function") inputRef(element);
  else if (inputRef) inputRef.current = element;
};

// Keys with one of them taken first: `isTaken(event)` picks it out and `onTaken` hears it alone;
// every other key goes to `onKeyDown`. Undefined when neither is given, as the element expects.
function keysWith(
  isTaken: (event: KeyboardEvent) => boolean,
  onTaken: ((event: KeyboardEvent) => void) | undefined,
  onKeyDown: ((event: KeyboardEvent) => void) | undefined,
) {
  if (!onTaken && !onKeyDown) return undefined;
  return (event: KeyboardEvent) => {
    if (onTaken && isTaken(event)) { event.preventDefault(); onTaken(event); return; }
    if (onKeyDown) onKeyDown(event);
  };
}

type TextFieldProps = {
  label?: Children;
  title?: string;
  value: string | number | null | undefined;
  placeholder?: string;
  onInput?: (event: TargetedEvent<HTMLInputElement>) => void;
  type?: "text" | "search" | "password";
  bare?: boolean;
  className?: string;
  onEnter?: (event: KeyboardEvent) => void;
  onKeyDown?: (event: KeyboardEvent) => void;
  onBlur?: (event: FocusEvent) => void;
  onFocus?: (event: FocusEvent) => void;
  inputRef?: Ref<HTMLInputElement>;
  disabled?: boolean;
  maxLength?: number;
  ariaLabel?: string;
  autoFocus?: boolean;
};

// A line of text. With `label` it is a captioned `.knob` row; `bare` draws the input alone, for a
// field the caller captions itself (then `label`, or `ariaLabel`, only names it). `type` is "text",
// "search" or "password"; `onEnter` hears Enter and takes it; `className` is the input's look
// ("select text" by default; `plib-search`, `fbar-search`, "" for a field's own).
export function TextField({
  label, title, value, placeholder, onInput, type = "text", bare = false, className = "select text",
  onEnter, onKeyDown, onBlur, onFocus, inputRef, disabled, maxLength, ariaLabel, autoFocus,
}: TextFieldProps): JSX.Element {
  const own = useRef<HTMLInputElement | null>(null);
  useAutoFocus(own, autoFocus);
  const input = (
    <input type={type as "text" /* the three take the same attributes here: no role, no list */} class={className || undefined} value={value as string} placeholder={placeholder}
      ref={both(own, inputRef)} aria-label={ariaLabel || (bare ? (label as string) : undefined)} title={bare ? title : undefined}
      disabled={disabled} maxlength={maxLength}
      onInput={onInput} onKeyDown={keysWith((event) => event.key === "Enter", onEnter, onKeyDown)} onBlur={onBlur} onFocus={onFocus} />
  );
  return bare ? input : <label class="knob" title={title}>{label}{input}</label>;
}

// Lines of text: a prompt, an instruction, a note. With `label` it is a captioned `.field` (the
// caption over the box, `hint` under it); `bare` draws the box alone, for a field the caller
// captions itself (then `label`, or `ariaLabel`, only names it). Enter is a new line; `onSubmit`
// hears ctrl+Enter (cmd+Enter on a Mac), the way a message box sends; with `sendsOnEnter` (a line
// to a model: the board's chat, the planner) Enter sends and shift+Enter is the new line, and a
// key that finishes an input method's word is left to it. `className` is the box's
// look where a place sizes it (`notes-box`, `rf-edit`); anything else given (`rest`: the board
// page's combobox roles, a note's onPointerDown) goes on the element, so it is loosely typed.
type TextAreaProps = {
  label?: Children;
  title?: string;
  value: string | null | undefined;
  placeholder?: string;
  onInput?: (event: TargetedEvent<HTMLTextAreaElement>) => void;
  rows?: number | string;
  bare?: boolean;
  className?: string;
  hint?: Children;
  onSubmit?: (event: KeyboardEvent) => void;
  sendsOnEnter?: boolean;
  onKeyDown?: (event: KeyboardEvent) => void;
  onBlur?: (event: FocusEvent) => void;
  onFocus?: (event: FocusEvent) => void;
  inputRef?: Ref<HTMLTextAreaElement>;
  disabled?: boolean;
  maxLength?: number;
  ariaLabel?: string;
  autoFocus?: boolean;
  spellcheck?: boolean;
} & Record<string, any>;

export function TextArea({
  label, title, value, placeholder, onInput, rows, bare = false, className = "", hint,
  onSubmit, sendsOnEnter = false, onKeyDown, onBlur, onFocus, inputRef, disabled, maxLength, ariaLabel, autoFocus, spellcheck, ...rest
}: TextAreaProps): JSX.Element {
  const own = useRef<HTMLTextAreaElement | null>(null);
  useAutoFocus(own, autoFocus);
  const isSubmit = sendsOnEnter
    ? (event: KeyboardEvent) => event.key === "Enter" && !event.shiftKey && !event.isComposing
    : (event: KeyboardEvent) => event.key === "Enter" && (event.ctrlKey || event.metaKey);
  // spellcheck is set only when asked: an undefined one would turn the browser's off.
  const box = (
    <textarea class={className || undefined} rows={rows as number} value={value as string} placeholder={placeholder}
      ref={both(own, inputRef)} aria-label={ariaLabel || (bare ? (label as string) : undefined)} title={bare ? title : undefined}
      disabled={disabled} maxlength={maxLength} {...(spellcheck === undefined ? {} : { spellcheck })}
      onInput={onInput} onKeyDown={keysWith(isSubmit, onSubmit, onKeyDown)} onBlur={onBlur} onFocus={onFocus} {...rest}></textarea>
  );
  return bare ? box : (
    <label class="field" title={title}><span>{label}</span>
      {box}
      {hint && <span class="hint">{hint}</span>}
    </label>
  );
}

// A caption over what it names, in label.field's look (12px, secondary, 4px over it; dialog
// captions canvas 2026-11-17, D1), over a control with no caption of its own: a SelectBox, a
// TextField drawn bare, a Segmented, an AnchorGrid. The control keeps its own `label` as its name.
// A control whose `label` draws above it (TextArea) takes its caption through that instead; a
// group's head in a dialog (the pictures that go in) is a `.field-cap` of its own.
type CaptionedProps = { label: Children; className?: string; children: ComponentChildren };

export function Captioned({ label, className = "", children }: CaptionedProps): JSX.Element {
  return (
    <div class={classes("field-col", className)}>
      <span class="field-cap">{label}</span>
      {children}
    </div>
  );
}

// A knob row's caption beside its control, as `Select` draws it (12px, secondary, 8px from it), for
// a control in a stage's or a panel's knob row that has no captioned form of its own: a Segmented,
// a SelectBox with a placeholder, a fixed value. A dialog's field is `Captioned`, never this.
// `as="label"` when it holds one input; `className` adds to `.knob`.
type KnobProps = { label: Children; title?: string; className?: string; as?: "div" | "label"; children?: ComponentChildren };

export function Knob({ label, title, className = "", as: Tag = "div", children }: KnobProps): JSX.Element {
  return (
    <Tag class={classes("knob", className)} title={title}>
      <span class="knob-label">{label}</span>
      {children}
    </Tag>
  );
}
