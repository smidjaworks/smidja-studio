// The head of a place or a catalog page, on two lines: the title with its count and a line
// saying what the page is, then a row of the page's search, filters and tools (`children`;
// a `<span class="grow">` pushes what follows to the right). Without children it is one line;
// `aside` then sits at that line's right end (the board's "saved"). `place` is the place's item as
// lib/route.ts hands it: an experimental one has the badge after the title, a button that says
// what it means (experimental tag canvas 2026-11-04, 2C). After the title a "?" (PlaceHelp) opens
// the guide at the place's page (canvas 2026-11-17, T2); `help={false}` leaves it off a head that
// is not a place's (a saved prompt's, in the prompts browser). `back` goes before the title: the
// jobs page's way back to where it was opened from (*← generate*).

import type { ComponentChildren, JSX } from "preact";
import { ExperimentalMark, type Marked } from "./experimental_mark.js";
import { PlaceHelp } from "./place_help.js";
import { classes } from "../lib/format.js";

// count  a short tally after the title ("24 images · 3 projects")
// hint   what the page holds, in a word or two
// aside  a word at the right of the title line
// place  the place this heads, with its marks (`experimental`, `added_in`)
// help   the "?" for the place (on unless false)
// back   a text button before the title, back where the page was opened from
type PageHeadProps = {
  title: ComponentChildren;
  count?: ComponentChildren;
  hint?: ComponentChildren;
  aside?: ComponentChildren;
  className?: string;
  place?: Marked;
  help?: boolean;
  back?: ComponentChildren;
  children?: ComponentChildren;
};

export function PageHead({ title, count, hint, aside = null, className = "", place, help = true, back = null, children }: PageHeadProps): JSX.Element {
  return (
    <div class={classes("page-head", className)}>
      <div class="page-head-top">
        {back}
        <h2 class="stage-title">{title}</h2>
        {help && <PlaceHelp />}
        {place && <ExperimentalMark item={place} explains />}
        {count && <span class="count">{count}</span>}
        {hint && <span class="hint">{hint}</span>}
        {aside && <span class="page-head-aside">{aside}</span>}
      </div>
      {children && <div class="page-head-tools">{children}</div>}
    </div>
  );
}
