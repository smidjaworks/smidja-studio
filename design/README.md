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
override. The brand hue and the fonts hold across both themes; the greys, the
info/danger/ok tints, the shadows and the scrim move.

| token                 | dark                        | light                        | what it is                                    |
| --------------------- | --------------------------- | ---------------------------- | --------------------------------------------- |
| `--bg-app`            | `#14161A`                   | `#F4F4F2`                    | the page behind everything                    |
| `--bg-bar`            | `#181A1F`                   | `#FFFFFF`                    | the title bar and the edit workspace's chrome |
| `--bg-panel`          | `#1B1E24`                   | `#FFFFFF`                    | panels, toolbars, the active tab              |
| `--bg-panel-raised`   | `#20232A`                   | `#ECEEEC`                    | cells, tiles, notes, the snackbar             |
| `--bg-panel-hover`    | `#26282D`                   | `#E3E5E2`                    | the hover state of a raised surface           |
| `--bg-input`          | `#1B1E24`                   | `#FFFFFF`                    | inputs, selects                               |
| `--border-subtle`     | `#24262C`                   | `#E0E1DE`                    | the hairline that separates panels            |
| `--border-strong`     | `#2A2D34`                   | `#D4D5D2`                    | the border on controls and raised surfaces    |
| `--border-input`      | `#33363E`                   | `#C4C6C2`                    | a control's border on hover                   |
| `--text-primary`      | `#E6E6E8`                   | `#1C1D1F`                    | headings, values, active labels               |
| `--text-body`         | `#C7CAD1`                   | `#33353A`                    | body copy, a tonal button's label             |
| `--text-secondary`    | `#8B8F98`                   | `#6A6D70`                    | field labels, subtitles                       |
| `--text-tertiary`     | `#5C6068`                   | `#9A9C9C`                    | hints, disabled, the folder path              |
| `--text-faint`        | `#3F434B`                   | `#C0C2C0`                    | the faintest marks (tool-key glyphs, dots)    |
| `--accent-brand`      | `#E2793F`                   | `#E2793F`                    | the one accent: primary action, marks, badges |
| `--accent-brand-text` | `#1A1200`                   | `#FFFFFF`                    | text/icon drawn on the brand accent           |
| `--accent-info`       | `#3A6FF0`                   | `#2F7DE0`                    | selected, playing, sliders — never decoration |
| `--accent-danger`     | `#E2534D`                   | `#D0433C`                    | the error snackbar, a destructive state       |
| `--accent-ok`         | `#7FD18A`                   | `#2F8A44`                    | a done step's tick, a kept mark               |
| `--accent-ok-bg`      | `#2A3A2F`                   | `#E3F3E6`                    | the fill behind a done step's tick            |
| `--scrim`             | `rgba(0,0,0,.7)`            | `rgba(0,0,0,.55)`            | the wash behind a dialog or lightbox          |
| `--shadow-panel`      | `none`                      | `0 1px 2px rgba(0,0,0,.03)`  | a panel's shadow (dark leans on borders)      |
| `--shadow-snackbar`   | `0 8px 20px rgba(0,0,0,.25)`| `0 10px 24px rgba(0,0,0,.12)`| the snackbar and dialog lift                  |
| `--shadow-thumb`      | `none`                      | `0 1px 2px rgba(0,0,0,.2)`   | a switch thumb's shadow                       |
| `--radius-sm`         | `6px`                       | `6px`                        | buttons, inputs, cells, badges                |
| `--radius-md`         | `8px`                       | `8px`                        | panels, dialogs, the checker preview          |
| `--font-ui`           | `-apple-system, BlinkMacSystemFont, "Inter", "Segoe UI", Roboto, sans-serif` || the single UI face |
| `--font-mono`         | `"SF Mono", "Roboto Mono", monospace` ||                       | numeric readouts and hex                      |

The theme is chosen by which set of values `:root` carries, remembered in
`localStorage` and set on `<html>` before first paint. Icons are drawn in
`currentColor`, so they inherit whatever text colour their button or label
already has and need no per-theme styling. The edit workspace adds a few
stage-only tokens (`--rail-*`, `--checker-*`) that sit outside this shared set.

## Typography

One sans-serif system face throughout. There is no display face — hierarchy
comes from size (11–14px) and weight (400 / 500 / 600 / 700), not from scale
jumps. Anything numeric — frame counts, fps, thresholds, dimensions — shifts to
`--font-mono` so columns of figures line up.

| role                    | size   | weight | notes                          |
| ----------------------- | ------ | ------ | ------------------------------ |
| section header          | 13px   | 600    | e.g. "Pick Frames"             |
| field label             | 12px   | 500    | e.g. "threshold", lowercase    |
| body / value            | 13px   | 400    | e.g. "24 of 96 selected"       |
| mono / numeric readout  | 12px   | 400    | fps, thresholds, `880×1184`    |

Body sets `font-size: 13px` and `line-height: 1.5`. Labels are lowercase prose,
matching the CLI's own epilog voice.

## Spacing and shape

A tight 4px base unit: `4 · 8 · 12 · 16 · 24 · 32`. Toolbar padding sits around
10–14px, section gaps around 18–20px, inline knob gaps around 8–16px. Corners
stay small — `--radius-sm` (6px) on controls, `--radius-md` (8px) on panels.
No large rounded cards, no pill-shaped buttons (the switch track and the
occupancy bar are the only fully-rounded shapes, at `999px`).

## Components

Every class below is real. Match these when adding UI to a workbench; reach for
a new class only when nothing here fits.

### Controls

| class                     | what it is                                                        |
| ------------------------- | ---------------------------------------------------------------- |
| `.btn.filled`             | the one primary action per stage — brand accent, `--accent-brand-text` |
| `.btn.tonal`              | secondary action — raised surface with a strong border          |
| `.btn.text`               | tertiary action — transparent, secondary text                    |
| `.btn.tab` / `.btn.tab.on`| stage tabs — a 2px brand underline marks the active one          |
| `.btn:disabled`           | `opacity: 0.4`                                                    |
| `.switch`                 | boolean knob — track goes `--accent-info` when checked            |
| `.knob`                   | a label paired inline with its control, `.value` reads it back    |
| `.select` / `.number` / `.text` | dropdowns and typed fields; numeric variants use the mono face |
| `input[type="range"]`     | `accent-color: var(--accent-info)`                               |

### Chrome

| class                | what it is                                                            |
| -------------------- | -------------------------------------------------------------------- |
| `.app-bar` + `.row`  | the title bar: app mark, name, `.subtitle` path, `.grow`, tabs        |
| `.row.knobs`         | a stage's second toolbar line, divided from the first by a hairline   |
| `.title` / `.subtitle` / `.count` | stage name, truncated path, and a bordered count chip   |
| `.tabs`              | the inline tab group                                                  |

### Content surfaces

| class                        | stage    | what it is                                          |
| ---------------------------- | -------- | -------------------------------------------------- |
| `.grid` + `.cell`            | pick     | the thumbnail grid; `.cell.selected` gets a blue border + tick, `.cell.suggested .mark` shows the auto badge, `.badge` carries the run + sharpness |
| `.strip` + `.tile`           | animate  | the sequence strip; `.tile.now` is playing, `.times` shows `×N`, `.step` are the −/+ repeat buttons |
| `.checker` + `.stats` + `.occupancy` | pack | the sheet preview on a checkerboard, with a stats line and an occupancy bar filled in brand |
| `.player` + `.controls`      | animate  | the playback frame and its prev/next row            |

### Feedback

| class                  | what it is                                                    |
| ---------------------- | ------------------------------------------------------------ |
| `.snackbar` / `.error` | the one banner, reached through `useBanner()`; the error variant fills with `--accent-danger` |
| `.note`                | an advisory line inside `.notes`, the page's spelling of a CLI `note:` hint |
| `.lightbox` / `.cap`   | a full-viewport frame view over a click-to-close scrim        |
| `.empty` / `.hint`     | an empty-state message and a keyboard-shortcut hint line      |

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
