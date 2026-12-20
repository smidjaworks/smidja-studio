// A list of facts about one thing (an image's parameters, an animation, a frame set, an
// activity event, a log entry): each a small grey term above its value, laid out in columns.
//
// `items` are `[label, value, options]` (falsy items are left out); options: `mono` sets the
// value in mono, `wide` gives it the whole row, `dim` greys it, `title` is a tooltip. A value
// of null or undefined reads `none` (default "—") in grey. `columns` is a number, or "auto" to
// fit as many as the width allows.

import type { ComponentChildren, JSX } from "preact";
import { classes } from "../lib/format.js";

type FactOptions = { mono?: boolean; wide?: boolean; dim?: boolean; title?: string };
export type Fact = [string, ComponentChildren, FactOptions?];

type FactsProps = {
  items: ReadonlyArray<Fact | null | undefined | false | "" | 0>;
  columns?: number | "auto";
  none?: ComponentChildren;
  className?: string;
  label?: string;
};

export function Facts({ items, columns = 2, none = "—", className = "", label }: FactsProps): JSX.Element {
  const grid = columns === "auto" ? "repeat(auto-fill, minmax(150px, 1fr))" : `repeat(${columns}, minmax(0, 1fr))`;
  return (
    <dl class={classes("facts", className)} style={`grid-template-columns: ${grid}`} aria-label={label}>
      {items.filter((item): item is Fact => !!item).map(([term, value, options = {}]) => {
        const isMissing = value == null;
        return (
          <div key={term} class={"fact" + (options.wide ? " wide" : "")}>
            <dt>{term}</dt>
            <dd class={classes(options.mono && "mono", (options.dim || isMissing) && "dim") || undefined}
              title={options.title}>{isMissing ? none : value}</dd>
          </div>
        );
      })}
    </dl>
  );
}
