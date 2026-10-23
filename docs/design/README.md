# Workbench design system

The visual language the browser tools share. `sprite-workbench` is the
reference implementation — every class named here is lifted straight from its
`style.css`, `components.js` and `stages/*.js` — and `asset-workbench` follows
the same rules so the two feel like one set of pages. This file is the written
authority; `reference-dark.html` and `reference-light.html` are the same rules
drawn on screen, every real class demoed beside its `doc-`-prefixed scaffolding.

Open either reference page in a browser to see the system whole. Restyle a
workbench against these two files, not against a screenshot.

- [`components.md`](components.md) — every component and element by name, its
  class, props and states, and where it is used.
- [`decisions.md`](decisions.md) — why it is the way it is: the reasoning behind
  the non-obvious choices, what was changed in each pass, and what was left alone.
- [`reference-dark.html`](reference-dark.html) / [`reference-light.html`](reference-light.html)
  — the system drawn on screen, each real class beside its scaffolding.

## Principles

- **Near-black chrome, few elevation steps.** The app background and its panels
  sit two or three shades apart, nothing pure black. Separation comes from
  hairline borders, not shadows.
- **One accent, used sparingly.** A single warm orange marks each stage's
  primary action — save the picks, the sheet, the animation. Blue is reserved
  for what is selected or currently playing, never decoration.
- **Density over whitespace.** These are working tools for hundreds of frames:
  rows, knobs and thumbnails sit close together at 11–13px, nothing oversized
  for touch.
- **Frames are the interface.** The pick grid, the sequence strip and the sheet
  preview are the content. The app bar and knob rows stay one thin band above
  them.
- **Structural panels, not cards.** The layout is a sticky app bar, a bordered
  toolbar row and a content area — hairline-bordered rectangles, not rounded,
  shadowed cards.

## Tokens

Everything is a CSS custom property on `:root`, so a theme is nothing but a
second set of values. These are the live values, copied from
`sprite-workbench`'s `style.css` — the reference implementation both workbenches
match. Dark is the base `:root`; light is the `:root[data-theme="light"]`
override, and plum dusk (below) the `:root[data-theme="dusk"]` one. The fonts
hold across every theme; the greys, the info/danger/ok tints, the shadows and
the scrim move, and plum dusk also brightens the brand orange a step.

| token                 | dark                                                                         | light                         | what it is                                    |
| --------------------- | ---------------------------------------------------------------------------- | ----------------------------- | --------------------------------------------- |
| `--bg-app`            | `#14161A`                                                                    | `#F4F4F2`                     | the page behind everything                    |
| `--bg-bar`            | `#181A1F`                                                                    | `#FFFFFF`                     | the title bar and the edit workspace's chrome |
| `--bg-panel`          | `#1B1E24`                                                                    | `#FFFFFF`                     | panels, toolbars, the active tab              |
| `--bg-panel-raised`   | `#20232A`                                                                    | `#ECEEEC`                     | cells, tiles, notes, a toast                  |
| `--bg-panel-hover`    | `#26282D`                                                                    | `#E3E5E2`                     | the hover state of a raised surface           |
| `--bg-input`          | `#1B1E24`                                                                    | `#FFFFFF`                     | inputs, selects                               |
| `--border-subtle`     | `#24262C`                                                                    | `#E0E1DE`                     | the hairline that separates panels            |
| `--border-strong`     | `#2A2D34`                                                                    | `#D4D5D2`                     | the border on controls and raised surfaces    |
| `--border-input`      | `#33363E`                                                                    | `#C4C6C2`                     | a control's border on hover                   |
| `--text-primary`      | `#E6E6E8`                                                                    | `#1C1D1F`                     | headings, values, active labels               |
| `--text-body`         | `#C7CAD1`                                                                    | `#33353A`                     | body copy, a tonal button's label             |
| `--text-secondary`    | `#8B8F98`                                                                    | `#6A6D70`                     | field labels, subtitles                       |
| `--text-tertiary`     | `#5C6068`                                                                    | `#9A9C9C`                     | hints, disabled, the folder path              |
| `--text-faint`        | `#3F434B`                                                                    | `#C0C2C0`                     | the faintest marks (tool-key glyphs, dots)    |
| `--accent-brand`      | `#E2793F`                                                                    | `#E2793F`                     | the one accent: primary action, marks, badges |
| `--accent-brand-text` | `#1A1200`                                                                    | `#FFFFFF`                     | text/icon drawn on the brand accent           |
| `--accent-info`       | `#3A6FF0`                                                                    | `#2F7DE0`                     | selected, playing, sliders — never decoration |
| `--accent-danger`     | `#E2534D`                                                                    | `#D0433C`                     | an error toast, a destructive stat    e       |
| `--accent-ok`         | `#7FD18A`                                                                    | `#2F8A44`                     | a done step's tick, a kept mark               |
| `--accent-ok-bg`      | `#2A3A2F`                                                                    | `#E3F3E6`                     | the fill behind a done step's tick            |
| `--scrim`             | `rgba(0,0,0,.7)`                                                             | `rgba(0,0,0,.55)`             | the wash behind a dialog or lightbox          |
| `--shadow-panel`      | `none`                                                                       | `0 1px 2px rgba(0,0,0,.03)`   | a panel's shadow (dark leans on borders)      |
| `--shadow-snackbar`   | `0 8px 20px rgba(0,0,0,.25)`                                                 | `0 10px 24px rgba(0,0,0,.12)` | a toast, dialog and log lift                  |
| `--shadow-thumb`      | `none`                                                                       | `0 1px 2px rgba(0,0,0,.2)`    | a switch thumb's shadow                       |
| `--radius-sm`         | `6px`                                                                        | `6px`                         | buttons, inputs, cells, badges                |
| `--radius-md`         | `8px`                                                                        | `8px`                         | panels, dialogs, the checker preview          |
| `--font-ui`           | `-apple-system, BlinkMacSystemFont, "Inter", "Segoe UI", Roboto, sans-serif` |                               | the single UI face                            |
| `--font-mono`         | `"SF Mono", "Roboto Mono", monospace`                                        |                               | numeric readouts and hex                      |

### Plum dusk

The everyday theme by default: dark's greys tinted plum-brown from the brand
orange. Drawn as board D1 of the "Third theme" canvas. The edit workspace's
stage-only tokens follow it (`--checker-*` on `#33292D`/`#3D3135`, `--rail-on-*`
an ember `#4A2F22` behind `#FFB27F`).

| token                 | plum dusk            | note                           |
| --------------------- | -------------------- | ------------------------------ |
| `--bg-app`            | `#2A2226`            | the page, plum-brown           |
| `--bg-bar`            | `#2F262A`            |                                |
| `--bg-panel`          | `#33292D`            |                                |
| `--bg-panel-raised`   | `#3D3135`            |                                |
| `--bg-panel-hover`    | `#46393D`            |                                |
| `--bg-input`          | `#2F262A`            |                                |
| `--border-subtle`     | `#3A2F33`            |                                |
| `--border-strong`     | `#4A3C40`            |                                |
| `--border-input`      | `#5A4A4F`            |                                |
| `--text-primary`      | `#F2E6DF`            | a warm white                   |
| `--text-body`         | `#DCCBC3`            |                                |
| `--text-secondary`    | `#B8A49A`            |                                |
| `--text-tertiary`     | `#8A7770`            |                                |
| `--text-faint`        | `#5E4F52`            |                                |
| `--accent-brand`      | `#F08A4B`            | a step brighter than dark's    |
| `--accent-brand-text` | `#1F1208`            |                                |
| `--accent-info`       | `#7A9CF5`            | selection stays blue, softened |
| `--accent-danger`     | `#F06A5F`            |                                |
| `--accent-ok`         | `#9AD49A`            |                                |
| `--accent-ok-bg`      | `#34402F`            |                                |
| `--scrim`             | `rgba(20,10,12,.62)` |                                |

The theme is chosen by which set of values `:root` carries: the everyday theme
from settings (plum dusk or light), or dark while the title bar's dark mode is
on. It is remembered in
`localStorage` and set on `<html>` before first paint. Icons are drawn in
`currentColor`, so they inherit whatever text colour their button or label
already has and need no per-theme styling. The edit workspace adds a few
stage-only tokens (`--rail-*`, `--checker-*`) that sit outside this shared set.

## Typography

One sans-serif system face throughout. There is no display face — hierarchy
comes from size (10.5–16px) and weight (400 / 500 / 600 / 700), not from scale
jumps. Anything numeric — frame counts, fps, thresholds, dimensions — shifts to
`--font-mono` so columns of figures line up.

| role                   | size   | weight | notes                                                                                |
| ---------------------- | ------ | ------ | ------------------------------------------------------------------------------------ |
| section header         | 13px   | 600    | e.g. "Pick Frames"                                                                   |
| field label            | 12px   | 500    | e.g. "threshold", lowercase                                                          |
| body / value           | 13px   | 400    | e.g. "24 of 96 selected"                                                             |
| mono / numeric readout | 12px   | 400    | fps, thresholds, `880×1184`                                                          |
| stage title            | 16px   | 600    | `.stage-title`, e.g. "render the prompts"                                            |
| panel title            | 14px   | 600    | `.job-title` (a dialog header is 13px, weight 600)                                   |
| control text           | 12.5px | 400    | inside an input, select or list row                                                  |
| caption                | 11px   | 400    | `.field-group-label` (uppercase), `.test-hint`, `.num-unit`, `.dd-err`, `.btn.small` |
| hint                   | 12px   | 400    | `.hint`, `.job-stat` labels, a field's caption                                       |
| micro (mono)           | 10.5px | 400    | `.chip`, `.dd-desc`, `.dd-tag`, a timestamp                                          |

The whole scale is **10.5 · 11 · 12 · 12.5 · 13 · 14 · 16**. A size outside it is
drift: use the nearest step rather than adding a half-pixel one. A field's
caption is 12px everywhere, whether it sits above a stacked `.field` or in a
`.fields` row.

Body sets `font-size: 13px` and `line-height: 1.5`. Labels are lowercase prose,
matching the CLI's own epilog voice.

## Spacing and shape

A tight 4px base unit: `4 · 8 · 12 · 16 · 24 · 32`. Toolbar padding sits around
10–14px, section gaps around 18–20px, inline knob gaps around 8–16px. Corners
stay small — `--radius-sm` (6px) on controls, `--radius-md` (8px) on panels.
No large rounded cards and no pill-shaped buttons. The radii in use are a short
list:

| radius  | used for                                                                                                            |
| ------- | ------------------------------------------------------------------------------------------------------------------- |
| `8px`   | panels, dialogs, popover lists (`--radius-md`)                                                                      |
| `6px`   | buttons, inputs, tiles (`--radius-sm`)                                                                              |
| `4–5px` | a row *inside* a panel (a list option) or a label chip (`.chip`); an inner radius is the outer one minus the border |
| `3px`   | thin bars and segments (`.seg`, `.stepbar`, the occupancy bar)                                                      |
| `999px` | status pills and tags (`.keep`, `.pcount`, `.dd-tag`, `.rchip`, phase chips) and the switch track                   |

A pill is a *status* shape, never an action: if it can be clicked to do
something, it is a `.btn`.

## Components

Every class below is real. Match these when adding UI to a workbench; reach for
a new class only when nothing here fits.

### Controls

| class                           | what it is                                                                                                                                                                          |
| ------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `.btn.filled`                   | the one primary action per stage — brand accent, `--accent-brand-text`                                                                                                              |
| `.btn.tonal`                    | secondary action — raised surface with a strong border                                                                                                                              |
| `.btn.text`                     | tertiary action — transparent, secondary text                                                                                                                                       |
| `.btn.tab` / `.btn.tab.on`      | stage tabs — a 2px brand underline marks the active one                                                                                                                             |
| `.btn:disabled`                 | `opacity: 0.4`                                                                                                                                                                      |
| `.btn.danger`                   | the yes that removes, in a dialog's or a sheet's foot — solid `--accent-danger`, white text, last                                                                                   |
| `.btn.text.danger`              | what only asks first ("remove 3…" in a bulk bar) — red text, ends in "…"                                                                                                            |
| `.btn.text.remove`              | "remove…" at the start of a drawer's or form's foot — red text, away from save                                                                                                      |
| cancel                          | always `.btn.text`, just before the yes; "close" when nothing would be lost                                                                                                         |
| `.switch`                       | boolean knob — track goes `--accent-info` when checked                                                                                                                              |
| `.knob`                         | a label paired inline with its control, `.value` reads it back                                                                                                                      |
| `.select` / `.number` / `.text` | native dropdowns and typed fields; numeric variants use the mono face (sprite-workbench)                                                                                            |
| `.dd-box` (+ `.combo`, `.num`)  | asset-workbench's themed select, combo box and number input; the same box, with a chevron or steppers. See [components](components.md#select-combo-and-numberfield-asset-workbench) |
| `input[type="range"]`           | `accent-color: var(--accent-info)`                                                                                                                                                  |

### Chrome

| class                             | what it is                                                          |
| --------------------------------- | ------------------------------------------------------------------- |
| `.app-bar` + `.row`               | the title bar: app mark, name, `.subtitle` path, `.grow`, tabs      |
| `.row.knobs`                      | a stage's second toolbar line, divided from the first by a hairline |
| `.title` / `.subtitle` / `.count` | stage name, truncated path, and a bordered count chip               |
| `.tabs`                           | the inline tab group                                                |

### Content surfaces

| class                                | stage   | what it is                                                                                                                                         |
| ------------------------------------ | ------- | -------------------------------------------------------------------------------------------------------------------------------------------------- |
| `.grid` + `.cell`                    | pick    | the thumbnail grid; `.cell.selected` gets a blue border + tick, `.cell.suggested .mark` shows the auto badge, `.badge` carries the run + sharpness |
| `.strip` + `.tile`                   | animate | the sequence strip; `.tile.now` is playing, `.times` shows `×N`, `.step` are the −/+ repeat buttons                                                |
| `.checker` + `.stats` + `.occupancy` | pack    | the sheet preview on a checkerboard, with a stats line and an occupancy bar filled in brand                                                        |
| `.player` + `.controls`              | animate | the playback frame and its prev/next row                                                                                                           |

### Feedback

| class                  | what it is                                                                                                                             |
| ---------------------- | -------------------------------------------------------------------------------------------------------------------------------------- |
| `.toast` / `.error`    | the toasts under the title bar, reached through `useBanner()`; `.error` has a danger edge and stays                                    |
| `.note`                | an advisory line inside `.notes`, the page's spelling of a CLI `note:` hint                                                            |
| `.lightbox` / `.cap`   | a full-viewport frame view over a click-to-close scrim                                                                                 |
| `.empty` / `.hint`     | an empty-state message and a keyboard-shortcut hint line                                                                               |
| `.job` / `.jstrip`     | a running job's panel on its own stage, and its line in the title bar's jobs pill elsewhere. See [Status and progress](#status-and-progress) |

## Interaction

- **One focus ring.** A focused control gets a solid 2px `--accent-info` outline at
  a 1px offset (`-2px` inside a list row). The custom controls use the same ring,
  with `--accent-danger` for an error. Do not invent a second focus style.
- **Hover steps a border or a surface up one token**: a control's border goes
  `--border-strong` → `--border-input`, a raised surface goes
  `--bg-panel-raised` → `--bg-panel-hover`.
- **A list has one highlighted row.** In a popover list the pointer moves the same
  highlight the keyboard uses, so only one row is ever lit; there is no separate
  `:hover` rule on the rows.
- **Motion is small and stops on request.** Spinners, pulses, the caret, the
  shimmer and the striped step bar are all under `@media (prefers-reduced-motion:
  reduce)`, which turns them off. Nothing animates layout.
- **Errors don't move layout.** A field's error line is positioned under it, out of
  the flow, so the row's other fields stay put.

## Status and progress

A long job (writing prompts, rendering) is shown by the stage that started it, and
by a strip elsewhere. State colours mean one thing each, everywhere they appear
(segment bars, tiles, chips, the strip):

| state         | colour                                      | where                                                |
| ------------- | ------------------------------------------- | ---------------------------------------------------- |
| running       | `--accent-brand`                            | the live segment, the step bar, the strip's fill     |
| done          | `--accent-ok`                               | a finished segment, a rendered chip, a kept mark     |
| failed        | `--accent-danger`                           | a failed tile, the error panel, a strip that stays   |
| current phase | `--accent-info`                             | the phase chip being worked on, a running tile frame |
| waiting       | grey (`--border-strong`, `--text-tertiary`) | queued segments and tiles                            |
| paused, held  | `--accent-warn`                             | a paused render, a held prompt's row, chip and tiles |
| interrupted   | grey stripes                                | an image stopped on purpose; never red               |

Green is always *done*, never an available action: a control that offers to do
something is not green until it has been done.

## Class names

Component classes are namespaced by what they belong to: `dd-` for the select /
combo / number controls, `job` / `seg` / `rprompt` / `rtile` for progress,
`jstrip` for a job's line, `jobs-` for the title bar's pill. The older shared classes (`.hi`, `.keep`, `.chip`, `.cap`,
`.step`, `.tab`) have short generic names and are styled globally, so a new
component must not reuse one for something else. The select list once did, with
`.hi`, and inherited the activity rail's layout.

When one page hosts another tool's pages whole (asset-workbench mounts
sprite-workbench's pick, edit, pack and animate), the guest's stylesheet is
served scoped under a wrapper class (`.build-scope`) rather than renamed, so
its generic names cannot reach the host's elements. The tokens stay the shared
set; the few modules that must be one instance with the host's (Preact, htm,
the banner) are mapped onto the host's copies by the page's import map.

## Copy

Labels, titles, headings, empty states and hints are lowercase prose, in keeping
with the CLIs; so are dialog and drawer titles ("remove fox?"). Proper nouns,
acronyms and names people typed keep their case (`ComfyUI host`, `LLM provider`).
A hint that is several sentences may start each with a capital. Buttons say the
verb ("render all prompts", "stop after this image"); an error says what was
tried and what happened, then what to check.

One word per action (audit canvas 2026-10-23, 5A):

| say               | not                                          |
|-------------------|----------------------------------------------|
| choose files…     | Browse, pick files (a file from disk)        |
| choose pictures…  | (pictures the workbench already holds)       |
| use this          | use this one, use it, take this              |
| add to catalog…   | assign to catalog                            |
| build sprites →   | send to build                                |
| download          | export, when it only saves a file            |
| export…           | export, when it opens a dialog               |
| remove…           | delete, drop (discard only for a draft)      |

A button ends in "…" when it opens a question or a dialog, and in "→" when it
takes you to another place.

Frames are counted from 1 wherever they are shown or typed (same canvas, 4A):
tiles, timelines, counters ("3 / 8", spaced) and animate's holds ("5-8=200").
The builders count from 0; the page converts at the edge.

## Using it in a workbench

- Define the tokens once on `:root`, and a `[data-theme]` (or a second `:root`
  block) for the other theme. Never hard-code a hex value in component CSS —
  reach for the token, so a theme change is one edit.
- Give `body` an explicit `--bg-app` background and `--text-primary` colour.
- New UI composes the classes above. When a stage needs something genuinely new,
  add the class to that workbench's `style.css`, then add it to both reference
  pages so this system stays the whole truth.
- Keep the accent discipline: brand for the primary action only, info for
  selected/playing only.
- Before adding a class, check it is not already defined (`grep` the stylesheet);
  prefix it with the component it belongs to.
- When a design choice is not obvious from the rules above, record why in
  [`decisions.md`](decisions.md).
