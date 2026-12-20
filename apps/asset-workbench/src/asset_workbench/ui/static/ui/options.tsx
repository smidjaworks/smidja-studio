// One of a few ways to do something, each with a title and a line on what it is for: a column
// of cards with a radio dot (role=radiogroup; the arrow keys move the choice, as a radio row's do).
// For short labels a `Segmented` or a `ChipGroup` is the one to use.
//
// label     the group's accessible name
// options   [{ id, title, body, art }]; `art` is drawn above the title (a theme's preview)
// value     the chosen id; onChange(id)
// columns   lay the cards in that many columns instead of one

import type { ComponentChildren, JSX } from "preact";
import { classes } from "../lib/format.js";

export type OptionCard = { id: string; title: ComponentChildren; body?: ComponentChildren; art?: ComponentChildren };

type OptionCardsProps = {
  label: string;
  options: ReadonlyArray<OptionCard>;
  value: string;
  onChange: (id: string) => void;
  className?: string;
  columns?: number;
};

// The arrow keys on card `at` choose the card before or after it, and move the focus there.
function arrowChoice(event: KeyboardEvent, at: number, options: ReadonlyArray<OptionCard>, onChange: (id: string) => void): void {
  const key = event.key;
  const step = key === "ArrowDown" || key === "ArrowRight" ? 1 : key === "ArrowUp" || key === "ArrowLeft" ? -1 : 0;
  if (!step) return;
  event.preventDefault();
  const next = options[(at + step + options.length) % options.length];
  onChange(next.id);
  const box = (event.currentTarget as HTMLElement).parentElement;
  requestAnimationFrame(() => box && box.querySelector<HTMLElement>('[aria-checked="true"]')?.focus());
}

export function OptionCards({ label, options, value, onChange, className = "", columns = 1 }: OptionCardsProps): JSX.Element {
  const grid = columns > 1 ? { gridTemplateColumns: `repeat(${columns}, minmax(0, 1fr))` } : undefined;
  const isKnown = options.some((option) => option.id === value);
  return (
    <div class={classes("opt-cards", !!grid && "grid", className)} style={grid}
      role="radiogroup" aria-label={label}>
      {options.map((option, at) => (
        <button type="button" key={option.id} role="radio" aria-checked={value === option.id}
          tabindex={value === option.id || (!isKnown && at === 0) ? 0 : -1}
          class={"opt-card" + (option.art ? " art" : "") + (value === option.id ? " on" : "")}
          onClick={() => onChange(option.id)} onKeyDown={(event) => arrowChoice(event, at, options, onChange)}>
          {option.art && <span class="opt-art" aria-hidden="true">{option.art}</span>}
          <span class="opt-dot" aria-hidden="true"></span>
          <span class="opt-text"><b>{option.title}</b>{option.body && <span>{option.body}</span>}</span>
        </button>
      ))}
    </div>
  );
}
