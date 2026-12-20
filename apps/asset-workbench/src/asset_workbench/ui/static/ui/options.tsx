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
import { rovingKeys } from "./roving.js";

export type OptionCard = { id: string; title: ComponentChildren; body?: ComponentChildren; art?: ComponentChildren };

type OptionCardsProps = {
  label: string;
  options: ReadonlyArray<OptionCard>;
  value: string;
  onChange: (id: string) => void;
  className?: string;
  columns?: number;
};

export function OptionCards({ label, options, value, onChange, className = "", columns = 1 }: OptionCardsProps): JSX.Element {
  const grid = columns > 1 ? { gridTemplateColumns: `repeat(${columns}, minmax(0, 1fr))` } : undefined;
  const isKnown = options.some((option) => option.id === value);
  const ids = options.map((option) => option.id);
  return (
    <div class={classes("opt-cards", !!grid && "grid", className)} style={grid}
      role="radiogroup" aria-label={label}>
      {options.map((option, at) => (
        <button type="button" key={option.id} data-rove={option.id} role="radio" aria-checked={value === option.id}
          tabindex={value === option.id || (!isKnown && at === 0) ? 0 : -1}
          class={"opt-card" + (option.art ? " art" : "") + (value === option.id ? " on" : "")}
          onClick={() => onChange(option.id)} onKeyDown={(event) => rovingKeys(event, ids, option.id, onChange, "both")}>
          {option.art && <span class="opt-art" aria-hidden="true">{option.art}</span>}
          <span class="opt-dot" aria-hidden="true"></span>
          <span class="opt-text"><b>{option.title}</b>{option.body && <span>{option.body}</span>}</span>
        </button>
      ))}
    </div>
  );
}
