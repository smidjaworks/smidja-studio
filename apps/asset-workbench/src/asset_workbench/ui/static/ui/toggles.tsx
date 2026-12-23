// The on/off and one-of-a-few controls: Switch (a setting), Check (a row in a list) and
// Segmented (two to four views of the same thing).

import type { JSX } from "preact";
import { classes } from "../lib/format.js";
import { IconLock } from "./icons.js";

// Whether the Switch or Check an onChange came from is now on: their input is a check box, the
// event's currentTarget.
export const checkedOf = (event: Event): boolean => (event.currentTarget as HTMLInputElement).checked;

// An option's or a tab's words with how many it holds after them, in figures.
export const counted = (words: Children, n: number | string): JSX.Element => <>{words} <span class="mono">{n}</span></>;

// `ariaLabel` names a switch that has no caption of its own (one in a table row). `disabled`
// cannot be turned (its track dimmed); `locked` is disabled for good, with a lock before its
// label ("always on": a feature that cannot be turned off, settings › features).
type SwitchProps = {
  label?: Children;
  title?: string;
  checked: boolean;
  onChange?: (event: Event) => void;
  ariaLabel?: string;
  disabled?: boolean;
  locked?: boolean;
};

export function Switch({
  label, title, checked, onChange, ariaLabel, disabled = false, locked = false,
}: SwitchProps): JSX.Element {
  const isDisabled = disabled || locked;
  return (
    <label class={"switch" + (isDisabled ? " disabled" : "") + (locked ? " locked" : "")} title={title}>
      <input type="checkbox" checked={checked} disabled={isDisabled} aria-label={ariaLabel} onChange={onChange} />
      <span class="track"><span class="thumb"></span></span>
      <span class="switch-label">{locked && <IconLock size="xs" />}{label}</span>
    </label>
  );
}

// A plain tick box, for choosing rows in a list (a Switch is for a setting that is on or off).
// It stays a visible native input, so it is found and ticked like one. `help` (a HelpTip) is
// drawn after the label, outside it, so pressing the "?" never ticks the box.
type CheckProps = {
  label?: Children;
  title?: string;
  checked: boolean;
  onChange: (event: Event) => void;
  ariaLabel?: string;
  disabled?: boolean;
  help?: Children;
};

export function Check({ label, title, checked, onChange, ariaLabel, disabled = false, help }: CheckProps): JSX.Element {
  const box = (
    <label class="check-row" title={title}>
      <input type="checkbox" checked={checked} disabled={disabled} aria-label={ariaLabel} onChange={onChange} />
      {label && <span>{label}</span>}
    </label>
  );
  return help ? <span class="check-help">{box}{help}</span> : box;
}

// Two to four views of the same thing, one on at a time: the `.fseg` group. `options` are
// [value, label] pairs, or {value, label, disabled, title, name, className} when an option needs
// more; a label may be a node (a count beside the words). An option that is not a string is
// named by its `title`, or by `name`. `wrap` draws the option's button inside something, a
// HoverTip (ui/hover_tip.tsx) whose card says what the option does and why it is off; a wrapped
// option that is disabled is `aria-disabled` rather than `disabled`, so it is still hovered and
// focused for its card, and pressing it does nothing. `onChange(value)` gets the option's own
// value, so numbers stay numbers. `label` is the group's accessible name.
type SegmentOption = Exclude<Segment, readonly unknown[]>;

type SegmentButtonProps = { option: SegmentOption; on: boolean; disabled: boolean; onChoose: () => void };

// One option's button, its `wrap` around it when it has one.
function SegmentButton({ option, on, disabled, onChoose }: SegmentButtonProps): JSX.Element {
  const isOff = !!option.disabled;
  const isSoftOff = isOff && !!option.wrap && !disabled;
  const button = (
    <button type="button" class={(on ? "on " : "") + (option.className || "")}
      aria-pressed={on} disabled={disabled || (isOff && !isSoftOff)} aria-disabled={isSoftOff || undefined} title={option.title}
      aria-label={option.name ?? (typeof option.label === "string" ? undefined : option.title)}
      onClick={isSoftOff ? undefined : onChoose}>{option.label}</button>
  );
  return option.wrap ? option.wrap(button) : button;
}

type SegmentedProps<T> = {
  label: string;
  value: T | null | undefined;
  options: ReadonlyArray<Segment>;
  onChange: (value: T) => void;
  wide?: boolean;
  className?: string;
  disabled?: boolean;
};

export function Segmented<T>({
  label, value, options, onChange, wide = false, className = "", disabled = false,
}: SegmentedProps<T>): JSX.Element {
  return (
    <div class={classes("fseg", wide && "wide", className)} role="group" aria-label={label}>
      {options.map((o) => {
        const option: SegmentOption = Array.isArray(o) ? { value: o[0], label: o[1] } : o;
        return <SegmentButton key={String(option.value)} option={option} on={option.value === value} disabled={disabled}
          onChoose={() => onChange(option.value)} />;
      })}
    </div>
  );
}
