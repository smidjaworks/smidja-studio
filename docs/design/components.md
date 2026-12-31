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
classes and `ui/` and `shared/` for the components; the build steps (pick, edit,
pack, animate, compose: `stages/build/`) add `build.css`, served under `.build-scope`. Where a name below is a preact
export it is written `Name(props)`; where it is CSS only it is written as its
selector. Which component to reach for is
[`../spec/component-catalog.md`](../spec/component-catalog.md)'s job.

This catalogue describes the classes; the values they reach for are in
[`foundations/colour.md`](foundations/colour.md) and the other foundations.

Its tables are not padded into columns, unlike the rest of the repo's: with cells this long, one
changed row rewrote the whole table in every diff.

## How a stage is built

A stage is a column: a `.stage-head` heading row, an optional `.knobs` row
closed by a hairline, then its content. The fixed bar above every stage, the
`.title-bar` (the window's full width, the game's name and menu in its middle, shown in
every place; no game tabs since ADR 0009), the places rail (`.places`) under it and the `.stepper`
belong to the page shell (asset-workbench's `app/`), not the stage.

```
.title-bar     anvil mark · smidja studio · game › place › step · jobs · history · log · dark mode · settings (44px, fixed)
.places | ...  the rail down the left edge; beside it, in projects only:
.stepper       pipeline — prompts — render (generate only; the frame places have none)
.stage-head    stage title · count · folder · actions
.knobs         the stage's inline controls
<content>      the grid / workspace / player the stage is about
```

## Primitives — the knob row

The inline controls pick, pack and animate share. Each is a `<label>` pairing a
caption with its control, laid out by `.knob`. Sliders and range inputs take
`--accent-info` in these rows; in the edit workspace they take `--accent-brand`.

| component | class | props | notes |
| --- | --- | --- | --- |
| `Switch(props)` | `.switch` (`.disabled`, `.locked`) | `label, title, checked, onChange, ariaLabel, disabled, locked` | on/off; track fills `--accent-info` when checked. `disabled`: track at .45, the label in `--text-tertiary`, not clickable; `locked`: disabled for good, a lock before its label (*always on*, settings › features) |
| `Slider(props)` | `.knob` + range | `label, title, min, max, value, onInput` | trailing `.value` reads it back in mono |
| `VolumeControl` | `.volume-ctl` (`.wide`) | volume, muted, onVolume, onMuted, size | a new part (TODO canvas 2026-12-19, t12a-t12c): mute `.icon-btn` + range + `.volume-value` in mono; the range takes `--accent-brand` (64 px in a player, 84 in the track player, 180 `.wide` in a settings row). The players' one volume, never a mute of its own |
| `Select(props)` | `.dd-box` | `label, title, value, options, onChange, disabled, searchable` | asset-workbench: a custom list; an option is `"a"`, `["a", "Label", "description"]` or `{value, label, desc}` |
| `Combo(props)` | `.dd-box.combo` | `label, title, value, options, placeholder, onInput` | asset-workbench: type anything, or pick a suggestion; a typed name off the list is tagged `custom` |
| `NumberField(props)` | `.dd-box.num` | `label, title, value, min, max, step, unit, stepper, from, placeholder, onInput, onStep` | asset-workbench: − / + steppers (↑ ↓, Shift for ×10), clamps to min/max on blur, shows the limit when out of range; `stepper={false}` for a typed value like a seed, 6em, mono |
| `TextField(props)` | `.select.text` | `label, title, value, placeholder, onInput` | 12em wide, e.g. a `WxH` field |
| `TextArea(props)` | `label.field` + textarea | `label, value, placeholder, rows, onInput, hint, bare, className, onSubmit, autoFocus` | lines of text (a prompt, an instruction, a note): the caption over the box in `.field`, `hint` under it; `bare` is the box alone where a form captions it; ctrl+Enter is `onSubmit`; a place sizes it by `className` (`notes-box`, `rf-edit`, `song-lyrics`) |

### Select, Combo and NumberField (asset-workbench)

asset-workbench replaces the native select and number input with themed versions
that keep the same props and the same `e.currentTarget.value` change shape, so a
stage reads the value exactly as before. Each is a `.knob` (`.knob-label` + a
`.dd`). `SelectBox` and `ComboBox` are the bare controls for a form that lays out
its own label, as the settings dialog does.

| piece | what it does |
| --- | --- |
| `Select` / `SelectBox` | a `role=combobox` button that opens a list. `options` are strings, `[value, label, description]`, or `{value, label, desc, detail, search}` (`detail` a second line, `search` hidden words it is found by). Past 8 options, or with `searchable`, the list opens with a search field. ↑ ↓ Home End move, Enter / Space pick, Esc closes, typing jumps to a match. The chosen row has a brand checkmark. An option's `thumb` (a picture's address) is drawn small before its label, `.dd-thumb`: whole on the checker, 28px in the list, 20px in the closed box (a frame set's version, `VersionSelect`). `SelectBox` also takes `variant="chip"` (a filter-bar `.fchip` trigger in a `.dd-chip` wrapper, never `.chip`, which is the prompt rows' tag), `placeholder`, `className` and `multiple` (several values: `value` and the answer are arrays, a pick ticks its row and the list stays open, the `""` row clears, the box reads *first +n*). An option's `dot` is a status dot before its label (`.dd-dot`, `.ok`, `.danger`, `.unknown`), in the closed box too, its words in the option's own: a ComfyUI that answers or not. An option's `icon` is a mark before its label in the list (`.dd-icon`: a pipeline's kind, `PipelinePick`) and its `desc` stays on the label's line, right-aligned in mono (a count). A chip's list is no wider than 320px: a long label is cut with … and the box's own value too; lit, the chip is `.fchip.on` like the chips beside it, and open it brightens its border, never a ring. |
| `Combo` / `ComboBox` | a text field with suggestions: what is typed is the value. It filters as you type and highlights the match in brand; the chevron (a separate target, `.dd-chev.split`) lists everything. A value not on the list gets a `custom` tag (`.dd-tag`) while the list is closed. |
| `NumberField` | `.dd-box.num`: − and + steppers (`.num-btn`, dimmed at a limit), a centred mono value, an optional `unit`. ↑ ↓ step, Shift ↑ ↓ step by ten. Typed text is clamped to `min`/`max` and rounded to the step's decimals on blur. Out of range shows "must be 1 to 64" in `.dd-err` under the box. `stepper={false}` gives a plain left-aligned mono field (a seed). One that may be left out is empty then and its placeholder says what it is without it (*−32 as made*); its first step starts from there (`from`), not from the lowest. |
| `targetOptions` | the prompt formats as a `Select`'s options, from the server's list (`useForges`; `lib/target_models.ts`), used by the prompts stage and settings. |

States: resting, hover (border → `--border-input`), focus (the app's 2px
`--accent-info` outline), open (same outline), error (`--accent-danger`),
disabled (`opacity: .4`). The list is `.dd-list`, fixed to the window and placed
from its box: under it, or over it when there is more room above, as wide as its
widest option up to 420px, and as tall as the room allows up to 320px, scrolling.
A scrolling dialog cannot clip it. Rows are `.dd-opt` (`.dd-hi` highlighted, `.on`
chosen, `.two` with a `.dd-detail` line) with `.dd-label` and a mono `.dd-desc`;
`.dd-search` is the sticky search field and `.dd-empty` the no-match line. When to
use which is [`../spec/component-catalog.md`](../spec/component-catalog.md), the contract they
keep [`../spec/ui-components.md`](../spec/ui-components.md).

## Primitives — the option strip

The compact controls the edit workspace's `.edit-options` bar uses. Denser than
the knob row: smaller type, a chip readout, range inputs at 70px.

| component | class | props | notes |
| --- | --- | --- | --- |
| `Slider` (`option`) | `.option` | `label, min, max, value, unit, onInput` | value shown in a `ValueChip`, with `unit` |
| `ValueChip(props)` | `.value-chip` | `children` | Slider's own readout, bordered mono |

## Buttons

One button element, three weights. Only one `.filled` per stage — the action
that matters (save the picks, the sheet, the animation).

| class | role | look |
| --- | --- | --- |
| `.btn.filled` | the one primary action per stage | `--accent-brand` fill, `--accent-brand-text` |
| `.btn.tonal` | secondary action | raised surface, `--border-strong`, weight 500 |
| `.btn.text` | tertiary action | transparent, secondary text |
| `.btn.stacked` | a button with a `<small>` second line | column layout, e.g. a labelled save |
| `.btn.small` | a tighter square-ish button | 6px padding, centred |
| `.btn.tonal.on` | a tonal button in a pressed/active state | brand border, primary text |
| `.btn:disabled` | any disabled button | `opacity: .4` |
| `.btn[aria-busy]` | the button whose work runs | its look kept, a ring before its words |
| `.btn.tonal.comfy` | open in ComfyUI | tonal, warming to the ComfyUI blue on hover |
| `.btn.danger` | the yes of a remove | `--accent-danger` fill, white text |
| `.btn.text.danger` | a red text action (remove…) | `--accent-danger` text, its wash on hover |
| `.btn.text.remove` | a foot's remove, on its left | as `.text.danger`, pushed left |

A `.btn` always takes a weight (filled, tonal, text, or `.danger`); `test_no_hand_rolled.py` fails on one without, and on a `<button>` with no class at all.

Related single-purpose buttons: `.icon-btn` (a bare icon, always drawn by `IconButton`), `.browse-row` (a row of the open dialog's closed games), `.square-btn` (a
26px bordered icon button), `.color-box` (`ColorBox`'s swatch; its picker is a
`.dd-list.color-pop`, whose saved palettes, `ColorPalettes`, are a `.color-saved` list of
`.color-saved-one`, each a `.color-saved-name` over its `.color-chips`), and `.pills` (`Pills`, `stages/build/edit/pills.tsx`, a `Segmented` with a caption row).

## Chrome

The page's fixed frame, drawn in asset-workbench's `app/` (`app_shell.tsx`, `title_bar.tsx`,
`game_menu.tsx`), which owns what is open and which step is current. The build stages' pages open with
`StageHead` (`stages/build/chrome.tsx`); asset-workbench's steps write a
`.stage-head` row, and its places open with a `PageHead` (`ui/page_head.tsx`).

| component / class | class | props | what it is |
| --- | --- | --- | --- |
| the title bar | `.title-bar` | — | 44px bar: `.app-mark` (the anvil, `logo.svg`), `.title` (smidja studio), the middle, dark-mode moon |
| the bar's middle | `.title-where` | — | a game's window: `GameMenu` (`.game-crumb`) then `CommandSearch` with `where` (game › place › step) |
| `Stepper(props)` | `.stepper` | `active, done, disabled, onStep, why, notes, attention` | the steps as `.step` buttons joined by `.step-link` hairlines (`panels/stepper.tsx`; `steps`, `place`) |
| `StageHead(props)` | `.stage-head` | `title, count, folder, actions, children` | the heading row every stage opens with |

Inside them: `.step` (a stepper step — `.step-dot` shows its number, a check when
`.done`, brand fill when `.on`), `.count` (a small status word), `.subtitle`
(a truncated folder path), and `.grow` (the flexible spacer that pushes actions
right). What the workbench watches (the connections, a newer version) is the status
bar's at the window's foot (`StatusBar` below), never a mark or dot of its own on a
title-bar icon; the title bar's middle is the search (`CommandSearch`), and in the
desktop window its right end the window's own buttons (`WindowControls`). `.door` is a raised, bordered button that
leads somewhere with a `.door-text` of a bold line over a grey one (the landing's
ways in, the build half's start).

## Shared controls added with the component catalogue (asset-workbench)

| component (file) | class | notes |
| --- | --- | --- |
| `Segmented(props)` (`ui/toggles.tsx`) | `.fseg` | the option strip's two-to-four-views group; `wide`, `className`, per-option `disabled` (its `title` says why); an option may be an icon, named by its `title` |
| `Check(props)` (`ui/toggles.tsx`) | `.check-row` | a visible native tick box for choosing rows, drawn by the stylesheet as `.dd-tick`'s 14px box (`--accent-info` with a tick once on), never the OS's; `title`, `disabled` (the story's steps from writing: a row per step) |
| `HelpTip(props)` (`ui/help_tip.tsx`) | `.help-tip`, `.icon-btn.help-tip-btn`, `.help-pop` on `.dd-list` (`-title`, `-text`, `-note`, `-guide`), `.check-help` | a setting's ? (design canvas 2026-11-16, TA): the `Help` icon at `sm` in a round `icon-btn`, lit `--accent-info` on `--accent-info-bg` while open; the popover is the lists' surface, 320 wide, its name 13/600, sentences 12.5, the note 12 secondary, *read more in the guide →* an underlined `--accent-info` link with the `Library` icon. `.check-help` keeps a `Check` and its ? on one line |
| `HoverTip(props)` (`ui/hover_tip.tsx`) | `.hover-tip` (`display: contents`), its card HelpTip's `.help-pop` on `.dd-list` (`HelpPop`), `.help-pop-note.warn` | a choice's hover card (TODO canvas 2026-11-24, 2A): HelpTip's popover, opened after 400 ms of hover or by keyboard focus, under the control it wraps, kept open while the pointer crosses into it (200 ms). The note on why the control is off is `.warn`: the `Warn` icon at `sm` and the words in `--accent-warn`. A greyed control in one is faded by `aria-disabled` as `:disabled` is (`.fseg button[aria-disabled="true"]`) |
| `SplitHandle(props)` (`ui/split_handle.tsx`) | `.split-handle`, `.split-line`, `.split-grip` | a before / after split over a picture (canvas RpGRbqPZ, B1): a 2px `--accent-info` line the height of the picture and a 24×32 grip on `--bg-panel` with an `--accent-info` border, ⇔ in it; `ew-resize`, focusable, a focus ring in `--accent-info`. Edit's background preview is its first use: right of it the frame as the knobs would cut it, what goes tinted `--accent-danger` at 40% (`.bg-preview-tint`), *before* and the method in `--on-media-*` labels (`.bg-preview-label`) |
| `BeforeAfter(props)` (`ui/before_after.tsx`) | `.before-after` (`.split`, `.side`, `.flicker`), `.before-after-layer`, `-cell`, `-img`, `-chip` (`.before`, `.after`); not size's `.ba` | a picture against its source (canvas Fn4GGNfo, S1, S2): each picture on a layer over the box, the source's layer cut at a `SplitHandle`; side by side two cells 12px apart, the pictures scaled the same; the chips 11px mono on `--on-media-bg` / `--on-media-text`, 8px in from the top corners (a flicker's one chip on the left). The viewer gives it the stage (`.lbx-ba`), edit with a pipeline a square on `--bg-panel` (`.fedit-ba`) |
| `DataTable(props)` (`ui/data_table.tsx`) | `.dtable-box`, `.dtable` (`.dt-s`, `.dt-m`, `.dt-l`: `--dt-pic` 22, 32, 64 px), `.dt-sort` (`.on`), `.dt-head-row`, `.dt-row` (`.cursor`, `.selected`, `.picked`), `.dt-group` (`.picked`), `.dt-check`, `.dt-acts` with `.rowacts`, `.dt-text`, `.dt-pic-col`, `.dt-pic`; `.dt-col-<id>` on each column's cells; a setup list's `.setup-table` (`.dt-row.editing`, `.dt-edit-foot`, `.dt-num`) | any place's rows in the prompts table's look (`.ptable`'s rules take `.dtable` too): uppercase micro headings, a sortable one a button with a chevron for its direction, a group's heading row in body type with the place's own head in it, hairlines between rows, the cursor's row raised with an info bar at its left, the selected tinted info, what a pane beside the table is about (`.picked`: a row, or a group by its head) tinted info with an info bar, the row's actions shown on hover or under the cursor; the row's height follows its picture (`size`) |
| `DetailsPane(props)` (`ui/details_pane.tsx`) | `.dpane` (`.folded`), `.dpane-head`, `.dpane-label`, `.icon-btn.dpane-fold`, `.dpane-body`, `.dpane-picture`, `.dpane-strip` with `.dpane-strip-cell`, `.dpane-title`, `.dpane-hint`, `.dpane-marks`, `.dpane-facts` (a `Facts`, after the place's `more`), `.dpane-tags`, `.dpane-tag-row`, `.tag-chip.dpane-some`, `.dpane-actions`, `.dpane-note` | a 300 px `--bg-panel` pane at a place's right, sticky as it scrolls, its list narrowing beside it (`.assets-split`); a micro label and the fold chevron at its head; the picture square on the raised panel (several: three in a row), the title at panel-title size, the prompt clamped to four lines, the facts in two columns, tags on some dashed; folded, only the chevron |
| `PlaceHelp()` (`ui/place_help.tsx`) | `.icon-btn.place-help` | help for where you are (T2): the `Help` icon at `md` in a round `icon-btn`, tertiary until hovered, centred on its title's line; `PageHead` draws it after the title, a step's head after its `.stage-title`. Its tooltip *help for this place (f1)* |
| `GuideDrawer(props)` (`panels/guide_drawer.tsx`) | `.guide-layer`, `.cat-drawer.guide-drawer`, `.guide-frame`; in the page it shows, `html.in-app` and `guide_frame.css` | the guide in the app (TC, T1): a `Drawer` min(520px, 92%) wide over the right edge under the title bar, in its own layer over the dialogs (z 26), `GuideNav` before its title, *open as a page →* and *open in a window ↗* `.btn.text.small` in its head, `GuideSearch` under it on a hairline, then the docs page (`GuideFrame`) edge to edge. The page takes the app's tokens; `guide_frame.css` hides the site's bar and foot and marks the section opened at `--accent-info-bg` with an `--accent-info` edge |
| `GuideFrame(props)` (`panels/guide_frame.tsx`) | `.guide-frame` | a page of the guide (T3): an iframe of the served page, edge to edge, `--bg-app` behind it, dressed as the drawer's always was; the drawer and the guide place both draw it, so the page reads the same in either |
| `GuideNav(props)` (`panels/guide_nav.tsx`) | `.guide-nav` of three `.icon-btn` | back, forward and the guide's start (T1): `ArrowLeft`, `ArrowRight`, `Home` at `md`, 2px apart, a disabled one at the buttons' faded look; before the drawer's title, in the guide place's tools row |
| `GuideSearch(props)` (`panels/guide_search.tsx`) | `.dd.guide-search` with a `.dd-box.combo` (the `Search` icon at `sm`, then `.dd-input`); its hits an `Options` `.dd-list`, `.dd-detail b` the match | a search of the guide (T1): the combo's field, 34 high; the hits the lists' surface under a `.dd-group` count head (*6 places say “seed”*), each a `.dd-opt.two`: the section's heading (the first word found in `--accent-brand-ink`), its page in the mono `.dd-desc` at the right, the words around the match under it, the match 600 in `--text-secondary` |
| `GuideView()` (`panels/guide_place.tsx`) | `.guide-place` | the guide as a place (T3; G2): a `PageHead` (the page's name, its ?, then `GuideNav`, a 320px `GuideSearch` and *open in a window ↗*) over a `GuideFrame` the full width; the one list of pages is the site's own, in the frame |
| `ImageTile(props)` (`shared/imagetile.tsx`) | `.gallery-tile`, `.cap-words`, `.tile-corner`, `.tile-zoom`, `.rtile`, `.rtile-pic`, `.rtile-zoom`, `.gallery-tile.coming`, `.coming-state` | one thumbnail card (card or `compact`); an action is drawn only when its handler is passed. The card is the picture, one caption row (`.cap-words` cut short, then keep and `tools` at its end) and the tags; enlarge sits in the picture's lower right corner (`.tile-corner`, on the media wash, shown on hover or focus as the star is). A compact tile picked from wears `PickTick` (`.sel-box`, always shown there) and `.rtile-zoom`; one that holds a clip plays it in place (`useClipHover`), as a card of an animation does. Far off screen (`useNearView`) a card keeps its square without its picture. A coming card (the assets' tile of a render on its way, `ComingTile`) is the card with `.coming`: its source dimmed, `.coming-state` over it (a `load-ring`, the word, a `ProgressBar` and the step), *stop* in `tools` |
| `QueryInput` chips (`ui/query_input.tsx`) | `.query-chip`, `.query-chip-key`, `.query-chip-value`, `.query-chip.minus`, `.query-chip.unread` | a finished term: its key dim and its value bright; a minus term (`-tag:old`) on the danger tint, since it takes away; one that could not be read (`unread`) amber and dashed, a warning sign before it. Tab takes the offer lit; a key offer (`tag:`) goes into the box to be finished |
| `InlineName` (`ui/inline_name.tsx`) | the caller's: the button's `className` (`.story-title`, `.tag-chip.look-tag`) and the field's `inputClassName` (`.story-rename`, `.tagedit-input`) | a name renamed where it stands: the button becomes a bare `TextField`, the name selected; Enter (or leaving, unless `blurKeeps` is false) keeps, Esc gives up. It draws no class of its own, so each place keeps its look |
| `AssetsSearch` (`shared/assets_search.tsx`) | `.assets-search`, `.assets-search-box`, `.assets-filters-btn` | the assets place's search: the query box, a *filters* chip with a count, and a *saved* menu |
| `FiltersPanel` (`shared/assets_filters.tsx`) | `.assets-filters`, `.filter-tools`, `.filter-rows`, `.filter-name`, `.filter-note`, `.filter-count` | the search's terms as folded groups (`FoldSection`): folded, what is asked of each; open, a find and *any of / all of / none of* over `Check` rows, each its name, a quiet note cut short and its count |
| `SearchProblems` (`shared/search_problems.tsx`) | `.query-problems`, `.query-problem` | under a search box, a line for each term that could not be read: a warning sign, the reason, and its fixes as text buttons |
| `AssetTile` review marks (`shared/asset_tile.tsx`, through `overlay` and `className`) | `.review-dot`, `.asset-dropped` (`.asset-to_review` and `.asset-kept` are hooks with no style) | an asset to review wears an orange dot top right (`--accent-warn`, ringed in the page colour); a dropped one is dimmed; a kept one shows its keep mark as before |
| `Media(props)` (`shared/media.tsx`) | `.lbx-img`, `.cmp-img`, `.lbx-audio` | a picture, clip or track at size, for the lightbox and compare |
| `useClipHover(src, label, as)` (`shared/clip_hover.tsx`) | `.clip-hover-video`, `.clip-hover-anim`, `.clip-hover-time`, `.clip-hover-bar`, `.clip-hover-play` | a clip playing over its still while its tile is pointed at or focused: muted, looping, the `<video>` only while it plays; a 3px line at the tile's foot and a mono readout, both `--on-media-bg` / `--on-media-text`. Under reduced motion nothing plays by itself: `.clip-hover-play` sits on the still and plays on a click. An animation (`as`) is its file, `img.clip-hover-anim`, over its first frame, without line or readout |
| `EditTiles(props)`, `RunCompare(props)` (`shared/edit_tiles.tsx`) | `.fedit-results`, `.fedit-result` (`.on`), `.run-compare` | a maker's results to pick from: compact `ImageTile`s, the picked one ringed in `--accent-info`, its tick on; *compare N…* is a small text button in the column's head |
| `PickColumn(props)`, `LandedRun({run})` (`shared/pick_column.tsx`) | `.rot-col`, `.rot-col-head`, `.rot-ok` | a column of a maker's results: its head says what it is of and how far it has got (*2 of 4*, *pick one*, *picked* in the ok colour), the tiles under it, then the words asked |
| `ListRow(props)`, `ListRows` (`ui/list_row.tsx`) | `.list-rows`, `.list-row` (`.opens`), `.list-row-name`, `.list-row-kind`, `.list-row-line` (`.mono`), `.list-row-what`, `.list-row-open` | a row in a list of things on `bg-panel-raised`: icon, name and kind, a line, what it holds at the right; `.opens` is the whole row as a button (hover a step up, *open →* at its end). `lead` draws its own icon (a run's ring). The game's sources, the recipes start page and all runs |
| `ListRow` missing state (`className="missing"`, `shared/games.tsx`) | `.list-row.missing` | a row whose thing is not found here (a footage folder moved, or a path of another system's): a warn 2px left edge (`inset 2px 0 0 var(--accent-warn)`), `.list-row-what` *not found here* in warn, and a `.btn.tonal.small` *choose…* before its *remove…*. Game › sources (canvas "A game made elsewhere", A) |
| `MissingCard(props)` (`stages/landing_missing.tsx`) | `.proj-card.missing`, `.proj-missing` | a landing card for a listed game whose folder is not found here: a `<div>`, not a button; a warn 2px left edge, its four tiles dimmed and empty, a `.proj-missing` warn line *not found at this path*, and its foot a quiet `.btn.text.small` *remove…* and one `.btn.tonal.small` *choose where it is now…* (the system's folder window in the desktop window, a small dialog with a `FolderField` in a browser). Canvas "A game made elsewhere", A |
| `TreeRow(props)`, `TreeRows` (`ui/tree_row.tsx`) | `.tree-rows`, `.tree-row` (`.depth-1` … `.depth-4`, `.open`, `.quiet`), `.tree-fold` (`.blank`) holding `.fold-chev`, `.tree-pick`, `.tree-name`, `.tree-mark`, `.tree-what`, `.tree-thumb` | a tree on one `bg-panel` panel (sets and characters canvas 2026-11-23, C1): a `.layer-row`-like line (hover `bg-panel-hover`) indented 20px a level, FoldSection's chevron turned while open, a blank on a leaf so the names line up; a 22px thumbnail, the name, a mono mark (`v6`, *from v6*) with a strong border, what it holds right-aligned in mono tertiary; `.quiet` a line about its parent in the secondary colour. The assets' frame sets *by character* (`.fs-tree`) `TreeFold`, its chevron, also folds a table's rows (`shared/godot_table.tsx`) |
| `EmptyState(props)` (`ui/empty.tsx`) | `.empty-state`, `.empty-glyph`, `.empty-inline`, `.empty-icon`, `.needs` | a page's empty state, centred with the place's icon in a dashed square; `inline` a section's, icon at left; `needs` tinted warn |
| `DialogError(props)` (`ui/dialog_error.tsx`) | `.dialog-error` | what went wrong in a dialog (D1, 2026-11-17): one block at the end of the body (or of its form's column), `role=alert`, a warning icon in `--accent-danger`, the words through `errorText`, on `--accent-danger-bg` with an `--accent-danger` border, `--radius-sm`, 8px 10px, 12px text; nothing while there is no error. `error` (a refusal or a sentence), `children` for a sentence with a bold part |
| `Captioned(props)` (`ui/fields.tsx`) | `.field-col`, `.field-cap` | a caption over a control with no caption of its own (a `SelectBox`, a bare `TextField`, a `Segmented`, an `AnchorGrid`), in `label.field`'s look: 12px, `--text-secondary`, 4px over it. The one caption style in a dialog (D1); `.field-cap` alone heads a group in one (*what goes in*, *pictures*) |
| `Knob(props)` (`ui/fields.tsx`) | `.knob`, `.knob-label` | a caption beside its control in a knob row, as `Select` draws it: 12px, `--text-secondary`, 8px from the control. For a stage's or a panel's row; a dialog's field is `Captioned` |
| `Loading(props)` (`ui/empty.tsx`) | `.loading`, `.anvil.small`, `.loading-words`, `.loading-note`, `.loading-line`, `.loading-slot`, `.load-ring` | what is read, after 250 ms: on a page the anvil in the middle of its room, under it the words, a 220px `.progress-bar` and the count when known; beside a ring inline or in a slot's box |
| the opening cover (`index.html`, `lib/boot.ts`) | `.boot`, `.anvil`, `.boot-words`, `.boot-text`, `.boot-note` | a game opening: the anvil in the middle of the window, its words, bar and count hung under it; the only sign while it shows |
| `CouldNotLoad(props)` (`ui/empty.tsx`) | `.could-not` on an `EmptyState` (`.empty-glyph` and `.empty-inline` tinted `--accent-danger`) | a read failed: what could not be read, why (`errorText`), *try again*; centred on a page or `inline`, `role=alert` |
| `ClampText(props)` (`ui/clamp_text.tsx`) | `.clamp-text` (`--clamp-lines`), `.clamp-more` | a text cut to its first lines (the line clamp follows the width), *show all* ▾ / *show less* ▴ and the length in a mono hint under it when it is cut; shut again it is cut again (TODO canvas 2026-12-19, 3) |
| `EmptySlot(props)` (`ui/empty.tsx`) | `.empty-slot`, `.small` | a dashed box at its picture's size, the icon of what goes in and a word |
| `NoMatch(props)` (`ui/empty.tsx`) | `.no-match` on an `EmptyState` (a hook, no style of its own) | a search or filters hide everything: what hid it, and the way back |
| `PageHead(props)` (`ui/page_head.tsx`) | `.page-head`, `.page-head-top`, `.page-head-tools` | a place's or catalog page's head on two lines: title, its ? (`PlaceHelp`), count, hint; then its tools (34px in the catalog) |
| `ExperimentalMark(props)` (`ui/experimental_mark.tsx`) | `.badge.warn` (`.mini`), `.badge > svg`, `button.badge`, `.place-mark`, `.exp-head` (`-name`, `-means`, `-added`) | an experimental feature, in warn: full the badge with the flask (a `button.badge` in a place's head, its menu's head the `.exp-head` lines), mini the 14px mono badge of a palette row, icon the flask in a rail place's corner |
| `Facts(props)` (`ui/facts.tsx`) | `.facts`, `.fact` (`.wide`) | facts about one thing: a small upper-case grey term above its value, in columns |
| `Drawer(props)` (`ui/drawer.tsx`) | `.cat-drawer` (`.bottom`, `.leaving`, `.still`, `.docked`), `.drawer-title`, `.drawer-scrim` (`.closes`) | the side drawer, min(440px, 100%); it slides in from the right (`rail-in`) and away when it closes (`.leaving`), `.still` in place when taking over from one open, `.docked` a column of its page with no slide (a pinned rail or chat); with `scrim` over a lightly dimmed page that still takes clicks (`scrimCloses`: a click on it closes, the history rail); `actions` sit in the head beside close (`closeLabel` names it); `open` makes it show and hide itself, sliding away however it is closed; `escape={false}` leaves Escape to a keymap; `autoFocus` takes the focus; `side="bottom"` (`.bottom`) a sheet over the lower 68% of its page (at most 760px), rounded at the top, rising (`sheet-in`), closed by a press on its page: the board page's editor, centred at min(820px); `useExit(open)` keeps anything else drawn while it slides away (the log dock) |
| `PinButton` (`ui/pin_button.tsx`) | `.icon-btn.rail-pin` (`.on`) | the pin in a drawer's head: docks it with its page (`Drawer docked`: the history rail a column beside it, the board's chat a band under the canvas) and undocks it; filled and `--accent-info` while on (the history rail, the board's chat) |
| `IconButton(props)` (`ui/icon_button.tsx`), a new part (review 2026-12-20, P-14) | `.icon-btn` (`.on` pressed, `.danger`) | a button that is only an icon, its label said and shown as its tooltip (a `hint` when the tooltip says more); every close, step, remove and toggle in a bar, its box on the control scale (md 28, sm and xs 24); `look` keeps another part's look (a square `.btn`, a mark over a picture); `PinButton` and a fold's pin are ones |
| `Rail(props)` (`ui/rail.tsx`) | `.rail` (`.docked`, `.rail-drawer`), `.rail-head`, `.rail-title`, `.rail-count`, `.rail-list`, `.rail-foot`, in `.rail-layer` | a rail of the window's right edge, closed until asked for: history. `words` (title, label, close, pin, unpin), `pinned`, `open`, `count`, `onPin`, `onClose` |
| `PromptRow(props)` (`shared/prompt_row.tsx`) | `.srow`, `.srow-card`, `.srow-thumb`, `.srow-main`, `.srow-title`, `.srow-text` | a saved prompt as a card: the newest image kept with it (an empty dashed square without one), text, tags, meta |
| `TabStrip(props)` (`ui/tab_strip.tsx`) | `.run-tabs`, `.run-tab`, `.rt-name`, `.rt-count`, `.rt-open` | tabs with a name, a word and a count, the active one underlined in `--kind`; a `fixed` tab never closes; only the tabs scroll (`.run-tabs-scroll`), the shown one kept in view, a long name cut; right-click has the ways to close (`TabMenu`, `ui/tab_menu.tsx`); generate's runs, the board's boards, the recipes place's runs (`.k-recipe`, `.k-wait` warn, `.k-failed`); the frame places' open sets and sheets (`.set-tabs`, `.sheet-tabs`; `closeLast` puts × on the one tab, each tab led by a `.dd-thumb.set-thumb` at 22 px) |
| `SetTabs(props)`, `SheetTabs` (`stages/build/set_tabs.tsx`, `sheet_tabs.tsx`) | `TabStrip` `.set-tabs` (`.sheet-tabs`), `.set-thumb` | the frame places' open sets (edit, layers) or sheets (sheet) as tabs over the set bar, the last one closable; *open a set ▾* / *open a sheet ▾* (editor tabs canvas 2026-12-22) |
| `NothingOpen(props)` (`stages/build/recent_sets.tsx`) | `EmptyState` `.start-build.nothing-open`, `ListRows` `.recent-sets` (`.set-thumb` 40 px), `.start-doors` | a frame place with no set open: the sets closed lately to open again, then the doors to assets; with none, Q2 A's three doors |
| *pick \| edit* (`stages/build/build_setbar.tsx`) | `Segmented` `.setbar-mode` | the open set's tab on pick or edit, first in the set bar on the edit place |
| `PanelTabs(props)` (`ui/panel_tabs.tsx`) | `.ptabs` (`.folded`, `.dragging`), `.ptabs-dock` (`.folded`, `.solo`), `.ptabs-back` (a `.btn.text.small`), `.ptabs-strip`, `.ptabs-tab` (`.on`, `.moving`, `.drop-before`), `.ptabs-dot` (`.info` `.warn`), `.ptabs-more`, `.ptabs-fold`, `.ptabs-body`, `.ptabs-gap` (`.split`, `.edge`, `.drop`), `.ptabs-icon` | a side panel as docks of tabs: a dock's strip over its active tab, a dot on a tab holding something live, » for the tabs that do not fit, the bar between docks a drop line and a splitter, folded an icon column; a row over the docks (`head`); one dock open at a time in a low window (`oneOpen`); a solo tab's dock alone at full height, *back to two docks* at its strip's end; edit's panel |
| `ScopeRow(props)` (`ui/panel_tabs.tsx`) | `.ptabs-scope`, `.ptabs-scope-lead`, a `.fseg.ptabs-scope-seg` | what a panel or a tab acts on, one `Segmented` (this frame / N checked / all N), over the docks or at a tab's head |
| `FoldSection(props)` (`ui/fold_section.tsx`) | `.fold` (`.open`, `.pinned`), `.fold-bar`, `.fold-head`, `.fold-chev`, `.fold-title`, `.fold-sum` (`.changed`), `.fold-pin` (`.on`), `.fold-body` | a section folded to one line that says what it is set to, the line in `--accent-info` while that is not its default; a pin (`.fold-pin`, filled and info when on) keeps it open, its head then does not fold it; open and pinned are the person's (`useFolds`); `aside`, a button at the bar's end before the pin. The render step's palette, sweep and optional parameters |
| `MoreFold(props)` (`ui/fold_section.tsx`) | `.fold.more-fold` | a dialog's rarely changed settings under one *more* line that says what they are set to; a `FoldSection` flush with the fields (head 6px 0, body a 10px column), folded each time the dialog opens, or in a pane under the fields it adds to (a sound's), folded each time another is picked, held open by `open` while a choice in it must be made |
| `ViewerFold(props)` (`shared/viewer_folds.tsx`) | `.lbx-folds`, `.fold.lbx-fold` (`.lbx-fold-<id>`), `.lbx-fold-copy` | the viewer's details as folds (viewer folds canvas 2026-12-20, A2): `FoldSection`s flush with the panel (`.lbx-folds` takes back the body's 14px), a `--border-subtle` rule between two, the head 10px 8px 10px 14px, the body a column (gap 8px) indented to the title (34px); a copy (`.lbx-fold-copy`, an `icon-btn` in the bar's `aside`) works folded. Which start open is a setting (`viewer_open`) |
| `SentText(props)` (`ui/sent_text.tsx`) | `.sent-text` (`.own`, `.mono`), `.sent-text-head`, `.field-cap` (the caption), `.sent-text-foot` | sent text: a caption, the whole text a model is sent in a `TextArea`, and a foot with a hint and *back to the parts* (`.btn.text.small`). Put together from the form's parts until it is changed; then `.own` (an `--accent-info` border, a `.chip.info` *yours* in the head) and the parts no longer rewrite it. `.mono` (a writer's document: the box in `--font-mono`) can name its way back and take the form's buttons in the foot. Make moves draws it in a move's row unfolded (`.move-sent`, opened by the row's chevron `.icon-btn.move-fold`), plain or written for H3 |
| `MakeBlock(props)`; `makeItems`, `makeActions` (`shared/make_block.tsx`, `make_list.tsx`) | `.dd-group` (the head in a menu), `.dd-opt.two` + `.dd-detail` (an entry told), `.lbx-make-row` (the viewer's block) | the make list: what a picture can become, the same entries in one order under the head *make from this picture* wherever a picture is. In a menu they are its first group (a hairline, then the place's own lines); an entry that cannot run stays, disabled, the why on its second line. In a menu of nothing else (a board picture's bar, *make ▾*) each entry says what it makes on that line. In the viewer it is *change it · make from it*: a `SplitButton` whose face runs the entry used last (`viewer.make_last`) and whose caret lists them all grouped *change it* / *make from it* / *send to*, beside a filled *open in the editor →* where the place has the edit page of one picture. Never a place's own *change view…* row |
| `TurnRow(props)`, `TurnStrip(props)` (`shared/turn_strip.tsx`) | `.turn-row` (a group of `.icon-btn`; crop `.on`), `.turn-strip`, `.turn-said`, `.turn-picture`, `.crop-veil`, `.crop-box`; held (edit's crop…): `.crop-veil.held` (a `--scrim` outside the `--accent-info` box), `.crop-handle` (8 px, `data-at` its compass point), `.crop-chip` (`--on-media-bg`), `.crop-ghost` (`--text-tertiary` dashed) | the turn row: *turn left*, *turn right*, *flip left to right*, *flip upside down*, *crop*, Lucide icons in one `role=group`. `TurnStrip` floats it at the foot of the viewer's picture (`--bg-panel`, hairline, `--shadow-snackbar`) and, once a step is taken, says what changed with *undo*, *replace this one…* (tonal) and *save as a new asset* (filled); the crop is a box dragged on a dimmed veil. The edit page of one picture draws `TurnRow` in a `.single-bar` under its options bar, its crop veil in a `.crop-over` laid on the frame. Never a rotate or flip button of a place's own |
| `MatchSizeDialog(props)`, `ReferenceStrip(props)` (`shared/match_size.tsx`, `shared/match_size_parts.tsx`) | `.match-dialog` (a `tool` dialog, `TwoPane`, `DialogFoot`), `.match-fig` (`.match-canvas`, `.match-moved`, `.match-box`, `.match-line`), `.match-table`; `.ref-strip`, `.ref-strip-tile` (`.on`) | match size: a tool dialog, the knobs in the right pane (*match to* `Segmented`, the reference strip with *choose from assets…*, *place* as an `AnchorGrid` of top, centre and feet, *resample*, `Facts`), on the left the picture before, the reference and after, each on a checker with its character's box in `--accent-brand` and its top as a dashed line, or for several the table and *keep as*. The **reference strip** is a 4-column grid of 64 px tiles on a checker, the chosen one ringed in `--accent-info`. The ruler (`IconRuler`, Lucide *ruler*) marks match size wherever it is offered. Never a size dialog of a place's own |
| `VariantPrompt(props)` (`shared/variant_prompt.tsx`) | `.fedit-prompt`, `.fedit-prompt-foot` | a prompt filled in to be changed: the `TextArea` under its own caption, and a foot with a hint, `.grow`, *back to its prompt* and *draft with the writer* (`.btn.text.small`); a writer's failure is a `DialogError` under the box. The edit dialog in its variant mode |
| `EditWords(props)` (`shared/edit_words.tsx`) | `.fedit-words` | the edit dialog's switch over the text box: a `Segmented` (*say what to change* · *rewrite its prompt*, the second disabled with its why for several pictures) and a `.hint` beside it, wrapping under it when narrow |
| `RenderOptions(props)` (`shared/render_options.tsx`) | `.fold.ropt`, `.ropt-seeds`, `.ropt-cap`, `.ropt-tick` | a maker's render options as one `FoldSection`: a caption and a `Segmented` of seeds (1 2 4 8), then a `Check` per knob the maker has, a hint beside a tick (`.ropt-tick`), and the maker's own option last; `knobs` (a variant's and an edit's: `EditKnobFields`) go under the seeds, said in the bar after the seed. Closed by default, one choice for every maker; the bar's summary says each knob |
| `BackdropField(props)`, `BackdropPicker(props)`, `PictureBackdrop(props)` (`shared/backdrop_field.tsx`) | `.backdrop-picker` (a `.color-box` and a `.dd`), `.ctx-swatch.small` (a row's colour, 14px) | the background a render is asked for: the colour as a swatch that opens the colour picker, beside the list of names; no swatch when nothing is asked. Under it a `.hint` when the prompt names its own, with the control off. In `.ropt-seeds` it is 210px wide, in a knob or a setting its column's width |
| `AskBar({pictures, onBack, heard})`, `AskFrame`, `AskOn` (`shared/ask_bar.tsx`, `ask_on.tsx`) | `.ask` (`.words`), `.ask-on`, `.ask-name`, `.ask-down`, a `.writer-idea`, `.fchip` | the bar that takes words, docked where the selection bar is: the words on a line of their own, then back, what it acts on, +, one chip (or why nothing renders), one filled button |
| `AgainWords(props)` (`shared/again_words.tsx`) | `.lbx-block.again-words` (`.lbx-block-head`, a `.writer-idea` with a bare `TextArea`, `.again-words-row`, `.again-words-stays`) | its prompt to change: *prompt* and *change it to render other words*, the field, tonal *again, new seed* and filled *render these words →* (on while the words differ), what stays in a hint under them (TODO canvas 2026-12-19, 1) |
| `AskSays(props)`, `AskDiff(props)` (`shared/ask_prompt.tsx`) | `.ask-says`, `.ask-peek`, `.ask-diff` | a Segmented with a card over it, opened by pointing or focus and held open while on it, and while the pipeline writes a prompt (a ring, *stop*); its foot is a hint and at most one `.btn.tonal.small`; under the whole prompt, the words added marked in the info tint and those taken out struck |
| `AskHow({form})` (`shared/ask_how.tsx`) | `.ask-how`, `.ask-how-grid`, `.ask-how-row`, `.ask-more` | the panel the ask bar's chip opens over it: what everyone asks and *N more* |
| `RedrawBar(props)`, `RedrawCentre(props)` (`stages/build/edit/redraw/`) | `.redraw-centre`, `.ask-dock`, `.ask-said`, `.ask-step`, `.ask-note`, `.redrawn` | the ask bar docked under a page's canvas, not over it: what it says (`.ask-said`), a stepper through several results (`.ask-step`); the new picture over the frame |
| `WaySwitch(props)`, `WayMark(props)` (`stages/build/edit/redraw/way_switch.tsx`) | `.fseg.way-seg`, `.way`, `.way-new` | who changes the picture, *by hand* (brush) or *with AI* (sparkles): a `Segmented` with an icon and a word each, first in the options bar; the mark again at the head of the bar that acts |
| `MatchBar(props)` (`shared/match_bar.tsx`) | an `AskFrame` | two pictures: the first is the measure, *make it N px* makes the other as tall |
| `BuildBar(props)` (`shared/build_bar.tsx`); `TakenChips({set})` (`shared/replace_set.tsx`) | an `AskFrame`, a bare `TextField` (`.ask-field`), `.ask-what`, `.ask-taken` (the taken chips), a `Segmented`; `.tile-order` on the tiles it numbers | a frame set from the pictures selected, in the order selected (each tile wears its number): the name, where to go next, *build the set*; the chips of a taken name only while it is taken; *other ways…* opens the build dialog |
| `VariationBar(props)` (`stages/catalog/variation_bar.tsx`) | an `AskFrame` with words, in an `.ask-float` (a bar over a page that scrolls: sticky at the foot of the form column) | a new variation of a character in one sentence (*Moss Imp, but…*): her picture and the words go to the edit pipeline; *other ways…* opens the new-variation dialog |
| `PictureSlotRows(props)` (`shared/edit_slots.tsx`) | `.fedit-slots`, `.fedit-slot`, `.fedit-gets`, `.fedit-slot-pick` | an edit pipeline's picture slots under a `.field-cap`: a `.fedit-slot` per slot, its title and node; the picture worked on says `← the render · edited` (`.fedit-gets`), a reference has a `Segmented` (*nothing* · *the render* · *another picture…*) and then a hint, or the chosen picture as a `.btn.text.small` with its thumb and name (`.fedit-slot-pick`) that chooses again |
| `EditKnobFields(props)` (`shared/edit_knobs.tsx`) | `.fields` | generate's knobs inside `RenderOptions` (its `knobs` prop): the longest side sent (`SendSideField`), a `Combo` for the size back (placeholder *as the source*, *as sent* with a side), a `Select` for the seed strategy, and the pipeline's own fields (`ParamInputs`) in one `.fields` grid; a loading or offline hint under it. The fold's bar names the size, a random strategy and each changed field |
| `SendSideField(props)`, `SentChip(props)` (`shared/send_side.tsx`) | `.knob` (a `Select`), `.hint`, `.bd.kind` in `.fedit-pic` / `.rot-picture` | the longest side an edit sends its pictures at (canvas R2): a `Select` beside the seeds whose rows say the size each side gives (*as it is · 1792×2304*, *1024 px · 796×1024*), a hint that it is kept for the pipeline; on the picture that goes in, an on-media chip *1792×2304 → sent at 796×1024* only when it shrinks |
| `ParamFields(props)`, `ParamInputs(props)` (`shared/render_params.tsx`) | `.fields`, `.hint`, `.note`, `.param-group` | a pipeline's optional parameters, one field per widget by its kind (`param_kinds.tsx`): `ParamFields` is the grid with its loading, offline and skipped notes (generate's *optional parameters* fold), `ParamInputs` the fields alone, for a grid of the caller's; the ones added by name stand under a `.card-label` |
| `ParamMarks(props)` (`shared/param_marks.tsx`) | `.param-marks`, `.param-back` | after a parameter's caption: an undo to the saved value once it is changed, which turns the caption `--accent-info`, and an × on one added by name (canvas 2026-12-27, C) |
| `AddParam(props)` (`shared/added_params.tsx`) | `.param-add` | *add a parameter…*: a searched `SelectBox` of every other value of the workflow, grouped by node |
| `PipelineTakes(props)` (`shared/pipeline_takes.tsx`) | `.shape-takes` | on the pipeline step's card, which input takes the prompt and which the lyrics; a `.hint.warn` when no prompt input was found (canvas 2026-12-27, Q) |
| `AnchorGrid(props)` (`ui/anchor_grid.tsx`) | `.anchor-grid-row`, `.anchor-grid`, `.anchor-cell` (`.on`, `:disabled`), `.anchor-grid-caption` | a 3×3 of where a thing stays put; only the cells offered take a click (edit's size: centre, feet; make moves' clip canvas: all nine) |
| `CanvasBox(props)` (`stages/build/edit/canvas_box.tsx`) | `.canvas-box` (a `--scrim` outside the `--accent-info` box, the crop box's `.crop-handle`), `.canvas-room` (`.clear` a checkerboard, else the backdrop), `.crop-ghost.canvas-was`, `.canvas-gain` (`.cut` in `--accent-warn`), `.canvas-size` | edit's canvas size tool over the frame: the canvas as it would be, held by eight handles that may pass the frame's edge, the room it adds, the old edge dashed, what each side gains and the size |
| method tiles (`Segmented`, `tiles`) | `.fseg.tiles`, `.seg-tile-thumb` | a `Segmented` whose options are small pictures over their names: edit's background methods, the frame keyed each way |
| `Chip`, `ChipGroup` (`ui/chip.tsx`) | `.fchip`, `.tag-chip` | a filter or choice chip, alone or as a radio group (one tab stop, arrows and Home/End move and choose; parts that each show a panel are `Tabs`); with `onRemove` a `span.fchip` of its content and a bare × on one line |
| `DropVeil` (`ui/drop_veil.tsx`) | `.drop-veil`, `.drop-veil-cover`, `.drop-veil-box` (on `.pkr-drop.source-drop.over`), `.drop-veil-glyph` | a place dimmed while files are dragged over it (`--bg-app` at 80%), the picker's drop box on `--bg-panel` in the middle of what is in view; sticky at the top of what the place scrolls in, no height and no pointer of its own |
| `FileRow`, `FileRows` (`ui/file_row.tsx`) | `.file-rows`, `.file-row` (`.off`), `.file-row-thumb`, `.file-row-words` | a list of files from disk, a subtle line between rows: a 40 px thumb, the name over a mono `.hint` of facts, then the caller's hint or `.badge`; the list scrolls past 320 px |
| `TagEditor(props)`, `TagSuggestions(props)` (`shared/tag_editor.tsx`) | `.tagedit`, `.tag-row.sug`, `.tag-chip.pick` (`:disabled`), `.tagedit-suggest` | the tag box: the game's tags offered as `+ tag` chips under the box (*this game's tags*), an old spelling's *x is written y in this game* line; with a picture, `.tagedit-suggest` holds *suggest tags* (`btn tonal small`) and *add the N from the list* (`btn text small`), and the describe model's answer comes as `.tag-row.sug` rows: *suggested from this game's tags*, *said as … : kept as …* (a hint alone), *new to this game*. Nothing is added without a click (tags canvas 2026-10-31, board 9) |
| `TagsTab(props)` (`shared/tags_tab.tsx`) | `.game-tab`, `.game-tab-tools`, `.tags-search`, `.disk-table.pipes-table.tags-table`, `.pipes-actions`, `.badge.warn`, `.disk-note` | the game place's *tags* tab, drawn as the pipelines tab: a search, a `Segmented` *all N / look alike N / used once N*, *+ new tag…* (`btn filled small`); a row per tag (tag, also written as, catalog, assets, prompts, renders in mono, then the actions as `btn text small`, remove… in `.btn.text.danger`); a look-alike's *also written as* is a `badge warn` *N look alike* and its actions *merge N into tag* (`btn tonal small`) and *not the same*; the merge hint under the table (tags canvas 2026-10-31, board 10) |
| `LicencesTab(props)` (`shared/licences_tab.tsx`) | `.game-tab`, `.game-tab-tools`, `.disk-table`, `.lic-made`, `.pipes-name`, `.chip.ok` / `.chip.warn` / `.chip.danger`, `.pipes-actions`, `.note-warn`, `.card`, `.facts`, `.disk-note` | the game place's *licences* tab, drawn as the pipelines tab: a `Segmented` *needs a look N / every file N* and the region read for (a link to settings › appearance); a `.note-warn` counting the files to look at; a row per file (its path in mono, then `.lic-made`: a file's pipelines one under another, each `.pipes-name` with its verdict chip, then the renders and *show its set →* as `btn text small`; of a sound or a recorded line what it is and *show its track →*); the clear files as a hint line; a `.card` with `Facts` *credits* and *Steam AI disclosure* and their copy buttons (`btn tonal small`) (canvas 2026-11-21, C2) |
| `GodotTab()` (`shared/godot_tab.tsx`) | `.game-tab`, `.facts`, `.set-group`, `.set-row`, `.game-tab-tools`, `.fseg`, `.grow`, `.btn.filled`, `.game-table-wrap`, `.game-table`, `.badge.info` / `.badge.mini` / `.badge.warn` | the game place's *Godot* tab, shown for a game in a Godot project: the project's facts, the art folder (a text field) and the work folder (`res://smidja/`) as setting rows, a `Segmented` *what changes N / every file N*, *last synced …* and *sync N files to Godot*, then the plan, a row per file (`res://…` in mono, what it is, a state badge) (canvas 2026-11-21, 2A); a `Switch` row *sounds and lines*, and a sound, a line or a dialog's lines a row each, apart from a sheet of the same name (sounds in the game export canvas 2026-12-29, G1 + G2) |
| `GodotAbout()`, `MoveIntoGodot(props)` (`shared/godot_about.tsx`) | `.facts`, `.set-group`, `.set-row`, `.btn.filled`, `.btn.tonal`, `.dialog`, `.game-table` | the about tab's Godot rows: a Godot game's *sync* row and its dialog (the Godot tab's table, cancel, sync); any other game's *move into a Godot project…* and its dialog (a folder field, what moves with sizes, move) (canvas 2026-11-21, 2B + 5A) |
| `ModelsPage(props)` (`panels/settings/models_page.tsx`) | `.set-head`, `.fseg`, `.note-warn`, `.disk-table`, `.lic-table`, `.lic-sub`, `.chip.ok` / `.chip.warn` / `.chip.danger`, `.lic-links`, `.set-quiet` | settings › models: a `Segmented` *supported N / every known model N*, a `.note-warn` counting the supported models restricted where the studio is, a row per model (name with *starter · file* or *works, not tested* under it, what it is for, `ModelVerdict`, licence, `ModelLinks`), two `.set-quiet` lines (canvas 2026-11-21, D1) |
| `ModelLinks(props)`, `ModelVerdict(props)` (`shared/model_links.tsx`) | `.lic-links`, `.lic-made`, `.chip`, `.hint` | a model's page and licence as two outside links with `IconExternal`; its verdict chip with the condition (a credit, a cap) as a hint under it. Settings › models and game › licences' *the models* view draw them (canvas 2026-11-21, D) |
| `ContextMenu(props)` (`ui/menus.tsx`) | `.dd-list.ctx-menu`, `.ctx-head`, `.ctx-key`, `.ctx-sub`, `.ctx-more` | a right-click menu at the pointer; an item's `desc` is a second line, its `key` at the right; an item with `items` opens a submenu (`.ctx-sub`) beside its row, marked `.ctx-more`; its rows are `MenuButton`'s `MenuRow` (a `check` tick box, a `mark`, `on`); closed, it gives the focus back |
| `OptionCards(props)` (`ui/options.tsx`) | `.opt-cards` (`.grid`), `.opt-card` (`.art`), `.opt-dot`, `.opt-art` | a choice of a few options, each a card with a line saying what it does, where a card carries a picture (`art`, theme swatches) or truly needs more than a sentence; two to four short choices in a dialog are chips with one hint instead (desktop look G) |
| `SettingRow`, `SettingGroup` (`ui/setting_row.tsx`) | `.set-group` (`-title`), `.set-row`, `.set-row-name`, `.set-row-hint`, `.set-row-control`, `.set-row-warn`, `.set-row-icon`, `.set-added` | one setting in a rounded group: name and hint at the left, the control at the right, saved ✓ and the reason; a warn line that refuses nothing; a group's title over its rows; a name may lead with what it is (`.set-row-icon`, the rail's icon at 20px) and end with a `badge warn` *experimental*; `.set-added` is the quiet mono *added in 1.0.0* before the control (settings › features) |
| the settings side list (`panels/settings/settings.tsx`) | `.settings-nav`, `.set-nav-it` (`.dim`), `.set-nav-name`, `.set-nav-dot` (`.ok` `.err` `.testing`), `.set-nav-hits`, `.set-head` (`-icon`, `-words`, `-tools`), `.set-found-head`, `.set-row-crumb`, `.set-row-words`, `.set-row-error`, `.set-problem`, `.set-quiet`, `.set-foot` | a vertical `Tabs` of sections under group heads, each with a status dot and the search's hit count; a section's head (icon tile, name over purpose, tools); the search's hits under a crumb |
| settings' own fields | `.set-input-end`, `.conn`, `.set-stored`, `.set-folder-foot`, `.set-providers`, `.set-themes`, `.set-dark`, `.ta-*` | a field with its connection's state at its end; a stored key as a pill; FolderField's foot; the LLM provider's select and its hint (`.set-providers`); theme cards (`.ta-*`, the preview drawn in the theme's own colours) beside the dark mode switch |
| knob rows (`panels/settings/settings.tsx`) | `.set-knob`, ↺ | settings › behaviour: a `SettingRow` per knob, the control its kind implies (a `NumberField` with its unit, `Switch`, `Segmented` or `SelectBox`, two `NumberField`s for a size) at 132px, ↺ back to the default |
| model prompts (`panels/model_prompts_section.tsx`) | `.mp-top`, `.mp-split`, `.mp-list`, `.mp-group`, `.mp-row` (`.on`, `.locked`), `.mp-dot`, `.mp-refused`, `.mp-editor` (`-head`), `.mp-title`, `.mp-key`, `.mp-text`, `.mp-locked`, `.mp-vars`, `.mp-var`, `.mp-preview` | settings › model prompts (TODO canvas 2026-11-06, P1): a list by group (hairline panel, one lit row, an edited one an `accent-info` dot, a locked one tertiary with a lock) beside an editor panel: title, mono key, *reset to default*, a mono `TextArea`, the variables as mono `Chip`s, a preview block in mono on `bg-panel` |
| `KeyHints(props)` (`ui/key_hints.tsx`) | `.key-hints` (`.quiet`), `.bulk-dock` | the view's keys as `kbd` + words, a sticky band at the page's foot; `scope`, `only`, `lead` read the keymap as bound now; with the knob `shell.hints` off it is `.quiet`, carrying only its `dock` (the floating selection bar, `.bulk-dock`) |
| `KeyCapture` (`ui/key_capture.tsx`) | `.key-capture` (`.capturing`, `.fixed`), `.key-capture-wait`, `.set-keys` | a key as a button in settings › keys: its chord in mono; blue-ringed while it waits for the new keys; dashed and greyed with a lock when fixed |
| `NavRail(props)` (`ui/nav_rail.tsx`) | `.places`, `.place-run`, `.place`, `.place-head`, `.place-label`, `.place-badge`, `.place-mark` | the places rail, drawn from `lib/nav.json`; `.place-mark` an experimental place's flask in the `.place-badge` corner (a count keeps it; the flask moves left) |
| `LayersStrip(props)` (`shared/layers_strip.tsx`; the build stages' opacity in `stages/build/layers_strip.tsx`) | `.layers-strip` (`.folded`), `.layers-head`, `.layers-top`, `.layers-list`, `.layers-empty`, `.layer-row` (`.on`, `.hidden`, `.solo`, `.held`, `.locked`, `.fixed`, `.depth-1`), `.layer-fold` (`.blank`), `.layer-pick`, `.layer-thumb` (`.icon`, `.fill`), `.layer-text`, `.layer-name`, `.layer-kind`, `.layer-name-input`, `.layers-icon` (`.eye` `.on`, `.lock` `.on`, `.blank`), `.layers-foot`, `.layers-buttons` | a list of layers or things, top first: a row's thumbnail (a picture, or a kind's icon in `.icon`), name (typed over on a double-click or F2) and line, a lock (dim while open, lit when locked) and an eye; a row may stand under another (`.depth-1`) and one that holds others folds (`.layer-fold`); rows drag; a find field in `.layers-top`; the foot's first part (a stage's opacity, the board's relations), buttons and ⋯. Edit's paint layers, compose's (the base a row) and the board's list (`.bd-list`) |
| `SavePaletteDialog(props)`, `usePaletteImport`, `PaletteDots(props)` (`shared/saved_palettes.tsx`); `PalettesSection` (`panels/palettes_section.tsx`) | `NameDialog`'s, a hidden `input[type=file]`, `.look-dots` | saved palettes, kept for every game (canvas 2026-11-16, LA): colours named and saved, an extract-palette JSON chosen and imported, a palette's colours as dots; settings › palettes lists them as `SettingRow`s with rename… and remove… (`RemoveDialog`) and *import palette…* in its head |
| `RecolourPictureDialog(props)`, `RecolourView` (`shared/recolour_picture.tsx`, `recolour_view.tsx`) | `.dialog.tool.rcp-dialog` (`TwoPane`), `.rcp-view`, `.rcp-stage` (`.both`), `.rcp-canvas` (`.crisp`), `.rcp-side.colours-section` | *recolour…* on a picture: a tool in two panes: the picture on a checker ground left, its facts and a `Segmented` (`ViewModes`: recoloured, as it is, side by side) in the pane bar over it, the colour panel in the 320 column; `DialogFoot`: the outcome, cancel and the filled *keep the recolour* |
| `ColourPanel(props)`, `ColourRows(props)` (`shared/colour_panel.tsx`, `colour_rows.tsx`), `ColoursTab` (`stages/build/edit/panel_colours.tsx`); `RecolourDialog` (`recolour_dialog.tsx`) | `.colour-rows`, `.colour-row` (`.on`, `.locked`), `.colour-pick`, `.colour-shades`, `.colour-name`, `.colour-after`, `.colour-share`, `.colour-lock` (`.on`), `.colours-head`, `.colour-knobs`, `.colour-looks`, `.look-chips`, `.look-chip` (a `Chip`), `.look-dots`, `.look-keep`, `.hud-chip.recolour-chip` (`.on`); `.look-tiles`, `.look-tile` (`.on`), `.look-tile-art`, `.look-tile-name`, `.recolour-sets`, `.recolour-set`, `.recolour-new` | edit's colours tab. A **colour group row**: the group's shades as a strip (the button that picks it), its name (`InlineName`), a dot of what its colour becomes once moved, its share, a lock (dim until hovered or on) and a ⋯ `MenuButton`; hovering lights the group on the canvas. A **look chip**: a `Chip` with the look's moved colours as overlapping dots before its name. A **look tile** (the recolour dialog): the frame in the look's colours over its name, `.on` the one chosen |
| `ReorderList(props)`, `useReorder`, `Grip` (`ui/reorder.tsx`) | `.reorder-list`, `.reorder-row`, `.reorder-grip`, `.reorder-item` (`.held`, `.drop-before`, `.drop-after`, `.on-x`, `.on-y`) | things dragged into another order (sheet canvas O1): a row held by its grip (shown on hover or focus), the one held at .45, a 2px `--accent-brand` line above or below the row it lands on (`.on-y`), before or after a tile (`.on-x`); alt+arrow moves the focused one a place. `before` lands a thing before the one it is dropped on (a grid in any layout), `canDrop` limits where, `onLift` draws the drag picture, `item(count)` is the drop-only end. The sheet's sets and animations, its cells (F2a), animate's strip and the layers strip |
| `PanelGrip(props)` (`ui/panel_grip.tsx`) | `.panel-grip` (`.dragging`), `.panel-grip-chip`; the panel holding it is placed (`:has(> .panel-grip)`) | a side panel's right edge (board list width canvas W3): a 6px col-resize zone over it, a 2px `--accent-info` line on hover, focus and while dragged, the width in a mono chip (`--bg-panel-raised`, `--border-strong`) beside it while dragged; double-click gives the width back, ←/→ change it by 16px. The board's list (`LayersStrip`'s `grip`) |
| `Transport(props)` (`shared/anim_play.tsx`) | `.anim-transport`, `.anim-play` (`:disabled`, `.quiet`), `.anim-at` | the one play control under every picture (sheet canvas P2): a frame back, play / pause on `--accent-brand`, a frame on, then the `6 / 11` counter in mono (`.anim-at`, a `.count`); greyed while there is nothing to play; `quiet`, play is an icon button like its neighbours (edit's filmstrip) |
| `ViewBar(props)`, `PixelGrid` (`shared/anim_play.tsx`) | `.anim-bar` (a toolbar), `.anim-grid`; `.anim-pic`, `.anim-onion`, `.cp-onion`; `.checker.anim-behind-dark`, `.anim-behind-light` | the view row under one player (canvas MLVWGWDS26dGAm4NevsYAT, V1): `Transport`, then a `.hint` and a `Segmented` each for speed and zoom, `Switch`es onion skin and pixel grid, a `.hint` and `Segmented` behind, the caller's parts last (compose's move / turn after a `.grow`). Onion skin is the position before at 25% beneath; the grid a mid-grey line round each pixel from 3×; behind dark or light a chosen colour, not a token |
| `BoardDock` (`panels/board/dock.tsx`) | `.bd-dock`, `.bd-dock-adds`, `.bd-dock-zoom`, `.bd-dock-rule`, `.bd-tool` (`.icon`); `.bd-pen-bar`, `.bd-pen-dot` | the board's adds, draw and zoom, floating at the canvas' foot; while drawing the same dock is the pen's bar (`.bd-pen-bar`): pen or eraser, the stroke's size as a `.bd-pen-dot`, a `ColorBox`, done |
| `ActivityGrid(props)`, `KindBar(props)` (`ui/activity.tsx`) | `.activity`, `.activity-grid`, `.activity-week`, `.activity-cell` (`.none`, `.l1`–`.l4`), `.activity-months`, `.activity-legend`; `.activity-kinds`, `.activity-bar`, `.activity-key`, `.ak-<kind>` | a year of days as cells shaded by how much happened, and one bar split by event kind with its legend (the log's head, a game's activity) |
| stat tiles as a choice (`panels/log/usage.tsx`, `UsageTiles`) | `.activity-stats` holding `button`s (`.on`, `aria-pressed`; `.stat-name`, `b.mono`), `.use-key` | figures side by side that are also what is picked: the picked one ringed in `accent-info` (the log's usage periods); `.use-key` is a table row's colour square, keyed to the `KindBar` above it |
| `StatTiles(props)` (`ui/stat_tiles.tsx`) | `.stat-tiles` holding `button`s (`.on`, `aria-pressed`) with `.stat-dot <tone>`, `b.mono`, `.stat-label` | count tiles that filter, side by side on `--bg-panel` with a subtle border: a state's dot, the count at 16 px and its words; the picked one raised and ringed in `accent-info` (the jobs page's states); the tones are `running`, `waiting`, `you`, `failed`, `done`, and `stale`, a hollow amber dot |
| `ProgressBar(props)` (`ui/progress_bar.tsx`) | `.progress-bar` (its fill sliding, `.indeterminate`, while `percent` is null) | the page's one thin bar, 4px: info on `--bg-panel-raised`, a place's own colours by `--bar-fill` and `--bar-track` (brand on the jobs page and a coming card, a toast's track `--border-subtle`); `.upd-progress` is settings' 6px one |
| `StarButton(props)` (`shared/star_button.tsx`) | `.star-btn` (`.on`, `.inline`) | the round star on a thumbnail, shown on hover and always once on; `inline` in a row of actions (compare, the viewer's head) |
| `TileSize(props)`, `tileClass` (`shared/tilesize.tsx`) | `.tile-size` (a `.fseg`), `.tiles-s`, `.tiles-m`, `.tiles-l` | the S · M · L switch over a grid, remembered per place; `-` / `=` step it |
| `FilterBar(props)` (`shared/filter_bar.tsx`) | `.fbar`, `.fbar-row`, `.fbar-search`, `.fbar-sep`, `.fbar-find` | starred-only, tag chips and search over a list; `NoMatch` when a filter hides all |
| `ScopeBar(props)` (`shared/gallery_scope.tsx`) | `.fbar.scope`, `.fbar-row`, `.fbar-sep` | the picker's run and pipeline filters, on `FilterBar`'s rows |
| `PipelinePick(props)` (`shared/pipeline_pick.tsx`) | a `.hint` caption, a `SelectBox variant="chip" multiple` (`.pipeline-pick`); its rows `.dd-icon` + `.k-icon.k-<kind>`, `.dd-label`, `.dd-desc` | the *pipeline* filter in the assets' bar and `ScopeBar` alike: *any pipeline* first, then each pipeline's kind mark, name and count on one line |
| `ShowMenu(props)` (`shared/show_menu.tsx`) | `.show-menu` (a `MenuButton`'s list) | what a place's tiles say, ticked per part and remembered, with reset |
| `CheckGrid(props)` (`ui/check_grid.tsx`) | `.check-grid` (a table of `Check`s) | ticks of rows by column; settings' *check grid* row |
| `BulkBar(props)`, `RemoveSelected` (`shared/bulk_bar.tsx`, `shared/marks.tsx`) | `.bulk-group`, `.bulk-tag`, `.bulk-input`, `.bulk-build`, a `SelectionBar`'s `.bulk` | actions on the selected tiles: tag, build sprites, *remove N…* last (danger); a button shows only when its handler is passed |
| `Spinner`, `Segments` (`shared/job_parts.tsx`) | `.jspin`, `.segs`, `.seg` (`.ok`, `.run`, `.fail`, `.hold`, `.abort`, `.skip`) | how far a job has got: the turning ring, a run's segments |
| `StatusTag(props)`, `StagePips`, `StepPips`, `Ring`, `Avatar` (`shared/catalog_status.tsx`) | `.st` (`.none`), `.sq`, `.stage-pips`, `.steps`, `.ring`, `.avw` (`.mini`) | a catalog entry's status, coverage and progress marks |
| `SlotRow(props)`, `ItemChip(props)` (`stages/catalog/item_parts.tsx`) | `.slot-row`, `.slot-name`, `.slot-how` (two `.fseg`s); `.item-chip` (an `Avatar`, `b`, `.hint`, an `.icon-btn`) | one of a character's slots (looks canvas 2026-11-17): its name, the item in it as an `ItemChip` or a `SelectBox` to pick one, attached / drawn in and front / behind; an item chip is a picture, a name, a line and × to take it out. A character's details list one per slot (`items_section.tsx`) |
| `VariationChip(props)`, `FollowsMark(props)` (`shared/variation_parts.tsx`) | `.fchip.var-chip` (an `Avatar`, `.var-chip-text`: `b`, `.hint`) in a `.var-strip`; `.follows-mark` (`IconLink`, words) | a character's family (variations canvas 2026-11-17): a chip is one of it in the strip under its name, its portrait (32px) and two lines (its name, what it owns and follows); a FollowsMark is what a variation's followed card or cell says (*the base's*), the card or cell itself dashed and faded (`.cat-sheet-card.follows`, `.cat-cell.follows`) |
| `TagChip(props)` (`ui/chip.tsx`) | `.tag-chip.live` | a tag that is set, with its clear × |
| `KeptTagChip(props)` (`ui/chip.tsx`) | `.tag-chip.live`, `.tag-chip.struck` | a tag kept (its ✕ strikes it) or struck: the live chip's size, dashed, quiet and drawn through, its ✓ keeps it again |
| `SavedQueries(props)` (`shared/saved_queries.tsx`) | `.saved-query`, `.plib-meta`, `.tag-row` | a search kept under a name (the library's collections, the prompt library's saved searches) |
| `Options`, `useAnchoredList` (`ui/anchored_list.tsx`) | `.dd-list`, `.dd-opt` (`.dd-hi` lit), `.dd-main`, `.dd-icon`, `.dd-desc`, `.dd-detail`, `.dd-group`, `.dd-divider`, `.dd-tick`, `.dd-empty` | the list under `SelectBox`, `ComboBox`, `ColorBox`, `MenuButton` and `QueryInput`, fixed to the window, never clipped; `.dd-thumb` an option's picture |
| `PickerBody(props)`, `PickerDialog(props)`, `PickOneDialog(props)` (`shared/picker.tsx`) | `.pkr`, `.pkr-sided`, `.picker` | choose pictures…: a dialog's two panes (places, filters, tiles and size left, the picture pointed at and its prompt right; `PickerDialog` the `tool` dialog around it, with the caller's `DialogFoot`), or inline in a step; `PickOneDialog`, one picture chosen with a click |
| `Shelf(props)`, `ShelfPictures(props)` (`shared/shelf.tsx`), `ShelfSounds(props)` (`shared/shelf_sounds.tsx`) | `.shelf` on a docked `.cat-drawer`, `.shelf-panel`, `.pkr.on-shelf`, `.shelf-sound` | what is kept, beside the canvas it is put on (the board): tabs, the picker in a narrow shape, sounds as rows to hear; a click adds, a drag places, it stays open |
| `History(props)` (`shared/history.tsx`) | `.hist`, `.hist-summary`, `.hist-chain`, `.hist-card` (`-main`, `-text`, `-title`, `-meta`, `-when`), `.hist-thumb` (`.k-frames`, `.k-build`), `.hist-file` | what an item was made from, a pill per step, and what was made from it |
| `WaitBand(props)`, `RunAskBand(props)` (`shared/run_ask.tsx`) | `.replace-ask.wait-band` (`.rc-parked` the recipes place's margin, `.run-ask` assets'); the recipes place's own layout is `.rc-place`, `.rc-form`, `.rc-fields`, `.rc-side`, `.rc-made`, `.rc-parked`, `.rc-planner` (`panels/recipes/`) | a recipe run waiting for the person, at the head of assets and under the recipes place's steps |
| `ClipPickBand(props)` (`stages/build/clip_band.tsx`), a new part | `.clip-band`, `.clip-band-text` | one line under the set bar while pick is open on a set just made from a clip: `--accent-info` border on `--accent-info-bg`, `--radius-md`, 12.5 px text with the set's name bold and the range mono, then `.btn.text.small` ways on and an `.icon-btn` ×; `role="status"` |
| `FoldBand(props)` (`stages/build/fold_band.tsx`), a new part | `.clip-band.fold-band`, `.clip-band-text` | the same band under the set bar, offered once on a set made the old way (a remove background, resize or normalise as a set of its own; A1): *<set> was made from <source> as a set of its own. Fold it into <source> as v<n>?* (*v<n>–v<m>* for a set with versions of its own), the names bold and the version mono, then *fold into <source> as v<n>* (`.btn.tonal.small`, not wrapped; asks with `RemoveDialog` when something cannot come along) and *keep it as a set* (`.btn.text.small`); `role="status"` |
| `SaveSplitButton(props)`; `saveMenuItems` (`stages/build/edit/new_set_menu.tsx`) | `.split.split-btn.filled.save-split` (the save grows, its words wrap; the caret beside it, `--accent-brand` like the button) | a save of the set with its caret (A1, 3A), a `SplitButton`: the edit foot's save (`filled`, the page's one; the others are tonal), edit's *remove background · save v<n>*, *resize · save v<n>* and normalise's *normalise N frames · save v<n>* and crop's *crop N frames · save v<n>* save the set's next version, and red (`danger`, `.split-btn.danger`) in the remove frames dialog's foot (*remove frame 2 · save v8*), the label saying *replace v<n>* when that is chosen; the caret holds *save as v<n+1>* / *replace v<n>*, *remember for <set>* and *save as a new set…*, which asks a name (`NameDialog`). The caret is drawn with the `MenuButton` it is handed (the host's, in its island, on the edit page); with none, a plain filled button |
| `ViewerShell(props)` (`shared/viewer_shell.tsx`) | `.lbx-scrim`, `.lbx-panel`, `.lbx-head`, `.lbx-title`, `.lbx-body`, `.lbx-foot`, `.lbx-nav` (`.prev`, `.next`), `.fsv-strip`, `.fsv-cell` (`.on`), `.fsv-bar`, `.fsv-at`, `.fsv-fps` | the frame of every full-size viewer: scrim, stage, panel with head, tabs, body and foot, the arrows, a strip that follows the one shown, the play bar (`FramesBar`); also pick's picks viewer; it takes the focus as it opens and gives it back as it closes, and says no keys |
| `ViewerPage(props)` (`shared/viewer_page.tsx`) | `.pic-page`, `.pic-head`, `.pic-main`, `.pic-stage`, `.pic-foot`, `.pic-side`, `.takes-line`, `.pic-take` (`.on`, `.wait`) | a thing opened in the window, over its place's column: head with back, name, views and actions; the stage, its takes under it and the bar at its foot; a 320px pane |
| `PageBody(props)` (`shared/viewer_page.tsx`) | `.pic-main`, `.pic-stage`, `.pic-foot`, `.pic-side`; `.cat-pic` boxes it on a character's page | `ViewerPage`'s stage, bar and pane without its head, for a view another page holds (a character's sides and moves) |
| `SidesView(props)` (`stages/assets/picture_sides.tsx`) | `.side-grid`, `.side-cell` (`.empty`, `.wait`, `.on`), `.side-name`, `.side-n`, `.pic-acts` | the sides of a picture, 3×3 round it: an empty place is dashed and chosen in the info tint, one on its way raised, one with a picture on the checker with its name and *2 of 4* in the corners |
| `CharacterMoves(props)` (`stages/assets/picture_moves.tsx`) | `.mv-list`, `.mv-row` (`.on`), `.mv-name`, `.mv-needed`, `.mv-add`, `.mv-clip`, `.mv-shared`, `.mv-missing`, `.pic-take.clip` | a row a thing to make, its takes in the row: a character's moves, the pane beside for the one clicked, the sheet in the rows' place |
| `FrameSetViewer(props)` (`shared/frameviewer.tsx`) | `.fsv`, `.fsv-main`, `.fsv-img`, `.fsv-bar`, `.fsv-at`, `.fsv-fps`, `.fsv-facts`, `.fs-used` | a frame set's frames big, one at a time, on `ViewerShell` |
| `VersionSelect(props)`, `SetVersions(props)` (`shared/frameset_versions.tsx`) | a `SelectBox` (`.version-select`, `.setbar-version` in the set bar) whose options carry `.dd-thumb`; `SetVersions`: `.lbx-block`, `.fs-version-acts`; `variant="band"`: `.fs-band-versions` | the one way a set's version is chosen, in edit's set bar, the assets band (`Captioned` *version*) and `FrameSetViewer`'s panel: newest first, each with its first frame, *v<n>*, its kind as a `.chip.mark` (a small mono tag on no fill with the strong border: `import`, `pick`, `edit`, `back`, `nobg`, `32`, `art`, `h64`; A1) and what made it, and its line (the current, edit's, when). The viewer's `SetVersions` adds, under an older one shown, *make v<n> the current* and *show the current*. In the set bar each row also says its size (`.dd-desc`, mono, at the row's end) and, when it can go, has an × (`.icon-btn.dd-remove`, *remove v<n>*; D1) |
| `RemoveVersionsDialog(props)` (`shared/version_remove.tsx`), a new part | a `RemoveDialog` whose body is `.version-ticks`: a `.version-tick` row per version (a `Check` with *v<n>*, its `.chip.mark` and what made it; `.version-size`, mono; `.version-kept`, why it stays), `.version-tick.kept` at 60% with its tick disabled | removing a set's versions (D1, D2): every one that can go ticked, or a row's × its own alone; what the ticked ones free over the list; *remove N versions* |
| `RemoveFramesDialog(props)` (`stages/build/edit/remove_frames_dialog.tsx`), a new part | a `RemoveDialog` whose body is `.remove-frames` (a wrapping row of 48 px `.remove-frame` tiles, a `Thumb` each on `--bg-input` with the strong border; `.remove-frame.gone` at 45% in a 2 px `--accent-danger` border) and the line of what goes; its foot's red button is a `SaveSplitButton` with `danger`, given through `RemoveDialog`'s `confirm` | taking frames out of a set in edit (F1): *remove frame 2 from <set>?*, *remove frame 2 · save v8* (*· replace v7* when the caret says so) |
| `SheetTile(props)` (`stages/assets/frame_sets_parts.tsx`) | `ImageTile`'s `.gallery-tile.static.fs-sheet-tile`, `.kind-badge.fs-badge.fs-sheet`, `.fs-cap` | a sheet among the assets' frame sets *by source*: its picture, *N frames · N animations* or *not packed yet* |
| `AnimPlayer(props)` (`shared/anim_player.tsx`) | `.anim-stage`, `.anim-sprite`, `.anim-fallback`, `.anim-stage-say`, `.anim-bar`, `.anim-strip`, `.anim-facts` | one animation file big, frame by frame (onion skin, grid, there and back, frame ms), on `ViewerShell` |
| `Sprite(props)`, `PlayBar(props)` (`shared/anim_play.tsx`) | `.anim-sprite` (`.loading`), `.anim-bar`, with `Transport`'s `.anim-transport` | an animation drawn frame by frame on a canvas on a view's shared clock, and the bar that plays, steps, zooms and backs every `Sprite` of the view (a `ViewBar` without onion skin or grid) |
| `ClipStage(props)` (`shared/clip_player.tsx`) | `.clip-stage`, `.clip-view`, `.clip-video`, `.clip-player`, `.clip-out` | a clip played in the viewer: speed, zoom, a seek bar with the frame pointed at, a frame kept as a picture |
| `ClipSeekBar(props)` (`shared/clip_controls.tsx`) | `.clip-seek`, `.clip-seek-track`, `.clip-seek-preview`, `.clip-out`, `.clip-end`, `.clip-playhead` | a clip's seek bar (TODO canvas 2026-11-16, SA): a thin track, the part played `--accent-info`; pointing shows that frame floating above the pointer with *frame N · m:ss.cc* (`--bg-panel-raised`, `--shadow-snackbar`, `--radius-md`; no fade under reduced motion) |
| `FilmBand(props)` (`stages/build/film_band.tsx`) | `.film-band`, `.film-band-end`, `.clip-out`, `.clip-end`, `.clip-playhead` | a clip as a band of small pictures, 40 px high: the stretch in use between two drag ends, the rest shaded, a brand line at each frame chosen |
| `TrackStage(props)`, `TrackTile`, `TrackWave` (`shared/track_player.tsx`) | `.track-head`, `.track-wave`, `.wave-bars`, `.track-btn` (`.big`), `.track-pill`, `.track-time`, `.track-foot`, `.track-tile` (`-wave`), `.track-len`, `.track-sung` | a track in the viewer and at size: its wave, play, time, and the song's sections |
| `PlayButton`, `SeekSlider`, `SpeedChoice` (`shared/play_controls.tsx`) | `.track-btn` (`.big`, `.small`); the slider takes its class from the caller (`.clip-seek`, `.track-wave`); `SpeedChoice` is a `Segmented` | the media players' shared parts: one round play / pause, one seek slider (keys ←/→ and Home/End, `aria-valuetext`), one speed row (¼× ½× 1× 2× for a clip or a track; an animation ½× 1× 2×, its player adds 6–15 fps for every frame alike) |
| `KeepButton(props)` (`shared/marks.tsx`), a new part (review 2026-12-20) | `.btn` (`.filled`; kept `.tonal.on`, `aria-pressed`; `small`) | keep, or *kept ✓* once kept: the viewer's foot and details, a compare column, the assets pane; `label` names it where two stand side by side (*keep A*, *keep B*) |
| `PromptChat(props)` (`shared/prompt_chat.tsx`) | `.pchat`, `.pchat-thread`, `.pchat-turn`, `.pchat-who`, `.pchat-answer`, `.regen-foot` | a thread with the writer about one prompt; each answer shows its diff (`PromptDiff`'s `.pdiff`) and *use* takes the latest |
| `PromptDiff(props)` (`shared/prompt_diff.tsx`) | `.pdiff`, `ins`, `del` | the word diff of two prompts (versions, the writer's answers) |
| `RotateDialog(props)` (`shared/rotate_dialog.tsx`) | `.rot`, `.rot-asking`, `.rot-pick` | a picture turned to its other sides: the direction pad, a pick per side , the turnaround as a frame set |
| `DirectionPad(props)`, `DirectionArrow(props)` (`shared/direction_pad.tsx`) | `.dpad`, `.dpad-cell` (`.on`, `.here`), `.dpad-centre`, `.dpad-arrow` | eight sides as a 3×3 pad round a small thumb, each an arrow and a name; a chosen one in `.fchip.on`'s look, the one the picture faces dashed. Change view's ask (`RotateSides`, `shared/rotate_sides.tsx`) puts a row of words per chosen side beside it: `.rot-sides`, `.rot-pad`, `.rot-rows`, `.rot-row` (`.other`), `.rot-row-name`, `.rot-more`; the picture large on the left, `.rot-in`, `.rot-picture` |
| `MakeDialog(props)` (`shared/make_dialog.tsx`) | `.make-dialog`, `.make-page`, on settings' `.settings`, `.settings-main`, `.settings-page` | pictures added to the catalog as a character, an asset or a background, a side list of kinds |
| `AssignDialog(props)` (`shared/assign_dialog.tsx`) | `TwoPane`, `.assign-preview`, `.assign-anims`, `.assign-taken` | a tool in two panes: the picker or the chosen sheet on a stage left, the anim type and directions right; the foot says *N <type> slots of <owner>* and commits *assign to N slots*, red *replace N slots* where a slot is taken |
| `AssignMenu(props)` (`shared/assign_menu.tsx`) | a `ContextMenu` under the button, its rows with `.dd-thumb` | an animation put on a slot whose character, anim type and direction are known: a pick assigns |
| `ContactSheetDialog(props)` (`shared/contact_sheet.tsx`), `FolderDialog(props)` (`shared/exportdialog.tsx`) | a `rows` dialog: `FormRows` (a layout `.fseg`, two `NumberField`s in `.set-knob`, an "under each" `.fseg`; at one scale a select and `FigureTable`, a `DataTable`) and `DialogFoot`; the folder one a `.form-col` with `FolderField` | export's two ways that ask (approved D10 as A): a contact sheet in a grid or at one scale (canvas WmxaWTcH, A); in a browser, the folder to copy into. The way is picked on the selection bar's *export* menu (`exportMenu`) |
| `NotGoing(props)` (`shared/not_going.tsx`) | `.field-cap`, a `.hint` a row | what an export or a sync leaves out and why, under its files: the Godot tab, about's sync dialog; a recorded line by its words, with who says it and in which dialog |
| `GameExport(props)` (`shared/game_export/`) | a `tool` dialog: `Tabs`, `.game-table`, `.table-group`, `.game-said`, `Segmented`, `Tick`, `DialogFoot` | the game export, opened from coverage and from the sound place: a tab per kind of thing it writes (*sheets*, *sounds and lines*), then a tab per list file (*assets.json*, *sounds.json*), the choices in one column at the right; *sounds and lines, with sounds.json* under *also* takes both sound tabs along (sounds in the game export canvas 2026-12-29, A1 to A6) |
| `ExportButton()` (`panels/sound/export_button.tsx`) | `.btn.tonal` | the sound place's way into the export, opened on its sounds; in a Godot game a link *sync…* to the Godot tab (canvas 2026-12-29, W1) |
| `BoardExportDialog(props)` (`panels/board/export_dialog.tsx`) | a `rows` dialog: `FormRows`, `.bd-export-what`, the format as a `ChipGroup` with one hint, `DialogFoot` whose outcome is `.bd-export-file` (the file's name, mono) | |
| `BuildSheet(props)` (`shared/handoff.tsx`) | a `tool` dialog: `TwoPane`, the frames a `PickGrid` (`.handoff-grid`), `.handoff-choices`, `.handoff-note`, `.lk-*` (likeness), `DialogFoot` | renders handed to the build stages: the frames, how alike they are, where they go |
| `IfTaken(props)` (`shared/replace_set.tsx`) | `Captioned` over a `ChipGroup` (`.handoff-choices`), `.hint.warn.if-taken-goes` | *if the name is taken*: *add to it · replace it · new name*, in the same place wherever a set is made; once *replace it* is chosen on a taken name, what goes with the old frames is said under it |
| `SetNameField(props)`, `TakenHint(props)` (`shared/replace_set.tsx`) | `Captioned` (`.field-col`, `.field-cap`) over a bare `TextField`, `.handoff-free` | the name a frame set is made under (`useSetName`), and beside its caption whether the name is *free* or *taken*: import, a mirrored copy, frame edit's results |
| `CopyFromGame(props)` (`shared/copy_from_game.tsx`) | a `tool` dialog (pictures) or `chooser` (prompts): `TwoPane`, a `PickGrid` or `.copy-list`, `.copy-search`, `.copy-detail`, `.copy-chosen`, `DialogFoot` | copying another game's library or prompts in |
| `SourcesPanel(props)`, `SourcesDialog` (`shared/games.tsx`) | `ListRow`s, `.src-body`, `.src-more`, `.src-add-foot` | the folders the open game reads, as the game's tab or a dialog |
| `PruneSheet(props)` (`shared/prunesheet.tsx`) | `.prune-rules`, `.prune-rule` (`.risk-<level>`), `.prune-rule-text`, `.prune-rule-size`, `.remove-body` | disk space freed by the prune rules, each rule with its risk and size |
| `RemoveSheet(props)` (`shared/removeset.tsx`) | `RemoveDialog`'s `.remove-body` and its table | frame sets removed, the bytes that go as its table |
| `BelongsToDialog(props)` (`shared/belongs_to.tsx`) | a `rows` dialog: `FormRows`, a `FormRow` + `SelectBox`, `DialogFoot` | *belongs to…* on a frame set: the game's characters in a `SelectBox` (a variation under its base, *no character* first), the foot saying where the sets are grouped, *cancel* / *save* |
| `RemoveDialog`'s `used` (`shared/remove_dialog.tsx`) | `.remove-used-lead` (a line in `--accent-warn`), `.remove-counts.remove-used` (the counts table, its border `--accent-warn` at 55%) | what still uses the thing and is left without it: names (*character Fox (portrait)*) or kinds with counts, under what goes with it; null while it is asked (the yes waits), not drawn when nothing uses it |
| `CatalogRemoveDialog(props)` (`shared/catalog_removal.tsx`) | `RemoveDialog` with both tables | a character or an area removed from the catalog: what goes with it and what stays without it, counted by the server |
| `PipelinesTab(props)`, `LacksBadge` (`shared/pipelines_table.tsx`) | `.disk-table.pipes-table`, `.pipes-name`, `.p-icon` (`.k-<kind>`), `.pkinds`, `.pipes-actions`, `.whose` (`.whose-<who>`), `.badge.warn` | the game's pipelines table; `LacksBadge` names what ComfyUI lacks to run one |
| `ServiceNotice(props)` (`ui/service_notice.tsx`) | `.service-notice` (`.down`, `.key`, `.untested`, `.paused`, `.saved`; `.compact`), `.service-notice-text` | one inline notice for a service that does not answer, one look in every state (a warn-tinted band with a `--accent-warn` border): *not reachable* and *key refused* are alerts; *untested*, *paused* (the pause mark) and *saved values* a status. `title` in bold first, `actions` at its end; `compact` is the one-line form without buttons |
| `RunsOnSelect(props)`, `RenderHostSelect(props)` (`shared/host_select.tsx`) | `SelectBox` `.host-select` with `.dd-dot`s | which saved ComfyUI work goes to: a pipeline's own in the pipeline step's card and the pipelines table, a tab's by the render button after a quiet *runs on*; neither is drawn while one ComfyUI is saved |
| `ComfyNotice` (`shared/comfy_status.tsx`) | `ServiceNotice` `.comfy` | ComfyUI's notice where a render, a describe, a refine or a split starts, with *ComfyUI settings…* and *check again*; `compact` in the dialogs that render (edit with a pipeline, change view, make moves, make's describe, likeness, the prompts list). The render bar then shows no state pill (the notice says it) and its button is off meanwhile |
| `ModelNotice` (`shared/model_status.tsx`) | `ServiceNotice` `.model` | the notice an action that asks the model shows while no model is known to be ready: an alert with no key (*key*) or a failed test (*down*), a status when never tested (*untested*); *settings › LLM…* opens settings there |
| `SavedValuesNotice` (`shared/render_params.tsx`) | `ServiceNotice` `.saved.compact` | over a pipeline's optional parameters while ComfyUI is not reachable: the fields are the saved values |
| `StatusPanel` (`app/status_panel.tsx`) | `.status-pop` (a `.dd-list`), `.status-group`, `.status-row` (`.ok`, `.danger`, `.warn`, `.info`, `.unknown`), `.status-dot`, `.status-row-name`, `-line`, `-more`, `.status-pop-foot` | **status panel**: the `role=dialog` popover a status bar item opens over itself (canvas 2026-11-21, S3; desktop look 2026-12-04, T5), groups under a `.card-label` (*connections*, *this game*, *the app*; an empty one is not drawn), a **status row** per source: a dot (`--accent-ok` up, `-danger` down, `-warn` behind or held, `-info` news, `--border-strong` not known), the name, a state line, one `btn text small` action (a second, ComfyUI's *change host…*, sits in the line). Foot: a hint and *settings › connections →* |
| `StatusBar(props)` (`ui/status_bar.tsx`), a new part | `.status-bar`, `.status-bar-line`, `.status-bar-item` (`.ok`, `.warn`, `.danger`, `.info`, `.unknown`), `.status-dot` | **status bar** (desktop look 2026-12-04, T5): 26px across the window's foot, `--bg-bar`, a `--border-subtle` top rule, 11.5px `--text-secondary`. Left: the place's line (`usePlaceStatus`), cut with an ellipsis. Right: items 20px high, a 7px dot then words, `--bg-panel-raised` on hover and while their panel is open (`aria-expanded`). The rails and the guide drawer end above it; the key hints and the selection bar dock above it, inside the place |
| `CommandSearch(props)` (`ui/command_search.tsx`), a new part | `.command-search`, `.command-search-text`, `kbd` | the title bar's search, between the game's name and the actions: a 28px field-shaped button (up to 360px) in `--bg-input` with a `--border-input` ring, a search icon, *search or run a command* in `--text-tertiary` and the palette's key in a mono `kbd` (the settings search's look); it opens the ctrl+K palette |
| `WindowControls` (`ui/window_controls.tsx`), a new part | `.window-controls`, `.window-btn` (`.close`) | the desktop window's minimise, maximise or restore, close, flush at the title bar's right end (the bar drops its right padding in the window): 46px wide, the bar's full height, a 12px 1.5-stroke glyph in `--text-secondary`; hover `--bg-panel-hover`, close `--window-close` with `--window-close-text`. Above a dialog's scrim (z 35), so the window can always be closed. In a browser it draws nothing. In the window the bar wears `--wails-draggable: drag` (`.in-window .title-bar`), its controls `no-drag` |
| `TitleBar` (`app/title_bar.tsx`) | `.title-bar`, `.app-mark`, `.title`, `.subtitle`, `.bar-group`, `.bar-rule`, `.bar-icon`, `.activity-btn` (`-label`, `-badge`), `.log-btn` (`.error`) | the band over the window: mark, the game's name, the scope groups of actions split by a rule, jobs and the log |
| `GameMenu` (`app/game_menu.tsx`) | `.game-crumb` (a `MenuButton`), `.game-crumb-name`, `.crumb-sep` | the game's name and its menu, first in the title bar's middle: this game, other games, open…, all games… |
| `GameWindowDialog` (`app/game_window_dialog.tsx`) | `.game-window-dialog` (a `Dialog size="question"`) | *open meadow*: this window, new window or cancel, and *remember my choice* |

The board's own pieces are under [The board](#the-board-asset-workbench).

Every one of them is described, with props, in [`../spec/component-catalog.md`](../spec/component-catalog.md).

## Cards and fields

The layout the extract stage and settings use: panels laid side by side.

| class | what it is |
| --- | --- |
| `.cards` | the row that holds cards: a 440px settings column, the rest to the `.wide` card |
| `.card` | a bordered panel; `.wide` sizes it |
| `.card-label` | a small uppercase panel caption |
| `.fields` | a grid of knobs, label above control, two or three to a row |
| `.field` | one stacked label+control; `.field.row` puts them side by side |
| `.field-cap` | the caption over a control or a group: `label.field`'s look, one style in every dialog |
| `.pills` | a segmented choice inside a card or panel (the build steps) |

## Stage content

### pick — the thumbnail grid

| class | what it is |
| --- | --- |
| `.grid` | the thumbnail grid; cell size driven by the `--cell` variable |
| `.cell` | one frame; `.selected` gets a blue border and a ✓, `.suggested` reveals its `.mark` |
| `.run-a` / `.run-b` | on a `.cell`: alternate runs, told apart by the strip along the cell's foot (only `.run-b` draws one; `.run-a` is the plain cell) |
| `.thumb-badge` | the run + sharpness readout across the cell's foot (mono), shown on hover or focus |
| `.mark` | a brand ring on a suggested frame that is not picked |
| `.grouping-toggle` / `.knobs-more` | the run-grouping summary button, and the knob line it opens |
| `.size-chip` / `.size-note` | how tall the character is: a mono chip (`.warn` past the band, `.ok`, `.filter` a toggle) on the header, a cell's `.size-badge` and a tray pick's `.pick-drift`; the note above the grid with its off-size filter and "normalise on save" |
| `.size-info` | what a size asked for comes to, under edit's size panel: a plain panel line |
| `.picks-tray` | the tray pinned to the page's foot: `.pick-chip`s (a `.pick-thumb` and its `.pick-drop` ×), the `.picks-play` loop, `.picks-save` |

### edit — the workspace

The densest surface: `.edit-page` holds an `.edit-options` bar, an `.edit-body`
of a `.tool-rail`, the `.edit-viewport`, an `.edit-panel`, and a `.filmstrip`.

| class | what it is |
| --- | --- |
| `.edit-options` | the options bar that follows the current tool: `.tool-options` scrolls sideways, undo and redo stay pinned |
| `.tool-name` / `.tool-glyph` | the active tool's name and its accented glyph |
| `.tool-rail` / `.tool` | the vertical tool rail; `.tool.on` is active, its key is in the tooltip; `.rail-sep` divides groups |
| `.edit-viewport` | the checkerboard canvas area; `.hand` sets the grab cursor |
| `.frame-wrap` / `canvas.pixels` | the frame, drawn pixel-perfect (`image-rendering: pixelated`) |
| `.bg-preview` / `.bg-preview-tint` | the background preview over the frame: right of a `SplitHandle` the frame keyed (`.bg-preview-after`), what goes in `--accent-danger` at 40% |
| `.stray-marks` / `.stray-mark` | the strays tab's finds: a 1.5px box each in its kind's colour (`.leftover`, `.speck`, `.pinhole`, `.odd`), `.kept` dashed, `.at` the one *next find* is on |
| `.stray-kind` / `.stray-key` | a strays kind's row in its `Check`: the name, its marks' colour, the count at the right |
| `.film-strays` | a film tile's count of strays, a `.hud-chip` in the picture's lower left corner |
| `.brush-cursor` | a ring showing the brush at its real size |
| `.hud` / `.hud-chip` | corner overlays: the frame's size, the character's height; `.saved-size` (*preview 32×32*) while the size tab shows; `.hud-chip.selected` the pixels selected (a click opens the selection section) and its deselect |
| `.brush-cursor.pixel` | the pencil's and picker's pointer: a square on the pixel it acts on |
| `.pixel-grid` / `--grid-line` | the lines between pixels over the frame, drawn from 8× zoom; the token is stage-only, one value a theme |
| `.hud-chip.readout` / `.readout-swatch` | the pixel under the pointer: x, y and its colour |
| `.zoom-box` | the zoom stepper: `.zoom-step` − and + icon buttons, `.fit` and `1:1` buttons, a `.gridtoggle` (`.on` when the grid shows) and `.zoom-label` |
| `.edit-panel` | the right properties panel, a `PanelTabs` (`.ptabs`; `.folded` an icon column): each tab a `.panel-body`, a `.tab-foot` (`.pinned`: in sight while the rest scrolls) for its one main button, tonal, a sticky `.panel-foot` |
| `.fold-chev` | `FoldSection`'s chevron (`ui/fold_section.tsx`), which `.fold-more` turns too; edit's panel no longer folds its parts (tabs since 2026-10-31) |
| `.dialog-body.form-col` | a dialog's body as one column of fields (desktop look G): 12px between fields, a field's hint 4px under it, checks packed under their `.field-cap`; the export, import and connection dialogs |
| `.fold-more` | the disclosure for a section's seldom-touched knobs, naming them |
| `.knob-row` | a panel knob on one row: `.row-label`, the control, `.row-value`; `.pill-row` for a label and its `.pills` |
| `.btn.square` | an icon button beside a section's main button |
| `.history` / `.history-item` | the op list: `.history-n`, `.history-label`, `.history-at` (its time); `.on` is current, `.undone` is dimmed |
| `.tab-cap` / `.tab-count` / `.tab-big` | a tab's small caps head, and its count line (a big mono number and what it counts) |
| `.sel-act` | the selection's *do to it* buttons, each its icon and word |
| `.ba` / `.ba-box` | size's before → after at one scale (`.before`, `.after`), `.ba-dims` under each |
| `.film` / `.film-head` | edit's filmstrip (`Filmstrip`, `FilmHead`): one head of `.film-part` groups (what is checked, `.film-count`; the play; the heights, `.film-median`, `.film-off`) over the cells |
| `.filmstrip` / `.film-tile` | a cell a frame: `.film-pic` and under it `.film-cap`; `.on` outlines the open frame, `.checked`, `.off` off the set's height, `.new` a picture not saved yet (`.film-new`) |
| `.size-guides` / `.guide` / `.guide-box` | the lines over the canvas with *guides* on: the set's median, the foot line and the frame's character box |
| `.film-height` | a frame's character height in its caption; `.film-tile.off` makes it amber, with ↓ or ↑ |
| `.anchor-layer` / `.anchor-chips` | the anchors tool's marks over the frame: `.mark-box.hurt` solid green (can be hit), `.hit` dashed amber (hits), a white crosshair for the pivot, amber diamonds for points; chips beside them placed by zoom |
| `.mark-handle` / `.mark-ring` / `.mark-lasso` / `.lasso-pop` | polygon corners, the ring that closes it, the dotted freehand loop, and the popover with the simplify slider |
| `.film-marks` | a frame's marks in its caption, each only when there is one: `.has-work` (hand work or a key), `.has-anchors` |
| `.mark-row` / `.mark-pick` / `.mark-x` | the anchors fold's list of the frame's marks, the selected row (`.on`) lit as on the canvas, a dimmed `.ghost` row for a named point not placed here |
| `.mark-fields` | the inspector under the list: the fields of the selected mark only |
| `.data-table` / `.frame-data` | pack's data view: a row per frame of rect, pivot, boxes and points |
| `.tile-check` / `.tile-num` | the check box and the frame's number in a film cell's caption |

### pack — the sheet preview

| class | what it is |
| --- | --- |
| `.stats` | the line describing the sheet (sprite count, shape, dimensions) |
| `.occupancy` | the fill bar showing how much of the sheet is sprite (brand) |
| `.checker` | the composed sheet on a checkerboard, recomposed for every knob |
| `.pack-grid` / `.pack-cell` / `.pack-cell-n` | a grid sheet's cells over the preview: dashed `--accent-info`, each numbered from 1 on the `--on-media-*` wash |
| `.pack-grid.movable` (`.boxes`) / `.pack-cell.reorder-item` (`.held`, `.empty`) | the cells take the pointer (sheet canvas F2a): a cell dragged before another moves its picture; the held one dashed `--accent-brand` and dimmed; `.empty` the drop-only end of a set; `.boxes` the packed layout's boxes |
| `.pack-cell-ghost` | the drag picture of a held cell: its crop of the preview in a `--accent-brand` border, drawn off-screen for `setDragImage` |
| `.pack-order` | the line under the preview while the pictures sit in another order than their files, with *back to file order* |
| `.pack-set-pic` / `.pack-set-kind` | a picture's row in the sets list (M3): its thumbnail in the swatch's place, and *a picture* as the row's kind |
| `.pack-sets-drop` (`.over`) / `.pack-drop-hint` | the sets list as a drop target for a picture file: `.source-drop.over`'s one rule, and the hint while a file is over it |

### animate — the player and sequence strip

| class | what it is | |
| --- | --- | --- |
| `.player` | the playback frame and its `.controls` (prev / count / next) | |
| `.strip` | the sequence strip: one tile per played position | |
| `.tile` | a played position; `.now` is where the player is | |
| `.tile .times` | the `×N` repeat badge (brand) | |
| `.tile .bar` / `.step-btn` | the − / + icons that set a source frame's repeat count | |
| `.strip-run` (`.on`, `.picking`) | a run of frames on the sheet strip: an outline round its tiles, `--border-strong`, `--accent-info` when selected, dashed while frames are picked; its badge is the tile's `.times` (neutral when not selected) | |
| `.strip-run-end` | a selected run's drag ends: the clip player's `.clip-end`, one shared rule | |
| `.strip-run-row` | the selected run's row under the strip: the clip player's `.clip-range` layout, one shared rule | |
| `.strip-run-until` | the Repeat icon and *until the game says*, as a `Segmented` option's label | |
| `.strip-mode` | the *frames \ | runs* `Segmented` over the sheet strip and its hint (sheet canvas R2); the strip under it drops its own rule |
| `.sheet-strip.picks-runs` | the strip while runs are picked: the steppers hide and a run's `.strip-run` outline takes the click | |
| `.strip-order` | the line under the strip while the frames play in another order than the sheet's, the one held in `<b>` | |
| `.unsaved-dot` | a brand dot after an animation's name while it has edits not saved | |
| `.seq` / `.seq-head` / `.seq-caption` (`.run`, `.now`, `.seq-sum`) | *what plays* under the player (sheet canvas S7): a `Segmented` *timeline \ | pictures* (`usePref`, global) and a mono caption of the played numbers, a run's in `--accent-info`, the playing one marked |
| `.seq-bar` / `.seq-seg` (`.run`, `.on`, `.cut`, `.picking`, `.held`, `.now`) / `.seq-label` (`.on`) / `.seq-head-px` / `.seq-peek` / `.seq-scale` | the timeline: a slider of segments as wide as they last, runs on `--accent-info-bg` and labelled above, the chosen run outlined, `.cut` a pass's seam, `.held` (the scene's holds) an `--accent-warn` foot; the playhead in `--accent-warn`, dragged; a hover peek (thumbnail, frame, ms) on `--shadow-panel` | |
| `.seq-pics` / `.seq-group` (`.on`) / `.seq-group-label` / `.seq-pic` (`.now`, `.held`) | the pictures: thumbnails grouped by a run's pass, the playing one outlined and scrolled into view, a held one's picture with an `--accent-warn` foot; a click goes there | |
| `.hold-row` (`.held`) | `HoldRow` (`stages/build/holds.tsx`): *position N plays* (a `NumberField` in ms, its box `--accent-warn` while held), ×2 (`btn tonal small`), the h / shift+h hint; under *what plays* on the sheet, under the timeline on the scene | |
| `.tl` / `.tl-row` / `.tl-base` (`.now`) / `.tl-num` / `.tl-ms` / `.tl-hold` (`.on`, `.now`) | `StepTimes` (`animate/animate_steps.tsx`): *how long each step plays*, a column per played position, its picture and number over its ms; held ones `.on` | |

### compose — a layer's look and the shadow

| class | what it is |
| --- | --- |
| `.cp-box` | the scene player's box; `isolation: isolate`, so a layer's blend stops at the box |
| `.cp-shadow` | the drawn shadow: an ellipse in black at 50 %, blurred by its softness, sized by the plan row |
| `.cl-shadow` | the shadow's small ellipse where a layer shows a thumb (the layers strip, `.tl-layer` rows) |
| `.compose-side` / `.compose-layers` | the column of the layers strip (`LayersStrip`, the base a `.layer-row.base` in it), its hint and the source drawer |

A layer's blend and opacity are inline styles (`mix-blend-mode`, `opacity`), not classes.

## Overlays and feedback

| component / class | what it is |
| --- | --- |
| `Lightbox(props)` | `.lightbox` — a full-viewport frame over a `--scrim`; `src, caption, step, onToggle, onClose`; arrows step, space picks, escape closes |
| `Lightbox(props)` (asset-workbench) | `.lbx-scrim` — the enlarge view: `.lbx-stage` with the full image and `.lbx-nav` arrows, and a 360px `.lbx-panel`: a header holding the title, star, `OpenIn` (programs only; which are offered is set in settings › programs), the `ItemMenu` (open full file, the make list under *make from this picture*, then *keep*: add to the catalog…, drop; a red remove… last) and close, then `Tabs` over one part at a time (details: `.lbx-make`, the *make from this* block, the make list as `.btn.tonal.small` buttons in a wrapping `.lbx-make-row`, a disabled one saying why in its title; then tags, keep, prompt, negative prompt and a two-column `Facts` list, `.lbx-params` its hook, `not recorded` in `--text-tertiary`; history; more like this, each only when the caller can fill it); `items, index, onIndex, onClose, onKeep, kept`. Stacks under 760px. `RenderLightbox` looks items up by id. Entry tiles carry `.lbx-open`. |
| `Dialog(props)` (`ui/dialog.tsx`) | the shell every `.dialog-scrim` / `.dialog` below is drawn with: `label` (accessible name), `size`, the one set of 2026-12-19 (`question` 440 and `rows` 680 as tall as they need up to min(760px, 90vh), `chooser` 880 and `tool` 1120 at that one height; `wide` on a chooser or a tool follows the window to 1600; `page` min(1440px, 96vw) × 92vh for settings), `className`, `scrimClass`, `locked`, `role`. Owns the scrim click, Escape and Enter (the foot's filled button, not from a button, a select or a textarea, nor once a field took it); the innermost open dialog answers Escape |
| `.dialog-scrim` / `.dialog` | a centred card over a scrim, with `.dialog-header`, `.dialog-body`, `.dialog-footer` — the gallery preview and the catalog's dialogs use it |
| `ConfirmDialog(props)` | a `.dialog.question` asking once before something that cannot be undone; `.dialog-scrim.confirm` sits above the viewer; its `DialogFoot` commit is focused as it opens, so Enter answers yes, Esc no; `.danger` only with `danger` |
| `FormRows`, `FormRow`, `FormNote` (`ui/form_rows.tsx`) | a form dialog's body as rows (approved 2026-12-19, "Dialogs, one set"): `.dialog-body.form-rows` (4px 18px 14px) holding the settings' own `.set-row`s, the control a 300px column (`narrow` 160 for a short number; `wide` puts a list or a table under the words, across the row, `.form-rows-list` scrolling on its own with its head held), one word and one hint per row; `FormNote` a closing `.hint.form-note`. In a `Dialog size="rows"`, 680 wide |
| `DialogFoot(props)` (`ui/dialog_foot.tsx`) | a dialog's foot in the one set: `.dialog-outcome.hint.grow`, the outcome sentence on the left ("a new set · deer-walk stays as it is"), *cannot be undone* after it once (`undone`); then cancel `.btn.text`, at most one `.btn.tonal` second way, the commit `.btn.filled` (`.danger` when it removes) named with what it does and its count. No key hints |
| `TwoPane`, `PaneBar`, `PaneScroll`, `DialogStage` (`ui/two_pane.tsx`) | a tool's or a chooser's body: `.dialog-body.two-pane`, the left `.two-pane-main` (a `.pane-bar` with the view's own controls, then `.pane-scroll` or a `.dialog-stage`: the picture centred on `--bg-input` in a `--border-subtle` box) scrolling on its own, a 320px `.two-pane-side` column of decisions, gap 20. In a `Dialog size="tool"` (1120) or `"chooser"` (880), one height, min(760px, 90vh) |
| `.toast` | the toasts under the title bar, top centre (`.toasts > .toast`, reached through `useBanner()`): `.info`, `.done`, `.warn`, `.error` (kept until its ×), `.working` (a turning `.load-ring`, `.toast-bar`, kept until its work ends), an icon, the text, `.toast-count` ×N, a link (`.toast-link`: a working toast's *jobs →*), an action and a dismiss; past three, `.toast-more` |
| `.note` inside `.notes` | an advisory line, the page's spelling of a CLI `note:` hint |
| `.jstrip` | one job's row on the jobs page (see *Job panels, the jobs pill and the jobs page*): `.bad` for a failure kept until dismissed, `.jstrip-open` its one opening button |
| `MenuButton(props)` | a button that opens a list of actions, not a value to choose: `label, title, items, onPick, disabled, className, icon, head, look`. An item is `{id, label, desc, danger, disabled, mark, on, group}` or `"divider"`; items that share a `group` stand under its head (`.dd-group`: *make from this picture*, *keep*), and a disabled item keeps its `desc`, which is where it says why; `mark` is a short tag drawn before the label (`.dd-mark`, an editor's initials) and `on` ticks the item used last, which is where the list opens. With `icon` the trigger is a bare `.icon-btn` named by `label`; `head` is drawn above the items (`.ctx-head`, the experimental badge's), `look` swaps the trigger's classes for the caller's (`badge warn`, the board's `.bd-handoff`). Its rows are `MenuRow`s, the same as a `ContextMenu`'s (`ui/menus_list.tsx`). Used by the set bar and by the open-in icon |
| `SplitButton(props)` | `.split.split-btn` (`.filled`, `.danger`): a main action and a `MenuButton` caret joined as one control (`ui/menus.tsx`): `label, onClick, menuLabel, items, onPick, disabled, menuDisabled, filled, danger, stacked, Menu`. The main button says what it does; the menu changes which way it goes (the item `on`). `stacked` sets its words over a small line; `Menu` is a MenuButton handed in (a host's, in its island). Filled, the caret takes the brand fill with a `--bg-app` hairline between; the prompts step's write button |
| `OpenIn(props)` | `.open-in` (shared/open_in.tsx): the icon on a tile, a pick frame or the viewer's foot that starts Aseprite, Clip Studio Paint or Photoshop on a copy of the image; `target, wide`. None found: nothing is drawn. One found: the icon opens it. Several: a `MenuButton` of them. `.cell-open` places it in a pick frame's corner, shown on hover or focus |
| `.prog-table` / `.prog-row` | settings › programs (`panels/editors.tsx`): one table, a row per program: `.dd-mark`, `.prog-name`, `.prog-path` in mono ("not found" in the UI face), a `Switch` to offer it in the open-in menus and a ⋯ `MenuButton`; `.missing` rows quieter, with a `.prog-choose` `FolderField` under the row while its program is being chosen |
| `.dd` / `.dd-list` | the box and popover list behind `Select`, `Combo` and `NumberField`; the list is fixed to the window and opens under the box or over it, `.dd-hi` marks the one highlighted row (pointer and keyboard share it), `.on` the chosen one |
| `.job` | a stage's panel for its running job: `.job-head`, `.phases` / `.phase` (`.done`, `.live`), `.segs` / `.seg` (`.ok`, `.fail`, `.run`), `.job-stats`; `.err` for a job that ended badly |
| `.rprompt` / `.rtile` / `.rbox` | one row per prompt with a tile per image (`.done`, `.running`, `.failed`); `.stepbar` shows the sampler's step |

## Job panels, the jobs pill and the jobs page (asset-workbench)

Drawn by `jobpanel.tsx`, fed by the job state `progress.tsx` polls (`GET
/progress/{id}`: a phase, one item per prompt or image, elapsed time). The stage
that started a job renders it; `useJob(stage)` returns it and tells the provider
that stage is on screen, so no working toast says it (the jobs page lists every job; on it no stage is on screen).

| class | what it is |
| --- | --- |
| `.job` | the panel: `.job-head` (spinner `.jspin`, `.job-title`, its controls), then the stage-specific body. `.job.err` is a job that ended badly (danger fill and border), `.job.paused` a held render (warn border, `.jspin.still`), `.job.stopped` one stopped on purpose (neutral border). |
| `.split` | a render's **stop** (`.btn.tonal.stopper`, stop now) joined to a `MenuButton` caret with the other ways to stop |
| `.phases` / `.phase` | the prompt run's phase chips: `.done` (ok), `.live` (info, pulsing dot), plain for waiting |
| `.segs` / `.seg` | one segment per prompt or image: `.ok`, `.fail`, `.run` (pulses), `.hold` (its prompt held), `.abort` (interrupted, striped), `.skip` (not rendered), none for queued. `i.seg` is the legend swatch. |
| `.job-line` / `.job-count` | a bar with its `n / total` readout |
| `.job-stats` / `.job-stat` | the render panel's four readouts: image, prompt, elapsed, time left |
| `.legend` | the swatch legend under the render bar |
| `.jlist` + `.prow.writing` / `.prow.waiting` | the streamed prompt rows: the one being written has a brand edge, a `.writing-tag` and a `.caret`; the rest are `.skel` shimmer placeholders |
| `.rlist` / `.rprompt` | one row per prompt while rendering (`.live` on the one running, `.held` on a paused prompt, `.dim` on one a stop left unstarted): `.rhead` with `.rrow` (its `.rchip` status, `.rchip.hold` when held, and the prompt's own pause/resume and stop `.icon-btn`s), `.rtext`, and `.rtiles` |
| `.rtile` + `.rbox` | one image: `.rbox.done` shows the thumbnail, `.running` the node (`.rnode`) and sampler step (`.stepbar` + `.rstep`), `.failed` its error (`.rfail`), plain dashed for queued, `.held` (warn, dashed) while its prompt is held, `.aborted` (striped) when interrupted on purpose, `.skip` not rendered |
| `.job-error` / `.job-actions` | the outcome banner's error text, its buttons ("start over", "keep these N") |
| `.jstrip` | one job's row of the jobs page's `DataTable` (`.jobs-table`, `panels/jobs/cells.tsx`), the only place a job is listed: `.jstrip-what` (`.jdot`, `.jstrip-title`, `.jstrip-line` under it), `.jstrip-far` (a `ProgressBar`, sliding while the count is not known; `.jstrip-detail`, mono, `.slow` amber), `.jstrip-time`, its buttons in `.dt-acts`, always shown; `.picked` (`DataTable`'s) the row a toast's *jobs →* named; a group's `tbody` `.jobs-group <group>`. Its state is one class, one colour each on the dot: none running (`--accent-brand`), `.waiting` its turn (`--border-strong`), `.ready` done (`--accent-ok`), `.held` paused, held or waiting for you (`--accent-warn`), `.bad` failed (`--accent-danger`, bar too); `.slow` turns the bar and detail warn when nothing came for 20 s. The jobs page (`.jobs-page`, `.jobs-page-body`) has the states as `StatTiles` (`.jobs-states`) over the table, and the picked job in `JobPane` (`.jobs-pane`) beside it (`.jobs-split`); a state in words is `.jobs-state` (`.running`, `.waiting`, `.you`, `.failed`, `.done`). The title bar's `.jobs-pill` is the page's button: a ring `.icon-ring`, *jobs* and the counts; `.quiet` with nothing in it, `.held` amber, `.bad` red, `.on` while the page shows |
| `.jtick` | a finished phase's or job's tick in `--accent-ok`, `.warn` in danger |
| `.rrun` / `.rcap` / `.stepbar .stripe` | `ImageTile`'s running state: the node and step at the tile's foot, the caption under it in tabular figures, the step bar's moving brand stripes (still under reduced motion) |
| `.waiting-list` / `.wlist` / `.wrow` | the renders waiting behind the running one (`WaitingRenders`): `.wl-title` over the list, number, what it is (`.wlabel`, cut short), when it was asked, and a way off the line |
| `ServiceNotice.held` (`HeldLineNote`) | under the stepper after a restart, or when ComfyUI was not reachable, for the render line and (`.recipe-line`) the recipes line: a *paused* `ServiceNotice` with what was left in it, **resume** and **clear the line** |

Components: `PromptsJob`, `PromptsOutcome` and `RenderJob` in `jobpanel.tsx`;
`ProgressProvider`, `useProgress()` (start a tracked request, with `{stage,
outcome}`), `useJob(stage)` and `useViewer(fn)` in `progress.tsx`; `JobsPill` in `state/jobs_pill.tsx`; `JobsPage`,
`JobsTable`, `JobPane` and a row's cells in `panels/jobs/`. State colours
are fixed; see [Status and progress](foundations/interaction.md#status-colours).

## The prompts list (asset-workbench)

A batch of written prompts as one structural panel of hairline-separated rows, not cards
(`stages/prompts/prompts.tsx`, `stages/prompts/batch_row.tsx`); the prompts place's browser
(`panels/prompts_browser.tsx`) shows the saved ones.

| class | what it is |
| --- | --- |
| `.plist` | the panel the table (or the streamed rows) sits in, bordered at `--radius-md` |
| `.prow` (`.fresh`, `.culled`) | one prompt. In the streamed list (`.jlist`): `.pidx`, `.pbody`, `.phead` over `.ptext`. In the step's table it is a `tbody.prow` (`.selected`, `.cursor`, `.editing`) of `.ptable`: see `.ptable` below; `.culled` is struck through at half opacity |
| `.pcount`, `.newtag` | the head's counts as mono pills; a row's *new* tag |
| `.ptable`, `.prow-main`, `.prow-under`, `.prow-more`, `.pt-sel`, `.pt-takes`, `.pt-state`, `.pstate` (`.kept`, `.rendered`, `.edited`, `.new`, `.yours`, `.saved`, `.culled`), `.pkeep` (`.kept`), `.rr-icon`, `.row-takes.compact` | the prompts step's table (prompts canvas 2026-10-31, P1B2; `stages/prompts/batch_row.tsx`): a `Check` column, number, label, the text on one line (`.prow-under` for what must show under it: keep old, refined, a clip's picture, a song's sections), 28px takes, the state in mono, and `.icon-btn` actions shown on the hovered row and the keyboard's `.cursor` (an info edge). `.prow-more` is a full-width row under it for the in-place editor (`.peditor`), the rewrite box and a refine loop. The head is `.game-table`'s; its selection bar is a `SelectionBar` docked in the `KeyHints` |
| `.writer`, `.writer-line`, `.writer-idea`, `.writer-cue`, `.writer-model`, `.writer-count`, `.writer-from` | the writer's line over the list: one `--bg-panel` panel, the idea field drawn as an input (its cue and *from an image* inside it, the textarea growing with its words), the target model `SelectBox`, how many (`NumberField`, its caption for the reader only, as settings' knobs), the `SplitButton`; the rules and axes in a `FoldSection` under a hairline |
| `.pitem` (`.on`), `.pkids`, `.pdiff` | the browser's rows: a saved prompt as a button (`.on` ringed in info), its versions indented under a `--border-strong` rule, and a version's difference (`ins` in a brand wash, `del` in danger) |

## Pipeline kinds (asset-workbench)

What a ComfyUI pipeline makes, the same on every screen. `shared/pipeline_kind.tsx` holds
the words and icons; `style.css` holds one colour token per kind, `--kind-image` (blue),
`--kind-video` (violet), `--kind-audio` (teal) and `--kind-text` (grey), each with a
light-theme value.

| component / class | what it is |
| --- | --- |
| `KindTag(props)` | `.kind-tag.k-<kind>`: the kind as a small uppercase pill in its colour, with its icon; `type, title` |
| `PipelineIcon(props)` | the kind's icon (image, film, audio lines, text lines) in `currentColor`; `type, size` |
| `.k-<kind>` | sets `--kind` for anything inside, so `.k-icon` and a row's `.p-icon` take the kind's colour |
| `.outcome` | the pipeline step's "what happens to what it makes": `.outcome-step` with `.ok` (happens, green) or `.off` (dashed, cannot follow) |
| `.step-kind` | the stepper note under *pipeline*: the kind's `.k-icon` before the preset's name |
| `MediaBadge(props)` | `.media-badge.k-<media>`: a clip's or a track's icon on its thumbnail, filled in its kind's colour; `item` (nothing for a picture) |
| `.lbx-audio` | the viewer's player for a track: the audio icon over an `<audio>`; a clip plays in a `video.lbx-img` |
| `.shape` | the pipeline step's "what one render is": a `.shape-icon` tile in the kind's colour, a `.shape-title`, and `.shape-fact`s (label, mono value, `.shape-source` node) |
| `.pkinds` | a kind filter, a `.fseg` whose buttons take their kind's colour |
| `.tabstrip` | `Tabs`: the tabs of a dialog (settings), the catalog (`.cat-tabs`) and a picker (`.pkr-tabs`), `.tabstrip-tab` with `.on` for the one shown and `.tabstrip-dot` for unsaved edits, `.tabstrip-sep` the rule between the catalog's groups (a line across in a column); `.tab-panel` a `TabPanel`, the shown tab's part named without a box of its own (display: contents); left and right move between them |

## Likeness on renders (asset-workbench)

| class | what it is |
| --- | --- |
| `.lk-differs` | a frame that differs: a warn-amber tag at its tile's top left and a warm border, its `.lk-reason` and **leave out** under it; a frame alike carries none |
| `.lk-summary` / `.lk-out` | the summary line ("3 of 4 look like the same character · they agree on …") and the "N left out · put back" line |
| `.cmp-scrim`, `.cmp-shell` | compare (`shared/compare_view.tsx`) : a `Dialog` whose scrim and box fill the window; its `DialogHeader` holds the title, the side by side / overlaid `.fseg` and close |
| `.review-scrim`, `.review-shell` | the review stage (`stages/assets_review.tsx`): a `Dialog` that fills the window, as compare's; `.review-body` holds `.review-stage` (one `.review-pic`, or `.two` with the `.next` one dimmed) and `.review-side` |
| `.review-side` | the review's details at the right: `.review-prompt`, a `Facts` list, `.review-actions` (drop tonal, star, skip text, keep filled, pushed to the foot) |
| `.review-strip`, `.review-cell` | the queue at the foot: a 48px `Thumb` in a `.review-cell-pick` button per item; `.kept` ringed `--accent-ok`, `.dropped` dimmed, `.skipped` ringed `--border-strong`, `.now` ringed in the brand colour, `.todo` plain; `.review-tally` under it |
| `.check-grid` | settings' check grid (`ui/check_grid.tsx`): a table, rows down (a `th`), places across, a centred `Check` per cell |
| `.dd-opt.check`, `.dd-tick` | a `MenuButton` tick row (an item with `check`): a 14px box before the label, filled `--accent-info` with a tick while on; picking it leaves the list open |
| `.show-menu` | a place's *show…* (`shared/show_menu.tsx`) and the viewer's eye: a `MenuButton` of tick rows |
| `.tile-part`, `.tile-<part>` | an `AssetTile` caption word after the first (`.name`), dim, after a `·`; `.bare` is a tile whose parts say nothing |
| `.cmp-col` | one render in side-by-side compare: `.cmp-media`, `.cmp-prompt` (differing words in `<mark>`), `.cmp-actions`; `.focus` is the keyboard's column |
| `.cmp-stack` | the overlaid view: `.cmp-layer` images stacked, `.cmp-split` the slider's line, `.diff` blended as a difference, `.cmp-tag` A / B |
| `.busy-badge` | on a render's thumb when its border is not one flat colour, warn-coloured, its title the share off the main colour |
| `.looks` / `.look-group` | the gallery's "by look" layout: a `.looks-tools` bar (pipeline, group again), then a section per group with a `.look-head` (`.look-name`, `.look-summary`, its actions) over the gallery's own tiles; `.later` for "not grouped yet" |
| `.looks-bar` | the by-look layout before anything is grouped: a bar saying what one run will take (the ticked renders, else the first 32 shown) and its button, over the gallery's own tiles so the ticked ones can be seen and changed |
| `.look-tag` | a group's tag in its `.look-head`, a `.tag-chip` button ("# look-a"); clicked, it becomes a `.look-tag-input` that renames the tag on Enter |
| `.look-tags` | a look's tags under its `.look-head` (`gallery_look_tags.tsx`): `KeptTagChip`s, a `.look-add-tag` box with the game's tags as `.tag-chip.pick`, then the changes not applied and *apply to N*; `.look-name` is an `InlineName` button (`.look-name-input`) |

## The catalog (asset-workbench)

`stages/catalog/`, styled in the `/* The catalog */` section of `style.css`. It reuses the shared
controls (`SelectBox`, `NumberField`, `TextField`, `Switch`, `TagEditor`, `.fseg`, `.fchip`, the dialog)
and adds only what a coverage view needs.

| class | what |
| --- | --- |
| `.cat-nav`, `.cat-tabs`, `.cat-todo` | the steps row in the catalog: its tabs (underline in `--accent-brand`, a count in `.n`) and the "to do" chip at the right |
| `.cat-view`, `.cat-body`, `.cat-page` | a tab's page; its head is a `PageHead` (every tool 34px), its empty state an `EmptyState` |
| `.st` (`.missing` `.planned` `.wip` `.review` `.stale` `.done` `.none`) | a status as a word with a mark in front, no filled box; planned is a hollow mark, in progress a half one, stale (it was ready and no longer fits) a hollow amber one |
| `.sq` | one square per direction, coloured like `.st`; a single-direction cell still draws one, so cells are one height |
| `.av` (`.s` `.l`, `.av-1`..`.av-5`) | the round mark of a character, area or asset, initials on one of six `--id-*` identity colours |
| `.ring` | how much of a row is approved, a conic ring from `--p` |
| `.cat-mx-wrap`, `.cat-mx`, `.cat-r`, `.cat-who`, `.cat-cell`, `.cat-na`, `.cat-pct`, `.cat-legend` | the matrix: a grid, rows 68px, cells 48px with a coloured left edge |
| `.cat-group-head`, `.cat-gaps`, `.pri` | gaps in the one table (`DataTable`): an owner's head across it with a ring and a fold, the lines under the name; a priority tag |
| `.cat-drawer` (`-head`, `-body`, `-foot`) | the editor that opens over the right of the catalog; Escape closes it |
| `.cat-compass`, `.cat-dir`, `.cat-quick`, `.dot` | the direction picker: a compass around the character for 8, a plus for 4, a pair for 2, each square carrying its status dot |
| `.cat-field`, `.cat-grid2`, `.notes-box`, `.fseg.wide` | form layout: labels above, 36px controls, two columns |
| `.cat-link`, `.cat-linkname`, `.cat-linkthumb` | the one-line linked-file field with its 36px thumbnail |
| `.pt` (`.none` `.broken`), `.pt-col`, `.pt-cap`, `.cat-portrait-row` | the 240px portrait tile and its caption, beside the form |
| `.bd` (`.star` `.star.off` `.big` `.kind`) | badges over a picture: the star (brand orange), full size, kind |
| `.avw`, `.av.ph`, `.mini` | the round mark showing a portrait, with a small star |
| `.pkr` (`.inline`, `.tiles-s` `.tiles-l`), `.pkr-top`, `.pkr-main`, `.pkr-scroll`, `.pkr-grp`, `.pkr-grid` (`PickGrid`), `.pkr-recent`, `.pkr-where`, `.pkr-view`, `.pkr-side`, `.pkr-picked` | the picker body: the two bar lines (where from; search, filter, view) or inline the tabs and size, the grouped grid; the references dialog's side list and picked list |
| `.ptile` (`.on` `.refused`), `.ptile-pick`, `.ptile-star`, `.ptile-n`, `.ptile-zoom`, `.ptile-cap`, `.ptile-mini` | the pick tile (`ImageTile pick`): picture, caption, star, chosen number, full-size button (`.rtile-zoom` is the same button on a result tile) |
| `.dialog.picker` | the picker's modal (`size="tool"`) |
| `.cat-split`, `.cat-list`, `.cat-main`, `.cat-item`, `.cat-form` | a list beside a form or a table (characters, assets) |
| `.cat-section`, `.cat-inline`, `.setup-head`, `.cat-chips`, `.cat-confirm` | Setup's list heads (over `.setup-table`) and inline forms, requirement chips, and the confirm bar before a destructive restore |
| `.cat-preview` | the monospace preview in the export dialog |
| `.game-table`, `.game-table-wrap` | the rows of what the game-assets export writes |
| `TableGroup(props)` (`ui/table_group.tsx`): `.table-group`, `.table-group-head` | a group's head inside a `.game-table`: a row over the whole width on the table's own ground, a fold, the group's name, the folder it goes to in mono and how many of it go (the game export's sounds, one group per folder; canvas 2026-12-29, A1) |
| `.game-said` | a spoken line in a `.game-table`: its words over the id and file columns, since an id says nothing of a line; cut to one line, whole in its title (canvas 2026-12-29, A1) |
| `.cat-board` (`.gone`) | the board a thing came from, a bordered line with its icon in brand; `.gone` once that board is removed |
| `GalleryTile` (`stages/catalog/gallery.tsx`): `ImageTile`'s `.gallery-tile.cat-gtile` in a `.gallery-grid.cat-gallery-grid`, `.cat-gtile-mark` (`.top`), `.cat-gtile-caption`; `.cat-gallery`, `.cat-gallery-bar`, `.cat-gallery-body` | a character's gallery (G2a): the app's picture card (`ImageTile`, never a tile of its own) holding the whole picture on the checker, its role at the bottom-left and *portrait* at the top-right as `.cat-gtile-mark` on `--on-media-bg` / `--on-media-text`, its caption in the card's caption row; picked is the card's `--accent-info` edge, its tick adds or drops one. As many to a row as `TileSize` (S · M · L) fits, as in assets; the selection bar floats at the foot in `.cat-gallery-dock`, with no key hints. For a character's own pictures with what each is; a picker's tile is `.ptile` |
| `GalleryPanel` (`stages/catalog/gallery_panel.tsx`): `.cat-gpanel`, `.cat-gpanel-pic`, `.cat-gpanel-role`, `.cat-gpanel-ways` | the panel beside the gallery for the one picture picked, a new part: 280 px, `--bg-panel-raised` with a `--border-subtle` border, sticky at the top: the picture large (square, contain), `Facts`, the caption `TextField`, *this picture is* as a wide `Segmented`, a hint, then *use as portrait* (tonal), *open in assets →* (text) and *take out of the gallery…* (text danger), one under another |
| `.cat-sheets`, `.cat-sheet-grid`, `.cat-sheet-card` (`.missing` `.wip` `.review` `.done`), `.cat-sheet-slots`, `.cat-sheet-more` | a character's sheets: a card per anim type, about five to a row at 1000px, its status a coloured left edge like `.cat-cell`; a card with several directions is two columns wide with its slots side by side; a dashed *more* |
| `SheetSlot` (`stages/catalog/sheet_slot.tsx`): `.cat-sheet-slot`, `.cat-sheet-side`, `.cat-sheet-pic`, `.cat-sheet-fit`, `.cat-sheet-foot`, `.cat-sheet-none` | one slot on a sheet card: the picture 132px high on the checker, a button, the sprite cut to its opaque box and standing at the foot; its frames and fps, no buttons, a right-click anywhere on it the slot's menu; an `EmptySlot` as tall when there is no file. A scene card's `.cat-sheet-pic` is 72px |
| `SlotButtons` (`stages/catalog/slot_menu.tsx`): `.slot-buttons` | the reel stage's *edit* (small tonal, greyed with the reason when its frame set is not known) and ⋯, the menu `useSlotMenu` holds, which a right-click opens too; a sheet card has only the right-click |
| `.cat-scenes`, `.cat-scene-card`, `.cat-scene-ruler`, `.cat-scene-list`, `.cat-scene-layer`, `.cat-cues`, `.cat-cue` (`.head`) | a character's scenes: a card per scene with its cues as diamonds on a ruler; the scene's layers and its cue table |
| `.reel-tiles`, `.reel-tile` (`.on` `.mirrored`), `.reel-name` (`.warn`), `.reel-empty`, `.reel-lack` (`.danger`), `.reel-stage`, `.reel-ground`, `.reel-figure` (`.behind`), `.reel-standing`, `.reel-say`, `.reel-read` (`.warn`), `.reel-off` | the reel (`stages/catalog/reel.tsx`): a 330px column of 108px tiles, three across, the chosen one ringed in `--accent-brand`, beside a stage where it stands big on a floor line with the idle at .22 behind; the standing height a dashed warn line; a mirrored side's tile at half opacity; name and read under the floor, direction and `.slot-buttons` over it. The stage scrolls inside its own box; under 760px the tiles go above it |
| `.cat-sides`, `.sides-body`, `.sides-stage`, `.sides-floor`, `.sides-compass` (`.diamond`), `.sides-ground`, `.sides-centre`, `.sides-cell` (`.mirrored`), `.sides-sprite`, `.sides-say`, `.sides-read`, `.sides-empty`, `.sides-missing`, `.sides-list` | a character's sides: one animation from every direction, on a floor or round a compass laid out as the game's camera sees it (a dashed square from above, a diamond isometric); the list of sides beside it |
| `.lineup-check`, `.lineup-floor`, `.lineup-side`, `.lineup-set` (`.off`), `.lineup-gap` (`.off`), `.lineup-delta`, `.lineup-table`, `.lineup-grid`, `.lineup-row`, `.lineup-cell`, `.lineup-say`, `.lineup-ghost`, `.lineup-none`, `.lineup-off` | the line-up (`stages/catalog/lineup.tsx`): the cast on one floor beside its table, a set height's dashed line and the bracket to each head (warn when off); the grid of characters by animation, an empty cell a ghost `EmptySlot` |
| `.rel-page`, `.rel-split`, `.rel-editor`, `.rel-form`, `.rel-form-foot` | the relations tab: the map with the picked tie's editor (or *relate two…*) at its side |
| `.rel-plane` (`.small`), `.rel-node`, `.rel-node-name`, `.rel-edges`, `.rel-edge` (`.family` `.friend` `.ally` `.rival` `.enemy` `.mentor` `.serves` `.other`, `.on`), `.rel-line`, `.rel-hit`, `.rel-chip` (`.on`) | `RelationGraph` on `.story-plane`: a character card, a tie's curve by its kind (solid, dotted, dashed, an arrow), a wider invisible stroke to click, the label chip (⇄ both ways) |
| `.rel-view`, `.rel-ties`, `.rel-group`, `.rel-group-head`, `.rel-ego` | a character's relations view: ties grouped by kind as `ListRow`s beside the small map of hers |
| `.rel-node .bd-relate`, `.rel-kind-line` | the relations map worked like a board (TODO canvas 2026-11-20, R1 + R2): the board's relate dot on a card pointed at or focused, the board's `.bd-ghost`, `.bd-box` and `.bd-minimap` (shared parts); a kind's line as a menu row's icon in the kind picker |
| `.rel-cast` (a `.rel-editor` panel), `.list-row.on-map` | the cast beside the relations map (`CastList`, R3): a search field and a draggable `ListRow` per character; one already on the map greyed |

The reel, sides and line-up draw their figures with the players' `anim-` classes
(`.anim-stage-floor`, `.anim-ruler`, `.anim-actor`, `.anim-sprite`); the sprite is
outlined dashed in `--accent-info` on hover and focus, never resized.

New tokens: `--accent-warn-bg` (dark `#3a311b`, light `#fbf0d6`), the companion the review status needed,
and `--id-0`..`--id-5`, the six identity colours of the round marks. The other four statuses use `--accent-danger`, `--text-secondary`, `--accent-info` and
`--accent-ok` with their existing backgrounds.

## The board (asset-workbench)

`panels/board/`, styled in the `/* ---- board place */` section of `style.css`. The board's
items, edges, bar, minimap and tabs are `bd-` classes described in
[`../spec/sections/board.md`](../spec/sections/board.md); the ones a pattern rests on are here.
The relate dot (`.bd-relate`), its ghost line (`.bd-ghost`), the selecting box (`.bd-box`) and the
minimap (`.bd-minimap`, `.bd-mini-<kind>`) are drawn by shared parts (`RelateDot`, `GhostLine`,
`DragBox` in `shared/plane_parts.tsx`, `Minimap` in `shared/minimap.tsx`), which the catalog's
relations map draws too: the same classes in both places.

| component / class | what it is |
| --- | --- |
| `.bd-note`, `.bd-note-read` (`.more`), `.bd-note-more` | a sticky on the board: markdown in its frame, never scrolled; text past the frame fades out at the foot (`.more`, the page card's fade) under a small mono count of the words left (*38 more words*), not clickable |
| `PageCard` (`panels/board/page.tsx`): `.bd-page`, `-head`, `-title`, `-excerpt`, `-foot` | a page on the board as a document card: its icon, title (the first heading, or "untitled page") and words; the rendered text fading out under a mask; a foot of counts. Empty, an `EmptySlot` (`.bd-page-empty`); below 45% zoom, `.bd-page-small`, its title alone at 32px |
| `PageEditor` (`panels/board/page.tsx`): `.bd-page-drawer`, `.bd-page-sheet`, `.bd-page-icon`, `.bd-page-name` | the page written in a `Drawer side="bottom"`: the title field is the head (`.bd-page-name`, 16px, rewriting the first heading) with the facts under it; write · side by side · preview as an icon `Segmented` (`.bd-page-views`) in its `actions`; no foot |
| `.bd-page-tools`, `.bd-page-tool`, `.bd-page-sep`, `.bd-page-colour` | the markdown row, `role=toolbar`: heading, bold, italic · list, to-do, quote · link a thing… (`MenuButton`), a `ColorBox`, what the page takes; the groups split by `.bd-page-sep` |
| `.bd-page-write`, `.bd-page-edit`, `.bd-page-tone`, `.bd-page-text`, `.t-*` | the text in a darker well: a transparent `<textarea>` (only its caret and selection drawn) over a layer (`.bd-page-tone`) drawing the same text with its marks toned down: `.t-mark` and `.t-done` tertiary, `.t-head`, `.t-strong` and `.t-em` primary, `.t-struck`, `.t-code`, `.t-link` in info, `.t-hex` underlined in its colour. Colour only, so both wrap alike; the well, not a ring, says it has the focus |
| `.bd-page-preview`, `.md` (`.md-h`, `.md-todo(s)`, `.md-link`, `.md-code`, `.md-swatch`) | rendered markdown (`lib/markdown.tsx`), as notes and the preview draw it: headings, live to-dos, `[[links]]` to things on the board, a `#hex` as a swatch |
| `.bd-hash-list`, `.bd-hash-chip` | the board's colours under a page's caret after a `#`: a `.dd-list` placed in the well (absolute), the textarea its `combobox` |
| `SwatchSheet` (`panels/board/swatch.tsx`): `.bd-swatch-drawer`, `.bd-sw-rows`, `.bd-sw-row` (`.on`) | a swatch's colours in a narrow `Drawer side="bottom"` (min(560px), centred, as tall as its rows): one row under another, the foot's *add a colour ▾* `MenuButton` |
| `.bd-sw-grip`, `.bd-sw-hex`, `.bd-sw-name`, `.bd-sw-row.dragging`, `.over` | a colour's row: a grip to drag it by (`.dragging` the row held, `.over` where it goes), a `ColorBox`, its hex and name, × |
| `.story-count`, `.story-start-list`, `.story-start-row` (`.off`), `.story-start-text` | what a writer wrote, to tick before it lands (the story's steps from writing): the line's count, then one panel of `Check` rows, a row struck through when off |
| `.bd-reads`, `.bd-reads-head`, `.bd-reads-chips`, `.bd-reads-name`, `.bd-reads-thumb` | what the chat's model also reads: a head (what it reads · none) over a row of removable `Chip`s, each a thing's thumb or kind icon and name |
| `ChatPanel` (`panels/board/chat.tsx`): `.bd-chat-drawer` (`.bottom`, `.docked`), `.bd-main`, `.bd-chat-btn` | the board's chat in a `Drawer` sheet (720 × 420 px at most) rising centred at the canvas' foot, the board live above it, the dock risen above it, or pinned (`PinButton`) a 260 px band under the canvas (a grid: the head one row, the log left, the compose row right); the dock's `.bd-chat-btn` (pressed while it shows, alt+2) opens it, the focus in its line: the head's `Switch` *ask first* and *clear…* (asked first, a `RemoveDialog`), the log (`.agent-log`, the shared agent log's messages and rows), the compose row in the drawer's foot |
| `AgentCalls`, `AgentCallRow`, `AgentMessage`, `AgentCompose` (`shared/agent_log.tsx`): `.agent-log`, `.agent-msg` (`.you`, `.hint`), `.agent-calls`, `.agent-call` (`.done`, `.running`, `.refused`, `.off`), `.agent-call-mark`, `.agent-call-what`, `.agent-call-id`, `.agent-compose-box` | what a model did, wherever a turn shows (the board's chat, the recipes planner, the log's sessions): a tool call as a row: a tick (`--accent-ok`), a spinner while it runs (`.running`, `--accent-brand-ink`), an eye for a read, an X on `--accent-danger-bg` when refused (the why under it); a proposed change is a `Check` row, struck through when `.off`; pointing at a row or focusing it rings its thing. A line said, the person's raised at the right. The line to a model is `.agent-compose-box` (the `.notes-box` look), Enter sends |
| `.bd-chat-turn-foot`, `.bd-chat-starts`, `.bd-chat-compose`, `.bd-chat-compose-foot` | how a turn ended (stopped, applied, discarded) or the proposal's *discard* / *apply N changes*; the empty chat's start `Chip`s; the compose row: what the model reads (`.bd-reads`), a `TextArea`, send or stop |
| `.bd-chat-sources`, `.bd-chat-source-title`, `.fchip.bd-chat-web` (`chat_web.tsx`) | the pages a turn's web search found, under the model's words: a link each (title in `--accent-brand-ink`, host in mono), opening in a new tab; the compose row's *web* `Chip` with a globe, on for the next line only |
| `.bd-item.proposed`, `.bd-group.proposed`, `.bd-edge.proposed`, `.bd-edge-label.proposed` | what an *ask first* turn proposes, drawn on the canvas before it is applied: faint, dashed in `--accent-info`, not to be touched |
| `.bd-stage.drawing` (`.eraser`, `.panning`) | the plane while the pen is out: a crosshair over everything, a ring the eraser's width for the eraser, `grab` while space pans |
| `.bd-item.changed` | a thing a change made elsewhere just touched (board_sync.ts): the hover's `--accent-info` ring, fading out over 2.2 s (none under reduced motion), not drawn over the selection's ring |
| `.bd-saved` (`.offline`, `.failed`) | the board head's save word: saved, saving…, *offline · kept, retrying* in `--accent-warn` while the server does not answer, *not saved* in `--accent-danger` once it refused |
| `BoardHandoff` (`panels/board/handoff.tsx`): `.bd-handoff`, `.bd-handoff-title` | the board's hand-off, above the minimap: a dashed `--accent-brand` button on `--bg-app`, a 13 px semibold title over a `.hint` line. *make from the selection… →* or *make from the board… →* over what the make reads (a `MenuButton` of the make entries, which a second press closes), or *N prompts wait in generate →* over where they came from (it goes there). Not drawn when there is nothing to carry on |
| `.bd-item.bd-ink`, `.bd-ink-art`, `.bd-wet`, `.bd-mini-ink` | a drawing, a thing like any other: its strokes in an SVG filling its box; the stroke being drawn in a layer of its own until the pen lifts; a hollow box on the minimap |
| `MovingPicture` (`panels/board/live.tsx`): `.bd-live` (`.playing`) | a board picture that moves (a library animation, a sheet): the shared `Sprite` filling the picture's frame (`object-fit: contain`, pixels crisp), its thumbnail until it has been seen; `.playing` while it is on the board's clock; the press is the item's |
| `CharacterBody` (`panels/board/character.tsx`): `.bd-char-card` (`.gone`), `.bd-char-head`, `.bd-char-reel`, `.bd-char-anim` | a catalog character's card on a board (also `.bd-char-portrait`, `.none` without one; `.bd-char-sounds`, `.bd-char-sound`; `.bd-char-owed`, the bar's mark): a panel-coloured card like a sound's (`--bg-panel`, `--border-strong`, 6 px corners). Its head is a 44 px portrait (a person icon in a dashed box when it has none), the name in bold and a `.hint` line, each on one line (ellipsis); under it a reel of the made animations only, each the shared `Sprite` in a 64 px box with its name in `--text-tertiary` (a cell 64 × 82, 10 px apart, wrapping to the card's width); under that its sounds, each a `TrackLine` on a 24 px line. What is owed is not drawn on the card: it is one `badge warn mini` on the card's bar (*owed: run*). The card is as tall as these parts and no taller; its measures are also `cast.ts`'s (`cardHeight`), which works its frame out from them, so the two change together. `.gone` (the catalog no longer has it): a dashed border, no fill, a warn `Chip` |
| `CastShelf` (`panels/board/character_pick.tsx`): `.bd-cast-grid`, `.bd-cast-tile` (`.on`, `.there`) | the character dialog and its **character tile**, a new part (also `.bd-cast-head`, `.bd-cast-who`, `.bd-cast-name`, `.bd-cast-anims`). The dialog is a `chooser` (880, one height): a search `TextField` over a grid of tiles, three to a row, 10 px apart. A tile is a button on `--bg-app` with a `--border-subtle` border and 8 px corners: a 64 px portrait (the card's `.bd-char-portrait`), the name in bold and a `.hint` line (*role · 2 of 3 made*), each on one line (ellipsis), and under them a 40 px high row of the made animations, each the shared `Sprite` in a 40 px box, standing on its first frame and playing while the tile is hovered or focused; with none, the hint *nothing made yet*. `.on` (the one picked, `aria-pressed`) has a `--accent-brand` border; `.there` (already on this board) is no button, at 55 % opacity, an `info mini` badge *on this board* in the animations' place. Its `DialogFoot` says how many the catalog holds, with a `GoTo` to it, as the outcome, then *cancel* and the filled *put on the board*. For picking one catalog character with what it has in sight; not a picker of pictures |
| `SoundBody` (`panels/board/sound.tsx`): `.bd-sound`, `.bd-sound-card`, `.bd-sound-name`, `.bd-sound-line` | a sound on a board: a panel-coloured card (`--bg-panel`, `--border-strong`, 6 px corners) with its name on one line (ellipsis) over the shared `TrackLine`, whose waveform takes the width left; a press on the play button is the button's, anywhere else the item's |

## The story (asset-workbench)

`panels/story/` and `shared/owed.tsx`, styled in the `/* The story place */` section of `style.css`
(story canvas 2026-10-29, picked 1D + 1E, 2D with 2B, and 3E with 3F beside it). It reuses the shared controls (`PageHead`,
`Segmented`, `SelectBox`, `TextField`, `MenuButton`, `Chip`, `ChipGroup`, `ItemMenu`, `RemoveDialog`,
`NameDialog`, `Dialog`, `Avatar`, the catalog's `.st` and `.knob`) and adds what the canvas named as new
parts (AGENTS.md › Design):

| class | what |
| --- | --- |
| `.owed-chip` (`.none`, `.wide`), `.owed-strip` | `OwedChip` and `OwedStrip` (`shared/owed.tsx`): warn-toned, ok-toned with a tick at zero; the strip along a card's foot |
| `.stage-pips.steps` (`i.half`, `i.done`) | `StepPips`: StagePips' shape, round, a half state for a step begun |
| `.story-split`, `.story-outline`, `.story-tree`, `.story-act`, `.story-quest` (`.on`) | the outline beside the card; an act's head, a quest's row (`.story-grip` the handle, `.story-fold` the chevron) |
| `.story-card`, `.story-card-head`, `.story-title`, `.story-kind`, `.story-summary` | the quest card: a head with the name renamed in place, its kind chips, status, act, ‹ › and ⋯ |
| `.story-flag-lines`, `.story-flag-line`, `.fchip.info` | the flags a quest needs and gives, each a link to the quest at the other end; an info-toned filter chip |
| `.story-steps` (`.brief`), `.story-step` (`.head`, `.lit`, `.out`), `.story-pip` (`.begun`, `.done`) | the steps table and a row (`StepsHead`, `StepRow`); its state pip, a button that moves the step on or, read only, a mark (`StepPip`) |
| `.cat-story`, `.cat-story-cols`, `.cat-story-col`, `.cat-story-more`, `.script-row.read` | a character's story view in the catalog: the quests beside what it says, a group's foot, a script row that opens its dialog |
| `.story-unfold`, `.story-unfold-col`, `.story-unfold-row`, `.story-unfold-foot`, `.story-field` | the row unfolded into its form (2D), two columns under the lit row; a captioned control (a panel's knob) |
| `.story-map`, `.story-plane` (`.relating`), `.story-plane-in`, `.story-lane`, `.story-lane-title` | the map's panned and zoomed plane, a lane per act |
| `.story-node` (`.on`, `.barks`, `.lonely`, `.moving`), `.story-node-title`, `.story-node-line` | a quest node; dashed for barks, red when it needs a flag nobody gives |
| `.story-edges`, `.story-edge` (`.hand`), `.story-edge-label` (`.hand`) | the edges: solid info-coloured arrows read from the flags, dashed grey ties drawn by hand, the flag on the edge |
| `.story-pop`, `.story-pop-head`, `.story-pop-line`, `.story-legend`, `.story-plane-hint` | the node's card (a popover), the edge legend, the plane's hint |
| `.chip.danger`, `.story-write-text`, `.story-write-list` | a danger-toned chip (a flag nobody gives); steps from writing (2B), on the story's own list (`story-start-*`) |
| `.story-crumb`, `.story-dialog`, `.story-dialog-body` (`.beside`), `.story-flow-side`, `.story-step-dialog` | the dialog page's crumb and body, the flow's column beside the script (3F), a step row's quote mark |
| `.script`, `.script-row` (`.say`, `.state`, `.choice`, `.label`, `.jump`, `.end`, `.lit`, `.editing`, `.new`) | the script: one row per line, drawn by its kind; lit with its block, editing as its text, the new row at the foot |
| `.script-n`, `.script-body`, `.script-x`, `.script-input`, `.script-hint` | a row's number, its drawn body, its × (shown on hover), the text field a row turns into, the grammar hint |
| `.script-speaker`, `.script-words`, `.script-state`, `.script-choice`, `.script-label`, `.script-jump`, `.script-end` | the drawn kinds: the speaker line (small capitals, chips), the words, a state rule, an option, a label rule, a jump, the end |
| `.script-intent`, `.script-take` | last in the speaker line of a spoken line: its intent, and at the row's end its take, or why it has none |
| `.story-flow` (`.beside`), `.story-node.block` (`.start`), `.story-node.jump`, `.story-node.missing` | a dialog's flow on the shared plane; a block node (a brand rule at the start), a dashed jump stub, a red missing stub |
| `.story-node-line.said`, `.story-node-foot`, `.story-edge.next`, `.story-edge.jump`, `.story-edge-label.jump`, `.story-legend i.next` / `i.jump` | a block's first and last line, its foot; the fall-through (grey) and jump (dashed) edges and their legend; a condition is an `<i>` under the label |

## The log dock (asset-workbench)

`panels/log/`, styled after the `.log-*` rules in `style.css` (agent sessions canvas 2026-11-06,
picked 1B, 2B and 3B). The dock's tabs are `Tabs`; usage reuses `Facts`, `ActivityGrid` (its
`counted` says tokens) and `KindBar` (`indexed`); a session is removed with `RemoveDialog`. The
parts the canvas named as new:

| class | what |
| --- | --- |
| `.tabstrip.dock-tabs`, `button.log-tokens` | the dock's tabs, small `Tabs` in the log bar, each an icon and a word; today's tokens as a button that opens usage |
| `.ag-cols`, `.ag-session-row`, `.ag-mark`, `.ag-title`, `.ag-where`, `.n` (`.none`) | a session in the list, dense like a trail row (mono figures, right-aligned), the columns' heads over them |
| `.ag-detail`, `.ag-turn`, `.ag-at`, `.said`, `.did`, `.ag-refused`, `.ag-reply`, `.ag-actions` | a session unfolded under its row: a line per turn (its time a text button to the trail, a `.chip` for how it ended), then its buttons |
| `.ag-turns`, `.ag-turn-full`, `.ag-call-args`, `.ag-said`, `.ag-transcript` | each turn in the dialog: `Facts`, its calls (`AgentCallRow`s) with their arguments, the reply, the transcript in mono |
| `.use-body`, `.use-main`, `.use-side`, `.use-row` | usage's two columns: facts, calendar and split; the grouped table |
| `.use-table` (`td.none`, `tr.total`) | grouped figures: mono, right-aligned, the name column in the UI face, a total row in bold |
| `.ak-i0`, `.ak-i1`, `.ak-i2`, `.ak-irest` | `KindBar` coloured by place (`--id-0`, `--id-4`, `--id-2`, then `--border-strong`) |

## States

| class | what it is |
| --- | --- |
| `.empty-state` | a page's empty state (`EmptyState`), centred; `.empty-inline` a panel's |
| `.empty-state.could-not` | could not load (`CouldNotLoad`): the glyph, or the inline note, tinted danger |
| `.hint` | a faint helper line (shortcuts, guidance) |

## Shared typographic tags

| class | what it is |
| --- | --- |
| `.kind-badge` | the gallery's classification chip; `.missing` recolours it danger |
| `.value` / `.value-chip` | mono numeric readouts beside a control |
| `.sr-only` | words a screen reader says and the page does not show (a table's actions head) |

## Layout helpers

A place lays out by these, beside its own class, instead of a rule that only says flex and gap
(review 2026-12-20, P-13). They sit last in `style.css`, so they win over a rule of the same weight,
and a place's own selector (`.x .y`) still wins over them.

| class | what it is |
| --- | --- |
| `.row` | things in a row that wraps, centred on the line, 12px apart |
| `.stack` | things in a column, 12px apart |
| `.gap-2` … `.gap-10` | another step of the spacing scale for a `.row` or `.stack` (2, 4, 6, 8, 10) |
| `.one-line` | one line, cut with … where it does not fit |
| `.fit-contain` | the picture inside a box, as large as fits, whole |

## Sound

The sound place (`panels/sound/`), its voices and its effects drawn with the same parts: the class is the
contract, the name in italics what draws it. *voices n | effects n* is a `Segmented` first in the head
(*SideSwitch*, `side_switch.tsx`).

| classes | what it is |
| --- | --- |
| `.line-table`, `.line-said`, `.line-how` | *LineRow*, a line of dialogue as a `DataTable` row: its `.st`, its words over where they are said, its emotion as a chip over its intent, its take as a `TrackLine` (`voices/table.tsx`); *EffectRow*, a sound: its name over its length and that it *loops*, what is heard (`.effect-heard`), what the game plays (`effects/table.tsx`) |
| `.cast-head` on `.cat-group-head` | *CastHead*, a group's head: the avatar, the name, the voice in words, the voice to hear, what is owed, ⋯; only its chevron folds. Grouped by dialog it is the dialog's name with *play*; of effects, a character, *outside a character* or an action (*GroupHead*, `group_head.tsx`, drawn by each side's `heads.tsx`) |
| `.line-pane` on `.dpane` | *LinePane*, a line's one pane on every screen: who and its state, the words, emotion and intent, then the takes with *record again* (`voices/line_pane.tsx`); a voice's pane is `voice_pane.tsx`, a sound's `effects/pane.tsx` |
| `.sound-pair` (`.even`, `.one`) on `.fields` | two numbers to a row of a pane, captions over them: how long, 108px, beside *how loud* with its steps; `.even` two alike (the fades), `.one` a number the whole width (several sounds) (`effects/fields.tsx`, `effects/settings.tsx`) |
| `.sound-line` | one line of a pane that never wraps: words that take the width and what is at their end (a way back, a figure) |
| `.sound-switches` on `.row` | the switches of a pane's *more*, 20px apart |
| `.sound-levels` | *SoundLevels*, how loud each of the ticked sounds is, the loudest first: its name and its dB on a `.sound-line`; past 220px it scrolls in itself (`effects/settings.tsx`) |
| `.take-row` (`.dropped`), `.take-top`, `.take-under` | *TakeRow*, a take: hear it, *use this* or *in use*, ⋯; under it what it was made with, where that is not what is asked for now, how loud it stays where it cannot be as loud as asked, and what the check found (`take_parts.tsx`) |
| `.voice-tile` (`.picked`), `.voice-tile-top` | *VoiceTile*, one of the voices to pick from: its name and *pick this* (`.btn.pick-on` once it is, still the same button) over a `TrackLine` with a tall waveform; also *MakingTile*, those being made, with a stop (`cast_voices.tsx`) |
| `.listen-bar` on `.bulk-row` | *ListenBar*, lines or sounds heard in order, docked where the selection bar docks: back, pause, on, which one it is, how far (`listen_bar.tsx`) |
| `.track-line` (`.grow`), `.track-line-len` | a `TrackLine`: play, its waveform, its length, in tenths under ten seconds (*0.4 s*) and as a clock from there (*0:12*), as in every place a track's time is said (`trackText`); `.grow` fills its row, its waveform taking the width left; one that `loops` goes round until it is paused |

A line's state is an `.st`: *no voice* `.missing`, *to record* `.planned`, *recording* `.wip`, *to pick* `.review`,
*stale* `.stale`, *ready* `.done`. A sound's is the same: *no sound* `.missing`, *to make* `.planned`, *making* `.wip`.

## Section namespaces

A section's classes share a prefix and stay inside its own part of the stylesheet, under a
comment naming its module. They are listed so a prefix is not taken twice; what each class does
is the section's spec.

| prefix | belongs to |
| --- | --- |
| `line-`, `cast-`, `take-`, `voice-`, `listen-`, `sound-` | the sound place and a line wherever it is read |
| `landing-`, `hero-`, `proj-` | the landing page and its project cards (`stages/landing.tsx`) |
| `activity-`, `ak-`, `rl-`, `rail-` | the history rail and its event kinds (`panels/activity/activity.tsx`, `ui/activity.tsx`) |
| `log-` | the log dock (`panels/log/log.tsx`) |
| `cmdk-` | the ctrl+K palette (`panels/command.tsx`) |
| `set-`, `ta-`, `conn-`, `prog-`, `upd-` | settings (`panels/settings/settings.tsx`, `panels/editors.tsx`), its updates section (`panels/updates.tsx`) |
| `game-`, `whose`, `tags-` | the game place's tabs and about (`panels/game.tsx`, `panels/game_about.tsx`, `panels/disk.tsx`), the pipelines table's owner tag, the tags tab (`shared/tags_tab.tsx`) |
| `adv-`, `rr-`, `sel-box`, `mirror-`, `wave-` | generate's advanced params, a row's render count, a tile's tick box (`.dd-tick`'s 14px box in a 20px button, off on `--on-media-*`, on `--accent-info`; `.tile-check` shares it), the mirrored copy, a track's bars |
| `browse-` | a path field and *choose…* (`shared/folder_browser.tsx`); the open dialog's closed games |
| `src-`, `merge-`, `copy-`, `import-` | a game's sources, merge, copy from another game, import (`shared/games.tsx`, `shared/copy_from_game.tsx`) |
| `pipe-`, `pp-`, `pipes-`, `comfy-` | the pipeline dialog, the pipelines table, the ComfyUI status |
| `render-`, `source-`, `palette-`, `char-`, `sweep-`, `regen-` | generate: the one-column form (`render-setup`, `render-folds`), its blocker pill (`render-blocker`), sources (`.warn`), palette, character, sweeps |
| `own-`, `peditor-`, `song-`, `dsc-`, `pchat-`, `stale-` | the prompts step: own prompts, the editor, songs, describe, chat edit, render from the list |
| `plib-`, `pbrowse-`, `pdetail-`, `pline-` | the prompts place and the library drawer (`panels/prompts_place.tsx`, `panels/prompts_browser.tsx`, `shared/prompt_parts.tsx`) |
| `rf-` | refine (`stages/prompts/refine_panel.tsx`) |
| `group-`, `fbar-`, `tagedit-`, `likeness-` | the gallery by prompt, the filter bar, the tag editor, likeness |
| `lib-`, `hist-` | the library place, its drawer's lineage, an item's history (`stages/assets/`, `shared/history.tsx`) |
| `fs-`, `fsv-` | frame sets and the frame viewer (`stages/assets/frame_sets.tsx`, `shared/frameviewer.tsx`) |
| `lbx-`, `clip-`, `track-`, `anim-`, `onion` | the viewer and the players (`shared/lightbox.tsx`, `clip_player.tsx`, `track_player.tsx`, `anim_play.tsx`); `.onion` the frame before shown faintly (here and in normalise) |
| `handoff-`, `newer-`, `norm-`, `fedit-`, `assign-`, `dirs-` | the build steps: the hand-off, newer renders, normalise, edit with a pipeline (sets and renders), sheet slots, missing directions |
| `pack-set`, `pack-set-tint`, `pack-region` | the sheet's sets (canvas C2): a row per set with its tint, and that tint over its frames on the preview (`--tint`, an `--id-n` by place) |
| `pack-grid`, `pack-cell`, `pack-cell-n` | a grid sheet's cells over its preview, numbered (sheet grid canvas, G1) |
| `strip-run` | runs on animate's sheet strip, their ends and their row (sheet grid canvas, L3); the ends and the row share `clip-end` and `clip-range`'s rules |
| `pack-cell-ghost`, `pack-order`, `pack-set-pic`, `pack-set-kind`, `pack-sets-drop`, `pack-drop-hint` | the sheet's cells moved and its single pictures (sheet canvas 2026-11-03, F2a and M3) |
| `seq-` | *what plays* under animate's player (`stages/build/animate/animate_seq.tsx`, sheet canvas S7) |
| `strip-mode`, `strip-order` | the sheet strip's *frames \ |
| `reorder-` | things dragged into another order (`ui/reorder.tsx`, sheet canvas 2026-11-03, O1): the list, its rows and their grip, the one held, the drop line |
| `panel-grip` | a side panel's edge, dragged to set its width (`ui/panel_grip.tsx`) |
| `own-body`, `own-list`, `own-item` (`.off`), `own-help`, `own-way` | *+ my own* (prompts canvas 2026-10-31, O1B2): one field, the prompts it adds as rows with a `Check` (`.off` left out), label and tags, the *ways to write several* card in `--bg-panel-raised` beside |
| `mc-` | add to the catalog (`shared/make_dialog.tsx`), with `make-` |
| `rot-` | rotate: the picture, the rows of words beside the direction pad, the picks and the clips (`shared/rotate_dialog.tsx`) |
| `moves-`, `move-item` (`.off`, `.open`), `move-row`, `move-fold`, `move-sent`, `move-name`, `move-length`, `seam` (`.ok`/`.warn`) | make moves: the ask (the words every move shares on the left, `.moves-said` and `.moves-unwanted`; a row per move with a `Check`, its name, a length `Segmented`, its words and a chevron that unfolds `SentText`), the seam pill of a looping clip, the build lines and *into the catalog* (`stages/build/moves.tsx`) |
| `lane-` | the clip lane: its numbered steps, each `.waiting`/`.running`/`.done`/`.stopped` (`stages/build/clip_lane.tsx`) |
| `disk-`, `prune-` | the disk place and the prune sheet |
| `cat-`, `pkr-`, `ptile-`, `reel-`, `sides-`, `lineup-` | the catalog, the picker, a character's reel and sides, the line-up (above) |
| `snd-` | a character's sounds: a sound's row, an animation's frames with a tick where a sound starts, the action rows, the library's tracks to tick (`stages/catalog/sound_parts.tsx`, `cell_sounds.tsx`, `sounds_view.tsx`) |
| `bd-` | the board (above) |
| `story-`, `owed-` | the story place (`panels/story/`; `story-start-*` and `story-count` are what a writer wrote, to tick), the owed chip and strip (`shared/owed.tsx`) |
| `shell-`, `setbar-`, `step-`, `stepper`, `stepbar` | the shell's columns (`app/app_shell.tsx`), the build steps' set bar (`stages/build/build_setbar.tsx`, with `replace-ask`), the stepper and its steps (`panels/stepper.tsx`) |
| `settings-` | a side list beside its page: the settings dialog and the make dialog (`.dialog.settings`: `.settings-nav`, `-main`, `-page`, `-search`) |
| `toast`, `toasts`, `toast-` | the toasts (`ui/banner.tsx`): `.toast-body`, `-icon`, `-text`, `-count`, `-more`, `-bar` |
| `rt-` | a `TabStrip` tab's parts: its kind, ring and progress (`ui/tab_strip.tsx`) |
| `color-` | `ColorBox` and its pop (`ui/color_box.tsx`, `ui/color_parts.tsx`) |
| `bulk`, `bulk-` | the selection bar and the bulk actions (`shared/selection_bar.tsx`, `shared/bulk_bar.tsx`) |
| `remove-` | `RemoveDialog`'s body, counts and keys (`shared/remove_dialog.tsx`) |
| `exp-head` | `ExperimentalMark`'s explaining badge (`ui/experimental_mark.tsx`) |
| `note-error`, `note-warn` | a line under a form saying what went wrong or what to mind, on the danger or warn tint (the board chat, the recipes planner, a settings section; in a dialog it is `DialogError`) |
| `open-dialog` | open a project (`stages/open.tsx`) |
| `preset`, `preset-list` | a pipeline's presets (`stages/pipeline.tsx`) |
| `kind-chip`, `kind-note` | a clip source's kind (`stages/clip_sources.tsx`) |
| `also-line` | a run's *also made* line (`stages/generate/run_view.tsx`) |
| `ctx-swatch` | a colour in edit's context menu (`stages/build/edit/menus.tsx`) |

The build steps' `build.css` keeps its own, served under `.build-scope`: `compare-` (edit's
method compare), `shade-` (the pipette's nearby shades), `layer-`/`layers-` (the layers strip, edit's and compose's),
`selection-` (edit's selection), `picks-` (pick's tray), `sheet-` (pack's play view), `seam-`
(animate's loop seam), and compose's `cs-` (sources), `cp-` and `tl-` (attached layers and their
timeline).

## Class names

Component classes are namespaced by what they belong to: `dd-` for the select /
combo / number controls, `job` / `seg` / `rprompt` / `rtile` for progress,
`jstrip` for a job's row, `jobs-` for the title bar's pill and the jobs page, `cat-` for the
catalog, `bd-` for the board. The older shared classes (`.keep`,
`.chip`, `.cap`, `.step`, `.tab`) have short generic names and are styled
globally, so a new component must not reuse one for something else. The select
list once did, with the activity rail's `.hi` (since gone), and inherited its layout.

When one page hosts pages written apart (the build steps, once sprite-workbench's
and still styled by their own `build.css`), the guest's stylesheet is
served scoped under a wrapper class (`.build-scope`, `web/scopecss.py`) rather
than renamed, so its generic names cannot reach the host's elements. Its `:root`
token blocks stay global but weigh nothing, so the host's tokens win.
