# Typography

One sans-serif system face, `--font-ui`, and one monospace, `--font-mono`. There
is no display face: hierarchy comes from size and weight, never from a jump in
scale. Body is `13px/1.5`.

| token         | stack                                                                        |
| ------------- | ---------------------------------------------------------------------------- |
| `--font-ui`   | `-apple-system, BlinkMacSystemFont, "Inter", "Segoe UI", Roboto, sans-serif` |
| `--font-mono` | `"SF Mono", "Roboto Mono", monospace`                                        |

On Windows the UI face is Segoe UI and the mono face falls back to the system
monospace (Consolas).

## The scale

**10.5 · 11 · 12 · 12.5 · 13 · 14 · 16** for the interface, and **20 · 24 · 32** for
display figures: a big number (activity stats), the welcome hero, a board page's
title seen from far off. A size outside it is drift: take the nearest step.

| step   | role                           | weight    | example                                                    |
| ------ | ------------------------------ | --------- | ---------------------------------------------------------- |
| 16px   | stage title                    | 600       | `.stage-title` "render the prompts", a board page's name   |
| 14px   | panel title                    | 600       | `.job-title`                                               |
| 13px   | body, value, tab, dialog title | 400 / 600 | body text, `.tab`, `.dialog-header`, `.title` in the bar   |
| 12.5px | control text                   | 400       | inside `.dd-box`, an input, a list row; `.facts`           |
| 12px   | label, hint, button            | 500 / 600 | `.knob`, `.hint`, `.count`, `.btn`                         |
| 11px   | caption, small button          | 400 / 600 | `.btn.small`, `.keep`, `.bd-count`, upper-case heads       |
| 10.5px | micro                          | 400 / 600 | `.chip` (mono), `.place-label`, a fact's term, a timestamp |

## Weights

| weight | use                                                         |
| ------ | ----------------------------------------------------------- |
| 400    | body, values, control text                                  |
| 500    | tonal and text buttons, field labels                        |
| 600    | titles, headings, filled buttons, the current place's label |
| 700    | counts on a badge, numbers that must read at 9–10px         |

## Rules

- **Numbers are mono.** Frame counts, fps, thresholds, sizes (`880×1184`), seeds,
  hex, timestamps and key glyphs use `--font-mono`, so columns of figures line up.
- **Lowercase prose.** Labels, titles and buttons are lowercase sentences (see
  [`voice.md`](voice.md)). The one exception is the upper-case micro head
  (`.setbar-label`, a fact's term, `.cmdk-head`, a rail run's `.place-head`): 10.5–11px, `letter-spacing:
  .06–.08em`, `--text-tertiary`. It labels a group; it is never a title.
- **Truncate, don't wrap, in bars.** A title, path or tab label that would wrap
  is cut with an ellipsis and keeps a `title` with the whole text.
- **Line height** is 1.5 for body, 1.4–1.45 for toasts and result lines, 1.25–1.3
  for headings in a row, 1.65–1.7 for text written at length (a board page and its
  preview), 1 for badges and icons sitting in a box.

## Every size in the stylesheets

`tests/ui/test_design_system.py` fails on a `font-size` that this table does not
list, so a new size has to be argued for here first.

| size   | status        | note                                                                                             |
| ------ | ------------- | ------------------------------------------------------------------------------------------------ |
| 8px    | drift         | the rail's flow arrow, edit's tool keys; an icon, 10.5                                           |
| 9px    | drift         | the build steps' badges, a level marker's letter; take 10.5                                      |
| 9.5px  | drift         | `.place-badge`; take 10.5 bold                                                                   |
| 10px   | drift         | badges and tool keys; take 10.5                                                                  |
| 10.5px | scale         | micro                                                                                            |
| 11px   | scale         | caption                                                                                          |
| 11.5px | drift         | 31 rules, mostly secondary lines; take 11 or 12 per role                                         |
| 12px   | scale         | label                                                                                            |
| 12.5px | scale         | control                                                                                          |
| 13px   | scale         | body                                                                                             |
| 13.5px | drift         | take 13                                                                                          |
| 14px   | scale         | panel title                                                                                      |
| 15px   | drift         | `.shape-title`, `.empty-state h2`, the catalog's and a drawer's h2, `.cmdk-input`; take 14 or 16 |
| 16px   | scale         | stage title                                                                                      |
| 17px   | drift         | `.lv-title`; take 16                                                                             |
| 18px   | drift         | the empty state's icon square; sized by its icon                                                 |
| 20px   | display       | `.activity-stats b`, a big number                                                                |
| 24px   | display       | `.hero h1`, the welcome page                                                                     |
| 26px   | display drift | `.lv-budget-total b`; take 24                                                                    |
| 32px   | display       | `.bd-page-small`, a page's title below 45% zoom                                                  |
