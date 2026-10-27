# Workbench components

Every shared component and element the workbench UI is built from, with its
class, its props where it is a real preact component, its states, and where it
is used. A section's own classes are named by their prefix
([Section namespaces](#section-namespaces)) and described in its
[`../spec/sections/`](../spec/sections/) spec.
This is the catalogue; [`README.md`](README.md) is the system it obeys,
[`patterns.md`](patterns.md) how the pieces are put together, and
[`reference.html`](reference.html) draws them with the live stylesheet.

The source of truth is asset-workbench's live code, `ui/static/style.css` for the
classes and `ui/` and `shared/` for the components; sprite-workbench's stages
keep their own `style.css` for the build steps. Where a name below is a preact
export it is written `Name(props)`; where it is CSS only it is written as its
selector. Which component to reach for is
[`../spec/component-catalog.md`](../spec/component-catalog.md)'s job.

This catalogue describes the classes; the values they reach for are in
[`foundations/colour.md`](foundations/colour.md) and the other foundations.

## How a stage is built

A stage is a column: a `.stage-head` heading row, an optional `.knobs` row
closed by a hairline, then its content. The two fixed bars above every stage —
the `.title-bar` and the `.tabs-bar`, both the window's full width and shown in
every place — plus the places rail (`.places`) under them and the `.stepper`
belong to the page shell (asset-workbench's `app.js`), not the stage.

```
.title-bar     anvil mark · smidja studio · jobs · activity · log · ComfyUI · dark mode · settings (44px, fixed)
.tabs-bar      project tabs · + open ▾ (projects only)            (fixed, full width, every place)
.places | ...  the rail down the left edge; beside it, in projects only:
.stepper       pipeline — prompts — render — gallery, or pick — edit — sheet — scene (the half shown)
.stage-head    stage title · count · folder · actions
.knobs         the stage's inline controls
<content>      the grid / workspace / player the stage is about
```

## Primitives — the knob row

The inline controls pick, pack and animate share. Each is a `<label>` pairing a
caption with its control, laid out by `.knob`. Sliders and range inputs take
`--accent-info` in these rows; in the edit workspace they take `--accent-brand`.

| component            | class           | props                                                                      | notes                                                                                                                                                                                                               |
| -------------------- | --------------- | -------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `Switch(props)`      | `.switch`       | `label, title, checked, onChange`                                          | on/off; track fills `--accent-info` when checked                                                                                                                                                                    |
| `Slider(props)`      | `.knob` + range | `label, title, min, max, value, onInput`                                   | trailing `.value` reads it back in mono                                                                                                                                                                             |
| `Select(props)`      | `.dd-box`       | `label, title, value, options, onChange, disabled, searchable`             | asset-workbench: a custom list; an option is `"a"`, `["a", "Label", "description"]` or `{value, label, desc}`; sprite-workbench uses the same copy (`controls.js`)                                                  |
| `Combo(props)`       | `.dd-box.combo` | `label, title, value, options, placeholder, onInput`                       | asset-workbench: type anything, or pick a suggestion; a typed name off the list is tagged `custom`                                                                                                                  |
| `NumberField(props)` | `.dd-box.num`   | `label, title, value, min, max, step, unit, stepper, placeholder, onInput` | asset-workbench: − / + steppers (↑ ↓, Shift for ×10), clamps to min/max on blur, shows the limit when out of range; `stepper=${false}` for a typed value like a seed. sprite-workbench: the same copy   , 6em, mono |
| `TextField(props)`   | `.select.text`  | `label, title, value, placeholder, onInput`                                | 12em wide, e.g. a `WxH` field                                                                                                                                                                                       |

### Select, Combo and NumberField (asset-workbench)

asset-workbench replaces the native select and number input with themed versions
that keep the same props and the same `e.currentTarget.value` change shape, so a
stage reads the value exactly as before. Each is a `.knob` (`.knob-label` + a
`.dd`). `SelectBox` and `ComboBox` are the bare controls for a form that lays out
its own label, as the settings dialog does.

| piece                  | what it does                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                    |
| ---------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `Select` / `SelectBox` | a `role=combobox` button that opens a list. `options` are strings, `[value, label, description]`, or `{value, label, desc, detail, search}` (`detail` a second line, `search` hidden words it is found by). Past 8 options, or with `searchable`, the list opens with a search field. ↑ ↓ Home End move, Enter / Space pick, Esc closes, typing jumps to a match. The chosen row has a brand checkmark. `SelectBox` also takes `variant="chip"` (a filter-bar `.fchip` trigger), `placeholder` and `className`. |
| `Combo` / `ComboBox`   | a text field with suggestions: what is typed is the value. It filters as you type and highlights the match in brand; the chevron (a separate target, `.dd-chev.split`) lists everything. A value not on the list gets a `custom` tag (`.dd-tag`) while the list is closed.                                                                                                                                                                                                                                      |
| `NumberField`          | `.dd-box.num`: − and + steppers (`.num-btn`, dimmed at a limit), a centred mono value, an optional `unit`. ↑ ↓ step, Shift ↑ ↓ step by ten. Typed text is clamped to `min`/`max` and rounded to the step's decimals on blur. Out of range shows "must be 1 to 64" in `.dd-err` under the box. `stepper={false}` gives a plain left-aligned mono field (a seed).                                                                                                                                                 |
| `TARGET_MODELS`        | the shared option list for the prompt format (`qwen`, `h3`) used by the prompts stage and the settings dialog.                                                                                                                                                                                                                                                                                                                                                                                                  |

States: resting, hover (border → `--border-input`), focus (the app's 2px
`--accent-info` outline), open (same outline), error (`--accent-danger`),
disabled (`opacity: .4`). The list is `.dd-list`, fixed to the window and placed
from its box: under it, or over it when there is more room above, as wide as its
widest option up to 420px, and as tall as the room allows up to 320px, scrolling.
A scrolling dialog cannot clip it. Rows are `.dd-opt` (`.dd-hi` highlighted, `.on`
chosen, `.two` with a `.dd-detail` line) with `.dd-label` and a mono `.dd-desc`;
`.dd-search` is the sticky search field and `.dd-empty` the no-match line. When to
use which, and the contract they keep, is [`../spec/ui-components.md`](../spec/ui-components.md).

## Primitives — the option strip

The compact controls the edit workspace's `.edit-options` bar uses. Denser than
the knob row: smaller type, a chip readout, range inputs at 70px.

| component           | class         | props                                   | notes                                     |
| ------------------- | ------------- | --------------------------------------- | ----------------------------------------- |
| `Slider` (`option`) | `.option`     | `label, min, max, value, unit, onInput` | value shown in a `ValueChip`, with `unit` |
| `ValueChip(props)`  | `.value-chip` | `children`                              | a bordered mono readout, right-aligned    |

## Buttons

One button element, three weights. Only one `.filled` per stage — the action
that matters (save the picks, the sheet, the animation).

| class           | role                                     | look                                          |
| --------------- | ---------------------------------------- | --------------------------------------------- |
| `.btn.filled`   | the one primary action per stage         | `--accent-brand` fill, `--accent-brand-text`  |
| `.btn.tonal`    | secondary action                         | raised surface, `--border-strong`, weight 500 |
| `.btn.text`     | tertiary action                          | transparent, secondary text                   |
| `.btn.stacked`  | a button with a `<small>` second line    | column layout, e.g. a labelled save           |
| `.btn.small`    | a tighter square-ish button              | 6px padding, centred                          |
| `.btn.tonal.on` | a tonal button in a pressed/active state | brand border, primary text                    |
| `.btn:disabled` | any disabled button                      | `opacity: .4`                                 |

Related single-purpose buttons: `.icon-btn` (a bare icon), `.square-btn` (a
26px bordered icon button), `.color-box` (`ColorBox`'s swatch; its picker is a
`.dd-list.color-pop`), and `.pills` (sprite-workbench's `Pills`, a `Segmented` with a caption row).

## Chrome

The page's fixed frame, drawn in asset-workbench's `app.js`, which owns what is
open and which step is current. The build stages' pages open with
sprite-workbench's `StageHead` (`chrome.js`); asset-workbench's steps write a
`.stage-head` row, and its places open with a `PageHead` (`ui/page_head.js`).

| component / class  | class         | props                                                   | what it is                                                                                                |
| ------------------ | ------------- | ------------------------------------------------------- | --------------------------------------------------------------------------------------------------------- |
| the title bar      | `.title-bar`  | —                                                       | 44px bar: `.app-mark` (the anvil, `logo.svg`), `.title` (smidja studio), `.subtitle` path, dark-mode moon |
| the project tabs   | `.tabs-bar`   | —                                                       | the tabs, then `.tab-open` (+ open ▾), under the title bar                                                |
| `Stepper(props)`   | `.stepper`    | `active, done, disabled, onStep, why, notes, attention` | the steps as `.step` buttons joined by `.step-link` hairlines                                             |
| `StageHead(props)` | `.stage-head` | `title, count, folder, actions, children`               | the heading row every stage opens with                                                                    |

Inside them: `.tab` (a project tab — `.dot`, `.label`, `.close`; `.on` when
active), `.step` (a stepper step — `.step-dot` shows its number, a check when
`.done`, brand fill when `.on`), `.count` (a small status word), `.subtitle`
(a truncated folder path), and `.grow` (the flexible spacer that pushes actions
right).

## Shared controls added with the component catalogue (asset-workbench)

| component (file)                                   | class                                                                                                                                                                                                                                                                              | notes                                                                                                                                                                                                                                                                                                                                                        |
| -------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `Segmented(props)` (`ui/components.js`)            | `.fseg`                                                                                                                                                                                                                                                                            | the option strip's two-to-four-views group; `wide`, `className`, per-option `disabled`; an option may be an icon, named by its `title`                                                                                                                                                                                                                       |
| `Check(props)` (`ui/components.js`)                | `.check-row`                                                                                                                                                                                                                                                                       | a visible native tick box for choosing rows; `title`, `disabled` (the board's sentence dialog: one row per note)                                                                                                                                                                                                                                             |
| `ImageTile(props)` (`shared/imagetile.js`)         | `.gallery-tile`, `.rtile`                                                                                                                                                                                                                                                          | one thumbnail card (card or `compact`); an action is drawn only when its handler is passed                                                                                                                                                                                                                                                                   |
| `Media(props)` (`shared/media.js`)                 | `.lbx-img`, `.cmp-img`, `.lbx-audio`                                                                                                                                                                                                                                               | a picture, clip or track at size, for the lightbox and compare                                                                                                                                                                                                                                                                                               |
| `EmptyState(props)` (`ui/empty.js`)                | `.empty-state`, `.empty-glyph`, `.empty-inline`, `.empty-icon`, `.needs`                                                                                                                                                                                                           | a page's empty state, centred with the place's icon in a dashed square; `inline` a section's, icon at left; `needs` tinted warn                                                                                                                                                                                                                              |
| `Loading(props)` (`ui/empty.js`)                   | `.loading`, `.loading-line`, `.loading-slot`, `.load-ring`                                                                                                                                                                                                                         | a ring and what is read, after 250 ms: centred on a page, left-aligned inline, or in a slot's box                                                                                                                                                                                                                                                            |
| `EmptySlot(props)` (`ui/empty.js`)                 | `.empty-slot`, `.small`                                                                                                                                                                                                                                                            | a dashed box at its picture's size, the icon of what goes in and a word                                                                                                                                                                                                                                                                                      |
| `NoMatch(props)` (`ui/empty.js`)                   | `.no-match` on an `EmptyState`                                                                                                                                                                                                                                                     | a search or filters hide everything: what hid it, and the way back                                                                                                                                                                                                                                                                                           |
| `PageHead(props)` (`ui/page_head.js`)              | `.page-head`, `.page-head-top`, `.page-head-tools`                                                                                                                                                                                                                                 | a place's or catalog page's head on two lines: title, count, hint; then its tools (34px in the catalog)                                                                                                                                                                                                                                                      |
| `Facts(props)` (`ui/facts.js`)                     | `.facts`, `.fact` (`.wide`)                                                                                                                                                                                                                                                        | facts about one thing: a small upper-case grey term above its value, in columns                                                                                                                                                                                                                                                                              |
| `Drawer(props)` (`ui/drawer.js`)                   | `.cat-drawer` (`.wide`, `.bottom`), `.drawer-title`, `.drawer-scrim`                                                                                                                                                                                                               | the side drawer, min(440px, 100%); with `scrim` it slides in over a lightly dimmed page that still takes clicks; `actions` sit in the head beside close; `size="wide"` min(760px, 100%) (unused today); `side="bottom"` (`.bottom`) a sheet over the lower 68% of its page (at most 760px), rounded at the top, rising (`sheet-in`): the board page's editor |
| `PromptRow(props)` (`shared/prompt_row.js`)        | `.srow`, `.srow-card`, `.srow-thumb`, `.srow-main`, `.srow-title`, `.srow-text`                                                                                                                                                                                                    | a saved prompt as a card: the newest image kept with it (an empty dashed square without one), text, tags, meta                                                                                                                                                                                                                                               |
| `TabStrip(props)` (`ui/tab_strip.js`)              | `.run-tabs`, `.run-tab`, `.rt-name`, `.rt-count`, `.rt-open`                                                                                                                                                                                                                       | tabs with a name, a word and a count, the active one underlined in `--kind`; generate's runs and the board's boards                                                                                                                                                                                                                                          |
| `Chip`, `ChipGroup` (`ui/chip.js`)                 | `.fchip`, `.tag-chip`                                                                                                                                                                                                                                                              | a filter or choice chip, alone or as a radio / tab group                                                                                                                                                                                                                                                                                                     |
| `ContextMenu(props)` (`ui/components.js`)          | `.dd-list.ctx-menu`, `.ctx-head`, `.ctx-key`                                                                                                                                                                                                                                       | a right-click menu at the pointer; an item's `desc` is a second line, its `key` at the right                                                                                                                                                                                                                                                                 |
| `OptionCards(props)` (`ui/options.js`)             | `.opt-cards` (`.grid`), `.opt-card` (`.art`), `.opt-dot`, `.opt-art`                                                                                                                                                                                                               | a choice of a few options, each a card with a line saying what it does; `art` draws a picture above (theme swatches)                                                                                                                                                                                                                                         |
| `SettingRow`, `SettingGroup` (`ui/setting_row.js`) | `.set-group` (`-title`), `.set-row`, `.set-row-name`, `.set-row-hint`, `.set-row-control`, `.set-row-warn`                                                                                                                                                                         | one setting in a rounded group: name and hint at the left, the control at the right, saved ✓ and the reason; a warn line that refuses nothing; a group's title over its rows                                                                                                                                                                                 |
| the settings side list (`panels/settings.js`)      | `.settings-nav`, `.set-nav-it` (`.dim`), `.set-nav-name`, `.set-nav-dot` (`.ok` `.err` `.testing`), `.set-nav-hits`, `.set-head` (`-icon`, `-words`, `-tools`), `.set-found-head`, `.set-row-crumb`, `.set-row-words`, `.set-row-error`, `.set-problem`, `.set-quiet`, `.set-foot` | a vertical `Tabs` of sections under group heads, each with a status dot and the search's hit count; a section's head (icon tile, name over purpose, tools); the search's hits under a crumb                                                                                                                                                                  |
| settings' own fields                               | `.set-input-end`, `.conn`, `.set-stored`, `.set-folder-foot`, `.set-browse`, `.set-providers`, `.set-themes`, `.set-dark`, `.ta-*`                                                                                                                                                 | a field with its connection's state at its end; a stored key as a pill; FolderField's foot; LLM providers as `OptionCards`; theme cards (`.ta-*`, the preview drawn in the theme's own colours) beside the dark mode switch                                                                                                                                  |
| knob rows (`panels/settings.js`)                   | `.set-knob`, ↺                                                                                                                                                                                                                                                                     | settings › behaviour: a `SettingRow` per knob, the control its kind implies (a `NumberField` with its unit, `Switch`, `Segmented` or `SelectBox`, two `NumberField`s for a size) at 132px, ↺ back to the default                                                                                                                                             |
| `KeyHints(props)` (`ui/components.js`)             | `.key-hints` (`.quiet`), `.bulk-dock`                                                                                                                                                                                                                                              | the view's keys as `kbd` + words, a sticky band at the page's foot; `scope`, `only`, `lead` read the keymap as bound now; with the knob `shell.hints` off it is `.quiet`, carrying only its `dock` (the floating selection bar, `.bulk-dock`)                                                                                                                |
| `KeyCapture` (`ui/key_capture.js`)                 | `.key-capture` (`.capturing`, `.fixed`), `.key-capture-wait`, `.set-keys`                                                                                                                                                                                                          | a key as a button in settings › keys: its chord in mono; blue-ringed while it waits for the new keys; dashed and greyed with a lock when fixed                                                                                                                                                                                                               |
| `NavRail(props)` (`ui/nav_rail.js`)                | `.places`, `.place`, `.place-head`, `.place-label`, `.place-badge`                                                                                                                                                                                                                 | the places rail, drawn from `lib/nav.json`                                                                                                                                                                                                                                                                                                                   |
| `BoardDock` (`panels/board_dock.js`)               | `.bd-dock`, `.bd-dock-adds`, `.bd-dock-zoom`                                                                                                                                                                                                                                       | the board's adds and zoom, floating at the canvas' foot                                                                                                                                                                                                                                                                                                      |

The board's own pieces are under [The board](#the-board-asset-workbench).

Every one of them is described, with props, in [`../spec/component-catalog.md`](../spec/component-catalog.md).

## Cards and fields

The layout the extract stage and settings use: panels laid side by side.

| class         | what it is                                                                         |
| ------------- | ---------------------------------------------------------------------------------- |
| `.cards`      | the flex row that holds cards                                                      |
| `.card`       | a bordered panel; `.wide` sizes it                                                 |
| `.card-label` | a small uppercase panel caption                                                    |
| `.fields`     | a grid of knobs, label above control, two or three to a row                        |
| `.field`      | one stacked label+control; `.field.row` puts them side by side                     |
| `.path`       | a chosen path or filename, dressed as a read-only field; `.placeholder` when empty |
| `.pills`      | a segmented choice inside a card or panel (sprite-workbench)                       |

## Stage content

### pick — the thumbnail grid

| class                              | what it is                                                                                                                                                                                                                                |
| ---------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `.grid`                            | the thumbnail grid; cell size driven by the `--cell` variable                                                                                                                                                                             |
| `.cell`                            | one frame; `.selected` gets a blue border and a ✓, `.suggested` reveals its `.mark`                                                                                                                                                       |
| `.run-a` / `.run-b`                | on a `.cell`: alternate runs, told apart by the strip along the cell's foot                                                                                                                                                               |
| `.badge`                           | the run + sharpness readout across the cell's foot (mono), shown on hover or focus                                                                                                                                                        |
| `.mark`                            | a brand ring on a suggested frame that is not picked                                                                                                                                                                                      |
| `.grouping-toggle` / `.knobs-more` | the run-grouping summary button, and the knob line it opens                                                                                                                                                                               |
| `.size-chip` / `.size-note`        | how tall the character is: a mono chip (`.warn` past the band, `.ok`, `.filter` a toggle) on the header, a cell's `.size-badge` and a tray pick's `.pick-drift`; the note above the grid with its off-size filter and "normalise on save" |
| `.picks-tray`                      | the tray pinned to the page's foot: `.pick-chip`s (a `.pick-thumb` and its `.pick-drop` ×), the `.picks-play` loop, `.picks-save`                                                                                                         |

### edit — the workspace

The densest surface: `.edit-page` holds an `.edit-options` bar, an `.edit-body`
of a `.tool-rail`, the `.edit-viewport`, an `.edit-panel`, and a `.filmstrip`.

| class                                                        | what it is                                                                                                                                                                                                   |
| ------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `.edit-options`                                              | the options bar that follows the current tool                                                                                                                                                                |
| `.tool-name` / `.tool-glyph`                                 | the active tool's name and its accented glyph                                                                                                                                                                |
| `.tool-rail` / `.tool`                                       | the vertical tool rail; `.tool.on` is active, `.tool-key` shows its shortcut; `.rail-sep` divides groups                                                                                                     |
| `.edit-viewport`                                             | the checkerboard canvas area; `.hand` sets the grab cursor                                                                                                                                                   |
| `.frame-wrap` / `canvas.pixels`                              | the frame, drawn pixel-perfect (`image-rendering: pixelated`)                                                                                                                                                |
| `.brush-cursor`                                              | a ring showing the brush at its real size                                                                                                                                                                    |
| `.hud` / `.hud-chip`                                         | corner overlays: frame name, size, `batch · N` (`.hud-chip.batch`); `.saved-size` is a button opening panel's size                                                                                           |
| `.brush-cursor.pixel`                                        | the pencil's and picker's pointer: a square on the pixel it acts on                                                                                                                                          |
| `.pixel-grid` / `--grid-line`                                | the lines between pixels over the frame, drawn from 8× zoom; the token is stage-only, one value a theme                                                                                                      |
| `.hud-chip.readout` / `.readout-swatch`                      | the pixel under the pointer: x, y and its colour                                                                                                                                                             |
| `.zoom-box`                                                  | the zoom stepper with `.fit` and `1:1` buttons, a `.gridtoggle` (`.on` when the grid shows) and `.zoom-label`                                                                                                |
| `.edit-panel`                                                | the right properties panel: `.panel-section`, `.panel-head` (+ `.panel-meta`), `.panel-body`, a sticky `.panel-foot`                                                                                         |
| `.fold` / `.fold-head` / `.fold-sum`                         | a panel section that folds: the head is a button, its summary says what the section is set to; one open at a time                                                                                            |
| `.fold-more`                                                 | the disclosure for a section's seldom-touched knobs, naming them                                                                                                                                             |
| `.knob-row`                                                  | a panel knob on one row: `.row-label`, the control, `.row-value`; `.pill-row` for a label and its `.pills`                                                                                                   |
| `.action-row` / `.btn.square`                                | a section's main button with icon buttons beside it                                                                                                                                                          |
| `.history` / `.history-item`                                 | the op list; `.on` is current, `.undone` is dimmed, `.dot` marks each                                                                                                                                        |
| `.filmstrip` / `.film-tile`                                  | the frame strip; `.on` outlines the current, `.dim` fades others                                                                                                                                             |
| `.height-bars` / `.hb-bar`                                   | the character section's bars: one per frame against the dashed median and its band; `.off` is amber, `.hb-active` outlines the frame in view                                                                 |
| `.size-guides` / `.guide` / `.guide-box`                     | the lines over the canvas with *guides* on: the set's median, the foot line and the frame's character box                                                                                                    |
| `.size-strip` / `.size-bars`                                 | the set's character heights over the filmstrip (`.warn` with frames off size, `.off` for a set that is not a character): the bars, median and count chips, guides / measure checks, report and normalise     |
| `.film-height`                                               | a frame's character height on its film tile; `.film-tile.off` makes it amber                                                                                                                                 |
| `.anchor-layer` / `.anchor-chips`                            | the anchors tool's marks over the frame: `.mark-box.hurt` solid green (can be hit), `.hit` dashed amber (hits), a white crosshair for the pivot, amber diamonds for points; chips beside them placed by zoom |
| `.mark-handle` / `.mark-ring` / `.mark-lasso` / `.lasso-pop` | polygon corners, the ring that closes it, the dotted freehand loop, and the popover with the simplify slider                                                                                                 |
| `.film-marks`                                                | ◆ on a film tile whose frame carries anchors (`.on` green), ◇ when it does not                                                                                                                               |
| `.mark-list` / `.mark-row` / `.mark-pick` / `.mark-x`        | the anchors fold's list of the frame's marks, the selected row (`.on`) lit as on the canvas, a dimmed `.ghost` row for a named point not placed here                                                         |
| `.mark-block` / `.mark-fields`                               | the inspector under the list: the fields of the selected mark only                                                                                                                                           |
| `.data-table` / `.frame-data`                                | pack's data view: a row per frame of rect, pivot, boxes and points                                                                                                                                           |
| `.keyed-mark` / `.tile-check` / `.tile-num`                  | a keyed ✓, a batch checkbox, and the index on each film tile                                                                                                                                                 |

### pack — the sheet preview

| class        | what it is                                                      |
| ------------ | --------------------------------------------------------------- |
| `.stats`     | the line describing the sheet (sprite count, shape, dimensions) |
| `.occupancy` | the fill bar showing how much of the sheet is sprite (brand)    |
| `.checker`   | the composed sheet on a checkerboard, recomposed for every knob |

### animate — the player and sequence strip

| class                      | what it is                                                   |
| -------------------------- | ------------------------------------------------------------ |
| `.player`                  | the playback frame and its `.controls` (prev / count / next) |
| `.strip`                   | the sequence strip: one tile per played position             |
| `.tile`                    | a played position; `.now` is where the player is             |
| `.tile .times`             | the `×N` repeat badge (brand)                                |
| `.tile .bar` / `.step-btn` | the −/+ that set a source frame's repeat count               |

## Overlays and feedback

| component / class                   | what it is                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                             |
| ----------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `Lightbox(props)`                   | `.lightbox` — a full-viewport frame over a `--scrim`; `src, caption, step, onToggle, onClose`; arrows step, space picks, escape closes                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                 |
| `Lightbox(props)` (asset-workbench) | `.lbx-scrim` — the enlarge view: `.lbx-stage` with the full image and `.lbx-nav` arrows, and a 360px `.lbx-panel`: a header holding the title, star, `OpenIn` (programs only; which are offered is set in settings › programs), the `ItemMenu` (open full file, make character…, a red remove… last) and close, then `Tabs` over one part at a time (details: tags, keep, prompt, negative prompt and a two-column `.lbx-params` list, `not recorded` in `--text-tertiary`; history; more like this, each only when the caller can fill it); `items, index, onIndex, onClose, onKeep, kept`. Stacks under 760px. `RenderLightbox` looks items up by id. Entry tiles carry `.lbx-open`. |
| `Dialog(props)` (`ui/dialog.js`)    | the shell every `.dialog-scrim` / `.dialog` below is drawn with: `label` (accessible name), `size` (`small` 480 × auto, `medium` 880 and `large` 1120 at one height on every tab), `className`, `scrimClass`, `locked`, `role`. Owns the scrim click and Escape; the innermost open dialog answers Escape                                                                                                                                                                                                                                                                                                                                                                              |
| `.dialog-scrim` / `.dialog`         | a centred card over a scrim, with `.dialog-header`, `.dialog-body`, `.dialog-footer` — the gallery preview and settings use it                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                         |
| `ConfirmDialog(props)`              | a `.dialog` asking once before something that cannot be undone; `.dialog-scrim.confirm` sits above the viewer, Enter answers yes, Esc no                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                               |
| `.toast`                            | the toasts under the title bar, top centre (`.toasts > .toast`, reached through `useBanner()`): `.info`, `.done`, `.warn`, `.error` (kept until its ×), an icon, the text, `.toast-count` ×N, an action and a dismiss; past three, `.toast-more`                                                                                                                                                                                                                                                                                                                                                                                                                                       |
| `.note` inside `.notes`             | an advisory line, the page's spelling of a CLI `note:` hint                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                            |
| `.jstrip`                           | one job's line in the title bar's jobs popover (`.jobs-pop`); `.bad` for a failure kept until dismissed                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                |
| `MenuButton(props)`                 | a button that opens a list of actions, not a value to choose: `label, title, items, onPick, disabled, className, icon`. An item is `{id, label, desc, danger, disabled, mark, on}` or `"divider"`; `mark` is a short tag drawn before the label (`.dd-mark`, an editor's initials) and `on` ticks the item used last, which is where the list opens. With `icon` the trigger is a bare `.icon-btn` named by `label`. Used by the set bar and by the open-in icon                                                                                                                                                                                                                       |
| `OpenIn(props)`                     | `.open-in` (shared/open_in.js): the icon on a tile, a pick frame or the viewer's foot that starts Aseprite, Clip Studio Paint or Photoshop on a copy of the image; `target, wide`. None found: nothing is drawn. One found: the icon opens it. Several: a `MenuButton` of them. `.cell-open` places it in a pick frame's corner, shown on hover or focus                                                                                                                                                                                                                                                                                                                               |
| `.prog-table` / `.prog-row`         | settings › programs (`panels/editors.js`): one table, a row per program: `.dd-mark`, `.prog-name`, `.prog-path` in mono ("not found" in the UI face), a `Switch` to offer it in the open-in menus and a ⋯ `MenuButton`; `.missing` rows quieter, with a `.prog-choose` `FolderField` under the row while its program is being chosen                                                                                                                                                                                                                                                                                                                                                   |
| `.dd` / `.dd-list`                  | the box and popover list behind `Select`, `Combo` and `NumberField`; the list is fixed to the window and opens under the box or over it, `.dd-hi` marks the one highlighted row (pointer and keyboard share it), `.on` the chosen one                                                                                                                                                                                                                                                                                                                                                                                                                                                  |
| `.job`                              | a stage's panel for its running job: `.job-head`, `.phases` / `.phase` (`.done`, `.live`), `.segs` / `.seg` (`.ok`, `.fail`, `.run`), `.job-stats`; `.err` for a job that ended badly                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                  |
| `.rprompt` / `.rtile` / `.rbox`     | one row per prompt with a tile per image (`.done`, `.running`, `.failed`); `.stepbar` shows the sampler's step                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                         |

## Job panels and the jobs pill (asset-workbench)

Drawn by `jobpanel.js`, fed by the job state `progress.js` polls (`GET
/progress/{id}`: a phase, one item per prompt or image, elapsed time). The stage
that started a job renders it; `useJob(stage)` returns it and tells the provider
that stage is on screen, so its line leaves the title bar's jobs pill.

| class                                        | what it is                                                                                                                                                                                                                                                                                             |
| -------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `.job`                                       | the panel: `.job-head` (spinner `.jspin`, `.job-title`, its controls), then the stage-specific body. `.job.err` is a job that ended badly (danger fill and border), `.job.paused` a held render (warn border, `.jspin.still`), `.job.stopped` one stopped on purpose (neutral border).                 |
| `.split`                                     | a render's **stop** (`.btn.tonal.stopper`, stop now) joined to a `MenuButton` caret with the other ways to stop                                                                                                                                                                                        |
| `.phases` / `.phase`                         | the prompt run's phase chips: `.done` (ok), `.live` (info, pulsing dot), plain for waiting                                                                                                                                                                                                             |
| `.segs` / `.seg`                             | one segment per prompt or image: `.ok`, `.fail`, `.run` (pulses), `.hold` (its prompt held), `.abort` (interrupted, striped), `.skip` (not rendered), none for queued. `i.seg` is the legend swatch.                                                                                                   |
| `.job-line` / `.job-count`                   | a bar with its `n / total` readout                                                                                                                                                                                                                                                                     |
| `.job-stats` / `.job-stat`                   | the render panel's four readouts: image, prompt, elapsed, time left                                                                                                                                                                                                                                    |
| `.legend`                                    | the swatch legend under the render bar                                                                                                                                                                                                                                                                 |
| `.jlist` + `.prow.writing` / `.prow.waiting` | the streamed prompt rows: the one being written has a brand edge, a `.writing-tag` and a `.caret`; the rest are `.skel` shimmer placeholders                                                                                                                                                           |
| `.rlist` / `.rprompt`                        | one row per prompt while rendering (`.live` on the one running, `.held` on a paused prompt, `.dim` on one a stop left unstarted): `.rhead` with `.rrow` (its `.rchip` status, `.rchip.hold` when held, and the prompt's own pause/resume and stop `.icon-btn`s), `.rtext`, and `.rtiles`               |
| `.rtile` + `.rbox`                           | one image: `.rbox.done` shows the thumbnail, `.running` the node (`.rnode`) and sampler step (`.stepbar` + `.rstep`), `.failed` its error (`.rfail`), plain dashed for queued, `.held` (warn, dashed) while its prompt is held, `.aborted` (striped) when interrupted on purpose, `.skip` not rendered |
| `.job-error` / `.job-actions`                | the outcome banner's error text, its buttons ("start over", "keep these N")                                                                                                                                                                                                                            |
| `.jstrip`                                    | one running or failed job, listed in `.jobs-pop` under the title bar's `.jobs-pill` (a ring `.jobs-ring`, what it is, `done / total`, `+N`; `.bad` red for a problem, `.held` paused). `.jstrip-bar` / `.jstrip-fill` is its 4px bar, `.jstrip-detail` the counts                                      |
| `.waiting-list` / `.wlist` / `.wrow`         | the renders waiting behind the running one (`WaitingRenders`): number, what it is, when it was asked, and a way off the line                                                                                                                                                                           |
| `.waiting-note.held`                         | under the stepper after a restart: the line is paused, with what was left in it, **resume** and **clear the line**                                                                                                                                                                                     |

Components: `PromptsJob`, `PromptsOutcome` and `RenderJob` in `jobpanel.js`;
`ProgressProvider`, `useProgress()` (start a tracked request, with `{stage,
outcome}`), `useJob(stage)` and `useViewer(fn)` in `progress.js`. State colours
are fixed; see [Status and progress](foundations/interaction.md#status-colours).

## Pipeline kinds (asset-workbench)

What a ComfyUI pipeline makes, the same on every screen. `shared/pipeline_kind.js` holds
the words and icons; `style.css` holds one colour token per kind, `--kind-image` (blue),
`--kind-video` (violet), `--kind-audio` (teal) and `--kind-text` (grey), each with a
light-theme value.

| component / class     | what it is                                                                                                                                                                                                          |
| --------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `KindTag(props)`      | `.kind-tag.k-<kind>`: the kind as a small uppercase pill in its colour, with its icon; `type, title`                                                                                                                |
| `PipelineIcon(props)` | the kind's icon (image, film, audio lines, text lines) in `currentColor`; `type, size`                                                                                                                              |
| `.k-<kind>`           | sets `--kind` for anything inside, so `.k-icon` and a row's `.p-icon` take the kind's colour                                                                                                                        |
| `.outcome`            | the pipeline step's "what happens to what it makes": `.outcome-step` with `.ok` (happens, green), `.warn` (only another way, amber) or `.off` (dashed, cannot follow)                                               |
| `.step-kind`          | the stepper note under *pipeline*: the kind's `.k-icon` before the preset's name                                                                                                                                    |
| `MediaBadge(props)`   | `.media-badge.k-<media>`: a clip's or a track's icon on its thumbnail, filled in its kind's colour; `item` (nothing for a picture)                                                                                  |
| `.lbx-audio`          | the viewer's player for a track: the audio icon over an `<audio>`; a clip plays in a `video.lbx-img`                                                                                                                |
| `.shape`              | the pipeline step's "what one render is": a `.shape-icon` tile in the kind's colour, a `.shape-title`, and `.shape-fact`s (label, mono value, `.shape-source` node)                                                 |
| `.pkinds`             | a kind filter, a `.fseg` whose buttons take their kind's colour                                                                                                                                                     |
| `.tabstrip`           | `Tabs`: the tabs of a dialog (settings), the catalog (`.cat-tabs`) and a picker (`.pkr-tabs`), `.tabstrip-tab` with `.on` for the one shown and `.tabstrip-dot` for unsaved edits; left and right move between them |

## Likeness on renders (asset-workbench)

| class                      | what it is                                                                                                                                                                                                                           |
| -------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `.lk-check`                | the build hand-off sheet's "do they match" row: check button, describe pipeline `Select`, progress and stop                                                                                                                          |
| `.lk-same` / `.lk-differs` | a frame's verdict pill: same (ok green) or differs (warn amber), the latter followed by `.lk-reason` and **leave out**                                                                                                               |
| `.lk-summary` / `.lk-out`  | the summary line ("3 of 4 look like the same character · they agree on …") and the "N left out · put back" line                                                                                                                      |
| `.gallery-top`             | the gallery's header, sticky at the top of the work area (`.stuck` once the filters have scrolled away); `.gallery-top-more` is laid under it, over the tiles, holding the slim row and the selection bar                            |
| `.slim-filters`            | the folded filter row: `.slim-search`, a `.slim-chip` per filter in force with its clear button, "showing N of M", **all filters**                                                                                                   |
| `.cmp-scrim`, `.cmp-shell` | compare (`stages/gallery_compare.js`): a `Dialog` whose scrim and box fill the window; its `DialogHeader` holds the title, the side by side / overlaid `.fseg` and close                                                             |
| `.cmp-col`                 | one render in side-by-side compare: `.cmp-media`, `.cmp-prompt` (differing words in `<mark>`), `.cmp-actions`; `.focus` is the keyboard's column                                                                                     |
| `.cmp-stack`               | the overlaid view: `.cmp-layer` images stacked, `.cmp-split` the slider's line, `.diff` blended as a difference, `.cmp-tag` A / B                                                                                                    |
| `.gallery-sort`            | the gallery header's sort: a hint and a `SelectBox` (as rendered, newest, seed, prompt, starred, kept)                                                                                                                               |
| `.busy-badge`              | on a render's thumb when its border is not one flat colour, warn-coloured, its title the share off the main colour; `.busy-chip` filters to them                                                                                     |
| `.exp-contact`             | the export dialog's contact-sheet settings: columns and tile `NumberField`s and an "under each" `.fseg` (`.exp-caption`)                                                                                                             |
| `.looks` / `.look-group`   | the gallery's "by look" layout: a `.looks-tools` bar (pipeline, group again), then a section per group with a `.look-head` (`.look-name`, `.look-summary`, its actions) over the gallery's own tiles; `.later` for "not grouped yet" |
| `.looks-bar`               | the by-look layout before anything is grouped: a bar saying what one run will take (the ticked renders, else the first 32 shown) and its button, over the gallery's own tiles so the ticked ones can be seen and changed             |
| `.look-tag`                | a group's tag in its `.look-head`, a `.tag-chip` button ("# look-a"); clicked, it becomes a `.look-tag-input` that renames the tag on Enter                                                                                          |

## The catalog (asset-workbench)

`stages/catalog/`, styled in the `/* The catalog */` section of `style.css`. It reuses the shared
controls (`SelectBox`, `NumberField`, `TextField`, `Switch`, `TagEditor`, `.fseg`, `.fchip`, the dialog)
and adds only what a coverage view needs.

| class                                                                                                                                  | what                                                                                                                        |
| -------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------- |
| `.cat-nav`, `.cat-tabs`, `.cat-todo`                                                                                                   | the steps row in the catalog: its tabs (underline in `--accent-brand`, a count in `.n`) and the "to do" chip at the right   |
| `.cat-view`, `.cat-body`, `.cat-page`                                                                                                  | a tab's page; its head is a `PageHead` (every tool 34px), its empty state an `EmptyState`                                   |
| `.st` (`.missing` `.planned` `.wip` `.review` `.done` `.none`)                                                                         | a status as a word with a mark in front, no filled box; planned is a hollow mark, in progress a half one                    |
| `.sq`                                                                                                                                  | one square per direction, coloured like `.st`; a single-direction cell still draws one, so cells are one height             |
| `.av` (`.s` `.l`, `.av-1`..`.av-5`)                                                                                                    | the round mark of a character, area or asset, initials on one of six `--id-*` identity colours                              |
| `.ring`                                                                                                                                | how much of a row is approved, a conic ring from `--p`                                                                      |
| `.cat-mx-wrap`, `.cat-mx`, `.cat-r`, `.cat-who`, `.cat-cell`, `.cat-na`, `.cat-pct`, `.cat-legend`                                     | the matrix: a grid, rows 68px, cells 48px with a coloured left edge                                                         |
| `.cat-list-box`, `.cat-gh`, `.cat-gi`, `.cat-bg`, `.cat-at`, `.pri`                                                                    | lists on fixed column grids: a group header with a ring and a fold, the gap lines, backgrounds, assets                      |
| `.cat-drawer` (`-head`, `-body`, `-foot`)                                                                                              | the editor that opens over the right of the catalog; Escape closes it                                                       |
| `.cat-compass`, `.cat-dir`, `.cat-quick`, `.dot`                                                                                       | the direction picker: a compass around the character for 8, a plus for 4, a pair for 2, each square carrying its status dot |
| `.cat-field`, `.cat-grid2`, `.cat-grid3`, `.cat-notes`, `.fseg.wide`                                                                   | form layout: labels above, 36px controls, two or three columns                                                              |
| `.cat-link`, `.cat-linkname`, `.cat-linkthumb`                                                                                         | the one-line linked-file field with its 36px thumbnail                                                                      |
| `.pt` (`.none` `.broken`), `.pt-col`, `.pt-cap`, `.cat-portrait-row`                                                                   | the 240px portrait tile and its caption, beside the form                                                                    |
| `.bd` (`.star` `.star.off` `.big` `.kind`)                                                                                             | badges over a picture: the star (brand orange), full size, kind                                                             |
| `.avw`, `.av.ph`, `.mini`                                                                                                              | the round mark showing a portrait, with a small star                                                                        |
| `.pkr` (`.inline`, `.tiles-s` `.tiles-l`), `.pkr-top`, `.pkr-main`, `.pkr-scroll`, `.pkr-grp`, `.pkr-grid`, `.pkr-recent`, `.pkr-drop` | the picker body: tabs and size, filters, grouped grid beside the prompt pane                                                |
| `.ptile` (`.on` `.refused`), `.ptile-pick`, `.ptile-star`, `.ptile-n`, `.ptile-zoom`, `.ptile-cap`, `.ptile-mini`                      | the pick tile (`ImageTile pick`): picture, caption, star, chosen number, full-size button                                   |
| `.dialog.picker`, `.picker-body`, `.picker-foot`, `.pk-th`, `.pk-chosen`, `.pk-keys`                                                   | the picker's modal and its footer (chosen picture, keys)                                                                    |
| `.cat-split`, `.cat-list`, `.cat-main`, `.cat-item`, `.cat-form`                                                                       | a list beside a form or a table (characters, assets)                                                                        |
| `.cat-section`, `.cat-inline`, `.cat-rows`, `.cat-line`, `.cat-chips`, `.cat-confirm`                                                  | Setup's lists and inline forms, requirement chips, and the confirm bar before a destructive restore                         |
| `.cat-tree`, `.cat-node`, `.cat-nodebtn`                                                                                               | the asset-type tree                                                                                                         |
| `.cat-preview`                                                                                                                         | the monospace preview in the export dialog                                                                                  |
| `.game-export`, `.game-body`, `.game-side`, `.game-main`, `.game-table`, `.game-foot`                                                  | the game-assets export: options left, the sheets and `assets.json` right                                                    |

New tokens: `--accent-warn-bg` (dark `#3a311b`, light `#fbf0d6`), the companion the review status needed,
and `--id-0`..`--id-5`, the six identity colours of the round marks. The other four statuses use `--accent-danger`, `--text-secondary`, `--accent-info` and
`--accent-ok` with their existing backgrounds.

## The board (asset-workbench)

`panels/board*.js`, styled in the `/* ---- board place */` section of `style.css`. The board's
items, edges, bar, minimap and tabs are `bd-` classes described in
[`../spec/sections/board.md`](../spec/sections/board.md); the ones a pattern rests on are here.

| component / class                                                                                              | what it is                                                                                                                                                                                                                                                                                                                                                                                                          |
| -------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `PageCard` (`panels/board_page.js`): `.bd-page`, `-head`, `-title`, `-excerpt`, `-foot`                        | a page on the board as a document card: its icon, title (the first heading, or "untitled page") and words; the rendered text fading out under a mask; a foot of counts. Empty, an `EmptySlot` (`.bd-page-empty`); below 45% zoom, `.bd-page-small`, its title alone at 32px                                                                                                                                         |
| `PageEditor` (`panels/board_page.js`): `.bd-page-drawer`, `.bd-page-sheet`, `.bd-page-icon`, `.bd-page-name`   | the page written in a `Drawer side="bottom"`: the title field is the head (`.bd-page-name`, 16px, rewriting the first heading) with the facts under it; write · side by side · preview as an icon `Segmented` (`.bd-page-views`) in its `actions`; no foot                                                                                                                                                          |
| `.bd-page-tools`, `.bd-page-tool`, `.bd-page-sep`, `.bd-page-colour`                                           | the markdown row, `role=toolbar`: heading, bold, italic · list, to-do, quote · link a thing… (`MenuButton`), a `ColorBox`, what the page takes; the groups split by `.bd-page-sep`                                                                                                                                                                                                                                  |
| `.bd-page-write`, `.bd-page-edit`, `.bd-page-tone`, `.bd-page-text`, `.t-*`                                    | the text in a darker well: a transparent `<textarea>` (only its caret and selection drawn) over a layer (`.bd-page-tone`) drawing the same text with its marks toned down: `.t-mark` and `.t-done` tertiary, `.t-head`, `.t-strong` and `.t-em` primary, `.t-struck`, `.t-code`, `.t-link` in info, `.t-hex` underlined in its colour. Colour only, so both wrap alike; the well, not a ring, says it has the focus |
| `.bd-page-preview`, `.md` (`.md-h`, `.md-todo(s)`, `.md-link`, `.md-code`, `.md-swatch`)                       | rendered markdown (`lib/markdown.js`), as notes and the preview draw it: headings, live to-dos, `[[links]]` to things on the board, a `#hex` as a swatch                                                                                                                                                                                                                                                            |
| `.bd-hash-list`, `.bd-hash-chip`                                                                               | the board's colours under a page's caret after a `#`: a `.dd-list` placed in the well (absolute), the textarea its `combobox`                                                                                                                                                                                                                                                                                       |
| `SwatchSheet` (`panels/board_swatch.js`): `.bd-swatch-drawer`, `.bd-sw-rows`, `.bd-sw-row` (`.on`)             | a swatch's colours in a shorter `Drawer side="bottom"`: rows down 380px columns, the foot's *add a colour ▾* `MenuButton`                                                                                                                                                                                                                                                                                           |
| `.bd-sw-grip`, `.bd-sw-hex`, `.bd-sw-name`, `.bd-sw-row.dragging`, `.over`                                     | a colour's row: a grip to drag it by (`.dragging` the row held, `.over` where it goes), a `ColorBox`, its hex and name, ×                                                                                                                                                                                                                                                                                           |
| `.dialog.bd-make-dialog`, `.bd-make`, `.bd-make-row`, `.bd-make-pictures`                                      | the make dialogs (start from a sentence…, prompts…, character in the catalog…): a small `Dialog` at a width of their own, min(560px, 92vw)                                                                                                                                                                                                                                                                          |
| `.bd-sentence`, `.bd-count`, `.bd-start-list`, `.bd-start-row` (`.off`), `.bd-start-text`, `.bd-start-colours` | start from a sentence: the line and its count, then what the writer wrote as one panel of `Check` rows (a note per row, struck through when off) and the palette last, each colour pressed to stay                                                                                                                                                                                                                  |

## States

| class          | what it is                                                              |
| -------------- | ----------------------------------------------------------------------- |
| `.empty-state` | a page's empty state (`EmptyState`), centred; `.empty-inline` a panel's |
| `.hint`        | a faint helper line (shortcuts, guidance)                               |
| `.placeholder` | the muted variant of a `.path` or `.checker` awaiting input             |

## Shared typographic tags

| class                    | what it is                                                        |
| ------------------------ | ----------------------------------------------------------------- |
| `.kind-badge`            | the gallery's classification chip; `.missing` recolours it danger |
| `.value` / `.value-chip` | mono numeric readouts beside a control                            |

## Section namespaces

A section's classes share a prefix and stay inside its own part of the stylesheet, under a
comment naming its module. They are listed so a prefix is not taken twice; what each class does
is the section's spec.

| prefix                                                                   | belongs to                                                                                               |
| ------------------------------------------------------------------------ | -------------------------------------------------------------------------------------------------------- |
| `landing-`, `hero-`, `proj-`                                             | the landing page and its project cards (`stages/landing.js`)                                             |
| `activity-`, `ak-`, `rl-`                                                | the activity rail and its event kinds (`panels/activity.js`, `ui/activity.js`)                           |
| `log-`                                                                   | the log dock (`panels/log.js`)                                                                           |
| `cmdk-`                                                                  | the ctrl+K palette (`panels/command.js`)                                                                 |
| `set-`, `ta-`, `conn-`, `prog-`                                          | settings (`panels/settings.js`, `panels/editors.js`)                                                     |
| `browse-`                                                                | the folder and preset browser (`shared/folder_browser.js`)                                               |
| `src-`, `merge-`, `copy-`, `import-`                                     | a game's sources, merge, copy from another game, import (`shared/games.js`, `shared/copy_from_game.js`)  |
| `pipe-`, `pp-`, `pipes-`, `comfy-`                                       | the pipeline dialog, the pipelines table, the ComfyUI status                                             |
| `recipe-`, `render-`, `source-`, `palette-`, `char-`, `sweep-`, `regen-` | generate: the form and its bar, sources, palette, character, sweeps (`stages/generate*.js`)              |
| `own-`, `peditor-`, `song-`, `dsc-`, `pchat-`, `stale-`                  | the prompts step: own prompts, the editor, songs, describe, chat edit, render from the list              |
| `plib-`, `pbrowse-`, `pdetail-`, `pline-`                                | the prompts place and the library drawer (`panels/prompts_*.js`, `shared/prompt_parts.js`)               |
| `rf-`                                                                    | refine (`stages/refine_panel.js`)                                                                        |
| `group-`, `fbar-`, `tagedit-`, `likeness-`                               | the gallery by prompt, the filter bar, the tag editor, likeness                                          |
| `lib-`, `lineage-`, `hist-`                                              | the library place, its drawer's lineage, an item's history (`panels/library.js`, `shared/history.js`)    |
| `fs-`, `fsv-`                                                            | frame sets and the frame viewer (`panels/frame_sets.js`, `shared/frameviewer.js`)                        |
| `lbx-`, `clip-`, `track-`, `anim-`                                       | the viewer and the players (`shared/lightbox.js`, `clip_player.js`, `track_player.js`, `anim_play.js`)   |
| `handoff-`, `newer-`, `norm-`, `fedit-`, `assign-`, `dirs-`              | the build steps: the hand-off, newer renders, normalise, edit with Qwen, sheet slots, missing directions |
| `mc-`                                                                    | make character (`shared/character_dialog.js`)                                                            |
| `rot-`                                                                   | rotate: the compass of sides, the picks and the turnaround (`shared/rotate_dialog.js`)                   |
| `disk-`, `prune-`                                                        | the disk place and the prune sheet                                                                       |
| `cat-`, `pkr-`, `ptile-`                                                 | the catalog and the picker (above)                                                                       |
| `bd-`                                                                    | the board (above)                                                                                        |
| `lv-`                                                                    | levels (`panels/levels.js`, `stages/levels/`)                                                            |

sprite-workbench's stages keep their own, served under `.build-scope`: `compare-` (edit's
method compare), `shade-` (the pipette's nearby shades), `layer-`/`layers-` (edit's layers strip),
`selection-` (edit's selection), `picks-` (pick's tray), `sheet-` (pack's play view), `seam-`
(animate's loop seam), and compose's `cs-` (sources), `cp-` and `tl-` (attached layers and their
timeline).

## Class names

Component classes are namespaced by what they belong to: `dd-` for the select /
combo / number controls, `job` / `seg` / `rprompt` / `rtile` for progress,
`jstrip` for a job's line, `jobs-` for the title bar's pill, `cat-` for the
catalog, `bd-` for the board, `lv-` for levels. The older shared classes (`.keep`,
`.chip`, `.cap`, `.step`, `.tab`) have short generic names and are styled
globally, so a new component must not reuse one for something else. The select
list once did, with the activity rail's `.hi` (since gone), and inherited its layout.

When one page hosts another tool's pages whole (asset-workbench mounts
sprite-workbench's pick, edit, pack and animate), the guest's stylesheet is
served scoped under a wrapper class (`.build-scope`, `web/scopecss.py`) rather
than renamed, so its generic names cannot reach the host's elements. Its `:root`
token blocks stay global but weigh nothing, so the host's tokens win.
