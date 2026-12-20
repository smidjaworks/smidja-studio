// The filter chip (`.fchip`): the small round button of filters, saved searches and choice rows.
//
// `Chip` is one. With `on` it is a toggle (aria-pressed); without, an action. `role` "radio" or
// "tab" makes it one of a ChipGroup's choices instead (aria-checked / aria-selected). `count` is
// drawn after the label in mono; `onRemove` makes it a chip that stands for something set, with
// a clear button in it, instead of a button of its own. `expanded` is for a chip that opens
// something beneath it.
//
// `ChipGroup` is a row of them over `options` (`[value, label, count?]` or `{value, label, count,
// title, disabled, className}`): `value` an array chooses several (toggles), one value chooses
// one (`kind` "radio", or "tab" when each shows a different panel).

import { toggledIn } from "../lib/collections.js";
import { classes } from "../lib/format.js";
import type { ComponentChildren, JSX } from "preact";
import { IconCheck, IconX } from "./icons.js";
import { t } from "../lib/i18n.js";

type ChipRole = "radio" | "tab" | null;

type ChipProps = {
  on?: boolean;
  onClick?: (event: MouseEvent) => void;
  onRemove?: (() => void) | null;
  removeLabel?: string;
  role?: ChipRole;
  count?: ComponentChildren | false;
  title?: string;
  disabled?: boolean;
  expanded?: boolean;
  className?: string;
  label?: string;
  children?: ComponentChildren;
};

// How a chip says it is on: checked as a radio, selected as a tab, pressed as a toggle.
function chipState(role: ChipRole | undefined, on: boolean | undefined): Record<string, boolean> {
  if (role === "radio") return { "aria-checked": !!on };
  if (role === "tab") return { "aria-selected": !!on };
  return on === undefined ? {} : { "aria-pressed": !!on };
}

export function Chip({ on, onClick, onRemove, removeLabel, role, count, title, disabled, expanded, className = "", label, children }: ChipProps): JSX.Element {
  const chipClass = classes("fchip", on && "on", className);
  const body = <>{children}{count != null && count !== false && <> <span class="mono">{count}</span></>}</>;
  if (onRemove) {
    return (
      <span class={chipClass}>{body}
        <button type="button" aria-label={removeLabel || t("clear {what}", { what: label || "" })} onClick={onRemove}><IconX size="xs" /></button></span>
    );
  }
  return (
    <button type="button" class={chipClass} role={role ?? undefined} title={title} aria-label={label} disabled={disabled}
      aria-expanded={expanded} onClick={onClick} {...chipState(role, on)}>{body}</button>
  );
}

type ChipOption<T> = { value: T; label: ComponentChildren; count?: ComponentChildren; title?: string; disabled?: boolean; className?: string };

type ChipChoice<T> = ChipOption<T> | [T, ComponentChildren, ComponentChildren?];

const optionOf = <T,>(option: ChipChoice<T>): ChipOption<T> =>
  Array.isArray(option) ? { value: option[0], label: option[1], count: option[2] } : option;

// `V` is what is chosen: one option's value, or a list of them (several ticked); none chosen
// yet is null.
type OneOf<V> = V extends ReadonlyArray<infer E> ? E : V;
type ChipGroupProps<V> = {
  value: V | null | undefined;
  onChange: (value: V) => void;
  label: string;
  options: ReadonlyArray<ChipChoice<NoInfer<OneOf<V>>>>;
  kind?: "radio" | "tab";
  className?: string;
  chipClass?: string;
  disabled?: boolean;
};

export function ChipGroup<V>({ label, options, value, onChange, kind = "radio", className = "", chipClass = "", disabled }: ChipGroupProps<V>): JSX.Element {
  const many = Array.isArray(value) ? value as ReadonlyArray<OneOf<V>> : null;
  const isMany = !!many;
  const groupRole = isMany ? "group" : kind === "tab" ? "tablist" : "radiogroup";
  const toggle = (picked: OneOf<V>) =>
    onChange((many ? toggledIn(many, picked) : picked) as V);
  return (
    <div class={className} role={groupRole} aria-label={label}>
      {options.map(optionOf).map((option) => (
        <Chip key={String(option.value)} role={isMany ? null : kind}
          on={many ? many.includes(option.value) : value === option.value} count={option.count} title={option.title}
          disabled={disabled || option.disabled} className={classes(chipClass, option.className)}
          onClick={() => toggle(option.value)}>{option.label}</Chip>
      ))}
    </div>
  );
}

type TagChipProps = {
  tag: ComponentChildren;
  onRemove: (event: MouseEvent) => void;
  removeLabel?: string;
  className?: string;
};

// A tag that is set, with its clear button (`.tag-chip.live`): the tag editor's tags, a saved
// prompt's and a search's terms (ui/query_input.tsx). `onRemove` clears it.
export function TagChip({ tag, onRemove, removeLabel, className }: TagChipProps): JSX.Element {
  return (
    <span class={classes("tag-chip live", className)}>{tag}
      <button type="button" aria-label={removeLabel || t("remove tag {tag}", { tag })} onClick={onRemove}><IconX size="xs" /></button></span>
  );
}

type KeptTagChipProps = { tag: string; struck: boolean; onToggle: () => void };

// A tag that can be said no to and taken back (`.tag-chip.live`, `.tag-chip.struck`): kept, its ✕
// strikes it; struck, it is drawn through and its ✓ keeps it again. Nothing is lost by a strike,
// so the caller holds both lists (a look's tags in its head).
export function KeptTagChip({ tag, struck, onToggle }: KeptTagChipProps): JSX.Element {
  const label = struck ? t("keep tag {tag}", { tag }) : t("strike tag {tag}", { tag });
  return (
    <span class={"tag-chip " + (struck ? "struck" : "live")}>{struck ? <s>{tag}</s> : tag}
      <button type="button" aria-label={label} title={label} onClick={onToggle}>
        {struck ? <IconCheck size="xs" /> : <IconX size="xs" />}</button></span>
  );
}
