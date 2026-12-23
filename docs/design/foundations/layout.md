# Layout: space, size, shape, depth, motion

## Spacing

A tight 2px grid. The steps in use are **2 · 4 · 6 · 8 · 10 · 12 · 14 · 16 · 20 · 24**;
the wider 28 and 32 only pad an empty page. Choose by what the gap separates:

| step    | separates                                                                       |
| ------- | ------------------------------------------------------------------------------- |
| 2px     | icon buttons in a group, the places in the rail                                 |
| 4px     | an icon from its label, a list's inner padding, rows of chips                   |
| 6px     | a button's icon from its text, chips in a row                                   |
| 8px     | a control from its label (`.knob`), buttons in a dialog's foot                  |
| 10px    | items in a bar (title bar, set bar, stage actions), a toast's parts             |
| 12px    | groups in a stage head, a dialog's padding (12 by 14), the rail's runs          |
| 14–16px | a bar's side padding (title bar 16), a tab's padding                            |
| 18–20px | a drawer: head 16 by 20, body 18 by 20 with 18 between its parts, foot 14 by 20 |
| 20–24px | a stage's side padding (24), a set bar's or stepper's (20–24)                   |

Gaps of 10px and 6px are as common as 8px and 12px in the stylesheets; the old
"4 · 8 · 12 · 16" rule never held, so the scale above is the one in use. An odd
step (3, 5, 7) is drift unless it is an inner radius or a 1px border sum.

A row or a column of things N apart is laid out with the helpers, `.row` or `.stack` and a
`.gap-N` (2 to 10), not a rule of the place's own ([layout helpers](../components.md#layout-helpers)).

## Fixed sizes

The shell's bands have fixed heights so their rules meet across columns.

| element                      | size                         | note                                                     |
| ---------------------------- | ---------------------------- | -------------------------------------------------------- |
| title bar (`.title-bar`)     | `--title-bar-h`, 44px tall   | `--bg-bar`, hairline under                               |
| places rail (`.places`)      | 64px wide, a place 56px tall | icon over a 10.5px label                                 |
| stepper (`.stepper`)         | 58px tall                    | the catalog's tab row is the same height                 |
| set bar (`.setbar`)          | 46px tall                    | the rail header's height, so the rules meet              |
| history rail (`.rail`)       | min(340px, 92%) wide         | slides in from under the title bar                       |
| status bar (`.status-bar`)   | `--status-bar-h`, 26px tall  | the rails and the guide end above it                     |
| drawer (`.cat-drawer`)       | min(440px, 100%) wide        | from the right edge of the page                          |
| item drawer (library, sets)  | min(380px, 100%) wide        | over the grid's right edge                               |
| bottom sheet (`.bottom`)     | min(68%, 760px) tall         | full width, top corners `--radius-md`                    |
| log dock, folded             | 30px tall                    |                                                          |
| control (`.dd-box`, inputs)  | `--control-md`, 34px tall    | `size="sm"` (`.small`): `--control-sm`, 28px             |
| list option (`.dd-opt`)      | 30px min                     | two-line options pad 6px instead                         |
| button (`.btn`)              | at least `--control-md`      | `.small` at least `--control-sm`; 16px sides (filled 18) |
| icon button (`.icon-btn`)    | `--control-sm`, 28px square  | `size` sm or xs (`.small`): `--control-xs`, 24px         |
| switch                       | 30 by 17 track, 13 thumb     |                                                          |
| toast stack                  | min(440px, 100vw − 32px)     | 52px from the top, centred                               |
| dialog question / rows       | 440 / 680 wide               | as tall as they need, up to min(760px, 90vh)             |
| dialog chooser / tool        | 880 / 1120 wide              | one height, min(760px, 90vh)                             |
| dialog, `wide`               | min(1600px, 94vw) wide       | a chooser or a tool of pictures or clips                 |
| dialog of its own width      | 620 wide                     | ctrl+K                                                   |
| menu (`.dd-list[role=menu]`) | 220–320px wide               | under its button and at the pointer alike                |
| empty state                  | 480px max, 56px glyph square | 56px top padding                                         |

### Two control heights

A button, a select and a field are one of two heights, so a select beside a button lines up by
rule, not by luck: **md** (`--control-md`, 34px), the default, and **sm** (`--control-sm`, 28px)
for a dense bar or row (the set bar, a table's row, a colour's number). A place picks one with
`.btn.small` or `size="sm"` (`SelectBox`, `NumberField`, `VersionSelect`); it never writes a height
of its own on `.btn` or `.dd-box`. An icon button's box follows its icon's `size` on the same scale:
md is `--control-sm` square, sm and xs `--control-xs` (24px). A `.btn` takes the height as a minimum, so a two-line one still
grows. The few that sit inside another control (the tag box's add, a strip's overflow, a link in a
line of text) are that control's part and set `min-height: 0`.

## Radii

Corners stay small. No large rounded cards and no pill-shaped buttons.

| radius | token         | used for                                                                 |
| ------ | ------------- | ------------------------------------------------------------------------ |
| 8px    | `--radius-md` | panels, tiles, dialogs, drawers, toasts, popover lists                   |
| 6px    | `--radius-sm` | buttons, inputs, icon buttons, a thumb inside a tile                     |
| 4–5px  |               | a row inside a list, a chip, a `kbd`: the outer radius minus the padding |
| 3px    |               | thin bars and segments (`.seg`, the occupancy bar), a swatch dot         |
| 1–2px  |               | a hairline mark: an underline, a tick, a colour's bar                    |
| 999px  |               | status pills and tags (`.keep`, `.pcount`, `.dd-tag`), the switch track  |
| 50%    |               | dots, a switch thumb, a spinner, an identity mark                        |

A pill is a *status* shape, never an action: if it can be clicked to do
something, it is a `.btn`. (`.keep` is a toggle of a status and stays a pill.)
Radii of 10, 12 and 14px are drift outside the empty state's glyph square
(14px) and the board's things, and so is a pill drawn with a fixed radius
(`.fchip`'s 12px) instead of 999px; see [`../drift.md`](../drift.md).

## Elevation and stacking

Two ways to lift: a border step (most things) or a shadow (only what floats over
the page). There is no third.

| level | what                                                   | how                                            |
| ----- | ------------------------------------------------------ | ---------------------------------------------- |
| 0     | the page, its panels and tiles                         | surface tokens and hairlines, `--shadow-panel` |
| 1     | a sticky bar inside the page (key hints, a drawer)     | `--bg-bar`, `--border-strong` top or left      |
| 2     | what floats: toast, dialog, menu, history rail, drawer | `--shadow-snackbar`                            |

The `z-index` values are a short ladder; take a rung, do not invent one.

| z-index   | layer                                                                               |
| --------- | ----------------------------------------------------------------------------------- |
| 1–6       | inside a component (a badge on a tile, a sticky head); a drawer without a scrim (4) |
| 19–20     | a drawer and its scrim                                                              |
| 24–25     | the history rail's layer and the dialog scrim                                       |
| 26        | the guide's drawer, over settings and the dialogs                                   |
| 30        | the viewer (lightbox) and compare                                                   |
| 32        | the ctrl+K palette                                                                  |
| 35        | a confirm asked over the viewer                                                     |
| 36        | the desktop window's own buttons, over a confirm                                    |
| 40        | toasts, above every dialog so an error from one is seen                             |
| 1100–1300 | popover lists and pickers, positioned fixed to the page                             |
| 2000      | the boot screen, over everything until the page is up                               |

## Motion

Small, quick and only where it explains something: a thing arriving, a state
changing. Nothing animates layout.

| duration | use                                                                                                                                 |
| -------- | ----------------------------------------------------------------------------------------------------------------------------------- |
| .12s     | a chevron turning, a list opening                                                                                                   |
| .15s     | the default: colour, border and background on hover or state                                                                        |
| .14s     | the selection bar rising                                                                                                            |
| .16–.24s | a toast dropping in, the rail and a drawer sliding, the bottom sheet rising (.24) (`cubic-bezier(.2, .8, .2, 1)` in, `ease-in` out) |
| .6–1.6s  | loops: a spinner, a running segment's pulse, a shimmer, the selection's marching ants (.6)                                          |
| 2.2s     | a highlight fading out once: a board thing another writer just changed (`.bd-item.changed`), slow so it is seen                     |

Every loop and every slide is turned off under `@media (prefers-reduced-motion:
reduce)`; what slides in fades in instead.
