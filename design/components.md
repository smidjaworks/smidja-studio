# Workbench components

Every component and element the workbench UI is built from, with its class, its
props where it is a real preact component, its states, and where it is used.
This is the catalogue; [`README.md`](README.md) is the system it obeys and the
two `reference-*.html` files draw it.

The source of truth is sprite-workbench's live code — `ui/static/style.css` for
the classes, `components.js` and `chrome.js` for the components. Where a name
below is a preact export it is written `Name(props)`; where it is CSS only it is
written as its selector. asset-workbench reuses the same names.

This catalogue describes the classes; the values they reach for are the token
table's job, in [`README.md`](README.md#tokens).

## How a stage is built

A stage is a column: a `.stage-head` heading row, an optional `.knobs` row
closed by a hairline, then its content. The two fixed bars above every stage —
the `.title-bar` and the `.tabs-bar` — plus the `.stepper` belong to the page
shell, not the stage.

```
.title-bar     app mark · name · open folder · theme switch      (44px, fixed)
.tabs-bar      project tabs · + · library                        (fixed)
.stepper       extract — pick — edit — pack — animate
.stage-head    stage title · count · folder · actions
.knobs         the stage's inline controls
<content>      the grid / workspace / player the stage is about
```

## Primitives — the knob row

The inline controls pick, pack and animate share. Each is a `<label>` pairing a
caption with its control, laid out by `.knob`. Sliders and range inputs take
`--accent-info` in these rows; in the edit workspace they take `--accent-brand`.

| component            | class            | props                                      | notes                                      |
| -------------------- | ---------------- | ------------------------------------------ | ------------------------------------------ |
| `Switch(props)`      | `.switch`        | `label, title, checked, onChange`          | on/off; track fills `--accent-info` when checked; also the theme toggle |
| `Slider(props)`      | `.knob` + range  | `label, title, min, max, value, onInput`   | trailing `.value` reads it back in mono    |
| `Select(props)`      | `.dd-box`        | `label, title, value, options, onChange`   | asset-workbench: a custom list; an option is `"a"`, `["a", "Label", "description"]` or `{value, label, desc}`; sprite-workbench keeps the native `<select>` |
| `Combo(props)`       | `.dd-box.combo`  | `label, title, value, options, placeholder, onInput` | asset-workbench: type anything, or pick a suggestion; a typed name off the list is tagged `custom` |
| `NumberField(props)` | `.dd-box.num`    | `label, title, value, min, max, step, unit, stepper, placeholder, onInput` | asset-workbench: − / + steppers (↑ ↓, Shift for ×10), clamps to min/max on blur, shows the limit when out of range; `stepper=${false}` for a typed value like a seed. sprite-workbench: `.select.number`, 6em, mono |
| `TextField(props)`   | `.select.text`   | `label, title, value, placeholder, onInput`| 12em wide, e.g. a `WxH` field              |

## Primitives — the option strip

The compact controls the edit workspace's `.edit-options` bar uses. Denser than
the knob row: smaller type, a chip readout, range inputs at 70px.

| component             | class           | props                                   | notes                                       |
| --------------------- | --------------- | --------------------------------------- | ------------------------------------------- |
| `OptionSlider(props)` | `.option`       | `label, min, max, value, unit, onInput` | value shown in a `ValueChip`, with `unit`   |
| `Check(props)`        | `.option.check` | `label, checked, onChange`              | a 14px `.box` that fills `--accent-info` when ticked |
| `ValueChip(props)`    | `.value-chip`   | `children`                              | a bordered mono readout, right-aligned      |

## Buttons

One button element, three weights. Only one `.filled` per stage — the action
that matters (save the picks, the sheet, the animation).

| class          | role                                    | look                                             |
| -------------- | --------------------------------------- | ------------------------------------------------ |
| `.btn.filled`  | the one primary action per stage        | `--accent-brand` fill, `--accent-brand-text`     |
| `.btn.tonal`   | secondary action                        | raised surface, `--border-strong`, weight 500    |
| `.btn.text`    | tertiary action                         | transparent, secondary text                      |
| `.btn.stacked` | a button with a `<small>` second line   | column layout, e.g. a labelled save              |
| `.btn.small`   | a tighter square-ish button             | 6px padding, centred                             |
| `.btn.tonal.on`| a tonal button in a pressed/active state| brand border, primary text                       |
| `.btn:disabled`| any disabled button                     | `opacity: .4`                                    |

Related single-purpose buttons: `.icon-btn` (a bare icon), `.square-btn` (a
26px bordered icon button), `.swatch` (a colour-well button in the edit
options), `.pill` inside `.pills` (a segmented choice), and `.view-switch .opt`
(a pill-shaped two-way mode toggle, e.g. extract's *from video* / *open folder*).

## Chrome

The page's fixed frame, all presentational — `app.js` owns what is open and
which step is current.

| component            | class          | props                                                  | what it is                                   |
| -------------------- | -------------- | ------------------------------------------------------ | -------------------------------------------- |
| `TitleBar(props)`    | `.title-bar`   | `subtitle, theme, onToggleTheme`                       | 44px bar: `.app-mark`, `.title`, `.subtitle` path, theme `Switch` |
| `ProjectTabs(props)` | `.tabs-bar`    | `tabs, activeId, onSelect, onClose, onAdd, libraryOn, onLibrary` | the tab strip, a `.tab-add` "+", and a `.library-btn` apart at the right |
| `Stepper(props)`     | `.stepper`     | `active, done, disabled, onStep, trailing`             | the chain as `.step` buttons joined by `.step-link` hairlines |
| `StageHead(props)`   | `.stage-head`  | `title, count, folder, actions, children`              | the heading row every stage opens with       |

Inside them: `.tab` (a project tab — `.dot`, `.label`, `.close`; `.on` when
active), `.step` (a stepper step — `.step-dot` shows its number, a check when
`.done`, brand fill when `.on`), `.count` (a small status word), `.subtitle`
(a truncated folder path), and `.grow` (the flexible spacer that pushes actions
right).

## Cards and fields

The layout the extract stage and settings use: panels laid side by side.

| class          | what it is                                                          |
| -------------- | ------------------------------------------------------------------ |
| `.cards`       | the flex row that holds cards                                       |
| `.card`        | a bordered panel; `.wide` and `.solo` size it                       |
| `.card-label`  | a small uppercase panel caption                                    |
| `.fields`      | a grid of knobs, label above control, two or three to a row        |
| `.field`       | one stacked label+control; `.field.row` puts them side by side      |
| `.field-label` | the caption line, its value in bold mono on the right              |
| `.path`        | a chosen path or filename, dressed as a read-only field; `.placeholder` when empty |
| `.pills` / `.pill` | a segmented choice inside a card or panel                       |

## Stage content

### pick — the thumbnail grid

| class             | what it is                                                     |
| ----------------- | ------------------------------------------------------------- |
| `.grid`           | the thumbnail grid; cell size driven by the `--cell` variable |
| `.cell`           | one frame; `.selected` gets a blue border and a ✓, `.suggested` reveals its `.mark` |
| `.badge`          | the run + sharpness readout across the cell's foot (mono)     |
| `.mark`           | the `auto` badge on the frame a run would give up (brand)     |
| `.hint`           | the keyboard-shortcut line under the grid                     |

### edit — the workspace

The densest surface: `.edit-page` holds an `.edit-options` bar, an `.edit-body`
of a `.tool-rail`, the `.edit-viewport`, an `.edit-panel`, and a `.filmstrip`.

| class                        | what it is                                                    |
| ---------------------------- | ------------------------------------------------------------ |
| `.edit-options`              | the options bar that follows the current tool                |
| `.tool-name` / `.tool-glyph` | the active tool's name and its accented glyph                 |
| `.tool-rail` / `.tool`       | the vertical tool rail; `.tool.on` is active, `.tool-key` shows its shortcut; `.rail-sep` divides groups |
| `.edit-viewport`             | the checkerboard canvas area; `.hand` sets the grab cursor    |
| `.frame-wrap` / `canvas.pixels` | the frame, drawn pixel-perfect (`image-rendering: pixelated`) |
| `.brush-cursor`              | a ring showing the brush at its real size                    |
| `.hud` / `.hud-chip`         | corner overlays: frame name, size, `batch · N` (`.hud-chip.batch`) |
| `.zoom-box`                  | the zoom stepper with a `.fit` button and `.zoom-label`       |
| `.edit-panel`                | the right properties panel: `.panel-section`, `.panel-head` (+ `.panel-meta`), `.panel-body`, a sticky `.panel-foot` |
| `.history` / `.history-item` | the op list; `.on` is current, `.undone` is dimmed, `.dot` marks each |
| `.filmstrip` / `.film-tile`  | the frame strip; `.on` outlines the current, `.dim` fades others |
| `.keyed-mark` / `.tile-check` / `.tile-num` | a keyed ✓, a batch checkbox, and the index on each film tile |

### pack — the sheet preview

| class          | what it is                                                        |
| -------------- | ---------------------------------------------------------------- |
| `.stats`       | the line describing the sheet (sprite count, shape, dimensions)  |
| `.occupancy`   | the fill bar showing how much of the sheet is sprite (brand)     |
| `.checker`     | the composed sheet on a checkerboard, recomposed for every knob  |

### animate — the player and sequence strip

| class                | what it is                                                   |
| -------------------- | ----------------------------------------------------------- |
| `.player`            | the playback frame and its `.controls` (prev / count / next) |
| `.strip`             | the sequence strip: one tile per played position            |
| `.tile`              | a played position; `.now` is where the player is            |
| `.tile .times`       | the `×N` repeat badge (brand)                                |
| `.tile .bar` / `.step-btn` | the −/+ that set a source frame's repeat count        |

## Overlays and feedback

| component / class     | what it is                                                       |
| --------------------- | --------------------------------------------------------------- |
| `Lightbox(props)`     | `.lightbox` — a full-viewport frame over a `--scrim`; `src, caption, step, onToggle, onClose`; arrows step, space picks, escape closes |
| `.dialog-scrim` / `.dialog` | a centred card over a scrim, with `.dialog-header`, `.dialog-body`, `.dialog-footer` — the gallery preview and settings use it |
| `.snackbar`           | the one banner, bottom-centre, reached through `useBanner()`; `.error` fills `--accent-danger` |
| `.note` inside `.notes` | an advisory line, the page's spelling of a CLI `note:` hint    |
| `.jstrip` | the status strip along the bottom for a job running (or failed) off its own stage; `.bad` for a failure kept until dismissed |
| `.dd` / `.dd-list` | the box and popover list behind `Select`, `Combo` and `NumberField`; the list opens under the box, `.hi` marks the keyboard row, `.on` the chosen one |
| `.job` | a stage's panel for its running job: `.job-head`, `.phases` / `.phase` (`.done`, `.live`), `.segs` / `.seg` (`.ok`, `.fail`, `.run`), `.job-stats`; `.err` for a job that ended badly |
| `.rprompt` / `.rtile` / `.rbox` | one row per prompt with a tile per image (`.done`, `.running`, `.failed`); `.stepbar` shows the sampler's step |

## States

| class           | what it is                                                       |
| --------------- | --------------------------------------------------------------- |
| `.empty`        | an inline empty message inside a stage or card                   |
| `.empty-state`  | the whole-area "nothing open" state, centred                     |
| `.hint`         | a faint helper line (shortcuts, guidance)                        |
| `.placeholder`  | the muted variant of a `.path` or `.checker` awaiting input      |

## Shared typographic tags

| class         | what it is                                                        |
| ------------- | ---------------------------------------------------------------- |
| `.tag-label`  | uppercase + tracking for short fixed-vocabulary labels           |
| `.kind-badge` | the gallery's classification chip; `.missing` recolours it danger|
| `.value` / `.value-chip` | mono numeric readouts beside a control              |
