# Component catalogue

Every reusable piece of asset-workbench's UI in one place: what it is, where it lives,
what it takes, and what it replaces. Use it to **implement a UI element**: find what
the page needs in [section 1](#1-i-need-to), copy the recipe in
[section 8](#8-recipes), and write no markup a component below already draws.

[`ui-components.md`](ui-components.md) says *how* a shared component is built and when
to add one; [`../design/components.md`](../design/components.md) catalogues the CSS
classes.

Paths are under `apps/asset-workbench/src/asset_workbench/ui/static/`. The layer order
is vendor → lib → ui → state → shared → stages and panels → `app.js`; a module imports
only from layers to its left (`tests/ui/test_ui_layers.py`).

In the tables, **props** lists the ones a caller normally passes, not every optional
one, and **instead of** names the hand-rolled version a reviewer sends back.

## 1. I need to…

| I need to                                                   | use                                               | file                                |
| ----------------------------------------------------------- | ------------------------------------------------- | ----------------------------------- |
| show a render or library picture as a card                  | `ImageTile`                                       | `shared/imagetile.js`               |
| star, tag, filter or bulk-mark a list of pictures           | `useMarked` + `Marks` / `MarksBulk`, `StarButton` | `shared/marks.js`                   |
| show a picture large, with its prompt and parameters        | `Lightbox` (pass `onMark` for star and tags)      | `shared/lightbox.js`                |
| list the keyboard shortcuts of a grid or view               | `KeyHints` (`keys` as `[[key, what]]`)            | `ui/components.js`                  |
| draw a picture, clip or track at size                       | `Media`                                           | `shared/media.js`                   |
| show a small picture with nothing on it (a strip, a tile)   | `Thumb` (`item` or `src`)                         | `shared/thumb.js`                   |
| show, name or send a render, library file or frame set      | `sourceOf(item)`, `keyOf`, `fromKey`              | `shared/sources.js`                 |
| open a modal                                                | `Dialog` (+ `ConfirmDialog` for a question)       | `ui/dialog.js`, `shared/confirm.js` |
| choose one of two to four views                             | `Segmented`                                       | `ui/components.js`                  |
| filter by a chip, or choose one or several from a chip row  | `Chip`, `ChipGroup`                               | `ui/chip.js`                        |
| show how much happened on each day, in weeks                | `ActivityGrid` (+ `activityStats`)                | `ui/activity.js`                    |
| show how an activity splits by kind, as a bar with a legend | `KindBar` (+ `kindTotals`)                        | `ui/activity.js`                    |
| choose one value from a list                                | `SelectBox` / `Select`                            | `ui/components.js`                  |
| pick a colour                                               | `ColorBox`                                        | `ui/components.js`                  |
| set something on or off                                     | `Switch`                                          | `ui/components.js`                  |
| tick rows in a list                                         | `Check`                                           | `ui/components.js`                  |
| enter a number, a line of text, a value with suggestions    | `NumberField`, `TextField`, `ComboBox` / `Combo`  | `ui/components.js`                  |
| search with `key:value` terms that stand as chips           | `QueryInput`                                      | `ui/components.js`                  |
| tell the user something                                     | `useBanner()`                                     | `ui/banner.js`                      |
| follow a request that takes a while                         | `useProgress()` / `useJob(stage)`                 | `state/progress.js`                 |
| run a request from a button (busy, its error)               | `useAction({inline})`                             | `ui/action.js`                      |
| draw or send a pipeline parameter by its kind               | `paramKind(field)`, `sweepable`                   | `shared/param_kinds.js`             |
| remember a setting between visits                           | `usePref(key, fallback)`                          | `lib/prefs.js`                      |
| call the server                                             | an object in `lib/api.js`                         | `lib/api.js`                        |
| browse the disk for a folder or a file                      | `FolderBrowser` + `useFolder(pick)`               | `shared/folder_browser.js`          |
| choose existing pictures                                    | `PickerBody` in a `PickerDialog`, or inline       | `shared/picker.js`                  |

## 2. General controls (`ui/`)

Know nothing about renders, prompts or projects. Any page may use them.

| component                       | file               | props                                                                                   | use for                                                                                                                                                                                                                             | instead of                                                              |
| ------------------------------- | ------------------ | --------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------- |
| `Dialog`                        | `ui/dialog.js`     | `label`, `onClose`, `wide`, `className`, `scrimClass`, `locked`, `role`, `onKey`, children | the modal shell: scrim click, Escape, role and name. You draw `DialogHeader`, `.dialog-body`, `.dialog-footer` inside. `locked` while a job runs. A modal key layer: Escape closes the innermost dialog only, the lightbox over it first, and nothing under it hears a key; `onKey(event, key)` is the dialog's own keys | a `.dialog-scrim` + `.dialog` written by hand, a window Escape listener |
| `Drawer`                        | `ui/drawer.js`     | `title`, `hint`, `lead`, `label`, `onClose`, `foot`, children                           | a side panel over the page's right edge (the catalog's editors): head with close, scrolling body, foot of actions; Escape closes it, also from a field in it | an `aside.cat-drawer` with its own Escape listener |
| `DialogHeader`                 | `ui/dialog.js`     | `title`, `onClose`, `disabled` | the title row of a `Dialog` with its close button; `disabled` while a job runs | a `.dialog-header` with a hand-written `icon-btn` close |
| `KeyHints`                      | `ui/components.js` | `keys` (`[[key, what]]`), `className`                                                   | the sticky bar of keyboard shortcuts under a grid (gallery, library) or view (compare, with `cmp-keys` to un-pin it)                                                                                                               | a hand-written `.key-hints` div                                         |
| `Tabs`                          | `ui/components.js` | `label`, `tabs` (`[id, label, marked?]`), `value`, `onChange`                           | a row of tabs over one panel at a time, for a dialog whose parts are different things (arrow keys move; a marked tab shows a dot)                                                                                                   | a `Segmented` or a row of buttons for sections                          |
| `Segmented`                     | `ui/components.js` | `label`, `value`, `options`, `onChange(value)`, `wide`, `className`, `disabled`         | two to four views of the same thing. Options are `[value, label]` or `{value, label, disabled, title, className}`; a label may be a node (a count). `onChange` gets the option's own value                                          | a `.fseg` of buttons                                                    |
| `ActivityGrid`                  | `ui/activity.js`   | `days` (`[{date, total}]`), `weeks`, `selected`, `onPick(date \| null)`, `label`        | a GitHub-style calendar of days, stronger cells for busier days, with a legend. Click a day to pick it, again to clear. `activityStats(days)` gives total, streak and busiest day                                                   | a grid of divs built by hand                                            |
| `KindBar`                       | `ui/activity.js`   | `kinds` (`kindTotals`' answer: `[[kind, n]]`), `label`                                  | one bar split by how much of each event kind, with a legend of swatch, count and name; colours are `.ak-<kind>` tokens. `kindTotals(days or kinds)` groups the build half's steps as `build` and the rest as `other`                | chips or a hand-made stacked bar                                        |
| `SelectBox`                     | `ui/components.js` | `label`, `value`, `options`, `onChange`, `searchable`, `variant` (`"chip"`), `disabled` | one value from a list (searches itself past 8 options)                                                                                                                                                                              | `<select>`, popover buttons                                             |
| `Select`                        | `ui/components.js` | `SelectBox` props plus `title`                                                          | the same, inside a `.knob` row with its caption                                                                                                                                                                                     |                                                                         |
| `ComboBox`                      | `ui/components.js` | `label`, `value`, `options`, `onInput`, `placeholder`                                   | free text with suggestions                                                                                                                                                                                                          | `<input list>` + `<datalist>`                                           |
| `Combo`                         | `ui/components.js` | `ComboBox` props plus `title`                                                           | captioned `ComboBox`                                                                                                                                                                                                                |                                                                         |
| `QueryInput`                    | `ui/components.js` | `label`, `value`, `onChange(text)`, `keys`, `suggestions`, `placeholder`                | a search box whose finished `key:value` terms are chips                                                                                                                                                                             | a hand-made chip row + `<input type=search>`                            |
| `MenuButton`                    | `ui/components.js` | `label`, `items`, `onPick`, `disabled`, `className`                                     | a button that opens a list of actions                                                                                                                                                                                               | a dropdown of buttons                                                   |
| `NumberField`                   | `ui/components.js` | `label`, `value`, `onChange`/`onInput`, `min`, `max`, `step`, `stepper`, `unit`         | a number (`stepper=${false}` for ids)                                                                                                                                                                                               | `<input type="number">`                                                 |
| `ColorBox`                      | `ui/components.js` | `label`, `value` (`#rrggbb`), `onInput`, `palette()`, `paletteLabel`                    | a colour: a swatch that opens a picker (saturation x value square, H/S/V or R/G/B sliders with numbers, hex, `palette()`'s colours, the last ten picked)                                                                            | `<input type="color">`                                                  |
| `TextField`                     | `ui/components.js` | `label`, `value`, `placeholder`, `onInput`                                              | a short line of text                                                                                                                                                                                                                | a bare styled `<input>`                                                 |
| `Switch`                        | `ui/components.js` | `label`, `checked`, `onChange`, `ariaLabel`                                             | a setting that is on or off                                                                                                                                                                                                         | `<input type="checkbox">`                                               |
| `Check`                         | `ui/components.js` | `label`, `checked`, `onChange`, `ariaLabel`                                             | choosing rows in a list; a visible native box                                                                                                                                                                                       | a bare checkbox                                                         |
| `Chip`                          | `ui/chip.js`       | `on`, `onClick`, `count`, `role`, `onRemove`, `label`, `title`, `disabled`, `expanded`, `className` | the filter chip: a toggle with `on` (`aria-pressed`), an action without; `count` in mono after the label; `onRemove` makes it a chip standing for something set, with a clear button (`label` names it) | a `<button class="fchip">` written by hand |
| `ChipGroup`                     | `ui/chip.js`       | `label`, `options`, `value`, `onChange`, `kind` (`"radio"`/`"tab"`), `className`, `chipClass`, `disabled` | a row of chips: an array `value` toggles several (`role=group`), one value chooses one (`radiogroup`, or `tablist` with `kind="tab"`). Options are `[value, label, count?]` or `{value, label, count, title, disabled, className}` | a `.map` of `fchip` buttons |
| `BannerProvider`, `useBanner()` | `ui/banner.js`     | `useBanner()` returns `(error, isError)`                                                | telling the user anything                                                                                                                                                                                                           | `alert()`, local message lines                                          |
| icons                           | `ui/icons.js`      | `size`; `IconStar` and `IconPin` also `filled`                                          | any icon                                                                                                                                                                                                                            | inline `<svg>`, icon fonts                                              |

`ui/components.js` also exports `TARGET_MODELS`. Icons available: Gear, Plus, X, Check,
ArrowRight, ArrowUp, Trash, Folder, Refine, Clock, Pencil, Copy, Activity, Alert, Image,
Text, Film, Audio, Comfy, ChevronDown, Minus, Expand, Refresh, Dice, Star, Pin, Bookmark,
Checklist, Library. A missing icon is added to `ui/icons.js` as a Lucide path, not drawn inline.

`Segmented` is for views of one thing, `Tabs` for different parts of a dialog; they differ
in role (`aria-pressed` buttons in a group, against `role=tab` with `aria-selected`). A row
of filter chips is a `ChipGroup`; the only `fchip` written by hand is `SelectBox`'s chip trigger.

## 3. Images, marks and selection (`shared/`)

Starring, tagging, filtering and bulk actions are **one system**: `useMarked` holds a
list's state; the pieces below draw it.

| component / hook                          | file                        | props                                                                                                                                                                                                                                                                                                                                                             | use for                                                                                                                                                                                                                                        | instead of                          |
| ----------------------------------------- | --------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------- |
| `ImageTile`                               | `shared/imagetile.js`       | card: `item`, `src`, `caption`, `selected`, `kept`, `cursor`, `at`, `className`, `badge`, `overlay`, `onClick`, `onOpen`, `dblOpen`, `tools`, `onSelect`, `onStar`, `onDelete`, `deleteLabel`, `onKeep`. compact: `compact`, `status`, `item`, `src`, `alt`, `caption`, `skipping`, `error`, `onRetry`, `retryLabel`, `onOpen`, `onStar`                          | **the** thumbnail card. The card (`.gallery-tile`) is the gallery, library and batch viewer; `compact` (`.rtile`) is the square in a render list and also draws queued, running and failed. An action is drawn only when its handler is passed | a tile's markup copied per view     |
| `TileSize`, `useTileSize`, `tileSizeKey`  | `shared/tilesize.js`        | `value`, `onChange`; `(place, scope)` → `[size, setSize]`; `(event, size, setSize)` → took the key                                                                                                                                                                                                                                                                | the S / M / L switch over a tile grid, remembered per place; `tileClass(size)` goes on what holds the grids and `-` / `=` step it from a grid's `onKey`                                                                                        | a grid's own column-width control   |
| `useMarked`                               | `shared/marks.js`           | `(list, setList, markFn, showBanner)` → `{filter, shown, selected, toggleSelected, selectMany, deselect, bulk, apply}`                                                                                                                                                                                                                                            | star, tag, filter and select state for a list. `apply(ids, {starred, add_tags, remove_tags})`                                                                                                                                                  | a page's own selection and tag code |
| `StarButton`                              | `shared/marks.js`           | `on`, `onClick`, `size`                                                                                                                                                                                                                                                                                                                                           | the round star on a thumbnail (shown on hover, always once on)                                                                                                                                                                                 | a local star button                 |
| `TagChips`, `TagEditor`                   | `shared/marks.js`           | `tags`; `tags`, `suggestions`, `onAdd`, `onRemove`, `inputRef`                                                                                                                                                                                                                                                                                                    | tags under a tile; adding and removing tags on one item                                                                                                                                                                                        |                                     |
| `FilterBar`, `NoMatch`                    | `shared/marks.js`           | `items`, `filter`, `onChange`, `shown`, `searchable`; `filter`, `total`, `onClear`                                                                                                                                                                                                                                                                                | starred-only, tag chips and search over a list; the empty state when a filter hides all                                                                                                                                                        | a picker's own filter chips         |
| `BulkBar`, `Marks`, `MarksBulk`           | `shared/marks.js`           | `marked` plus optional `onBuild`, `onExport`, `onKeep`, `onDiscard`, `onCompare`, `onDelete`, `deleteLabel`                                                                                                                                                                                                                                                       | actions on the selected items; a button shows only if its handler is passed                                                                                                                                                                    |                                     |
| `PickTick`                                | `shared/marks.js`           | `on`, `onClick`                                                                                                                                                                                                                                                                                                                                                   | a tile's selection tick (`ImageTile` draws it for `onSelect`)                                                                                                                                                                                  |                                     |
| helpers                                   | `shared/marks.js`           | `tagsOf`, `tagCounts`, `NO_FILTER`, `isFiltering`, `applyFilter`, `merged`, `pickMarks`, `MAX_TAGS`                                                                                                                                                                                                                                                               | filtering and merging server answers back into a list                                                                                                                                                                                          |                                     |
| `Lightbox`                                | `shared/lightbox.js`        | `items`, `index`, `onIndex`, `onClose`, `onMark` (star, tags, keys `s` and `t`), `onKeep`, `kept`, `onUse`, `onMore`, `onDelete`, `historyOf`, `editorOf`, `alsoOf`, `knownTags`, `useLabel`, `heading`                                                                                                                                                                     | any picture viewed large. **Pass `onMark` wherever the items are renders**                                                                                                                                                                     | a second viewer                     |
| `RenderLightbox`                          | `shared/lightbox.js`        | `ids`, `id`, `onClose`                                                                                                                                                                                                                                                                                                                                            | a lightbox that loads renders by id (marks included)                                                                                                                                                                                           |                                     |
| `OpenIn`                                  | `shared/open_in.js`         | `target` (`{kind, id}`), `also`, `wide`                                                                                                                                                                                                                                                                                                                                           | the button that opens a render or library file in an image editor; pass it to `ImageTile` as `tools` `also` adds the workbench's own actions ([{id, label, onPick}], e.g. make character…) to the same menu, which is then drawn even with no program found; `remove` ({label, onPick}) puts a red delete entry at its foot. | a local open button                 |
| `Media`                                   | `shared/media.js`           | `item`, `src`, `className`                                                                                                                                                                                                                                                                                                                                        | a picture, a clip that plays or a track with its player, at size                                                                                                                                                                               | a local `<img>`/`<video>` switch    |
| `MediaBadge`                              | `shared/pipeline_kind.js`   | `item`                                                                                                                                                                                                                                                                                                                                                            | the film / audio mark on a tile whose item is not a picture                                                                                                                                                                                    | a local badge                       |
| `CompareView`                             | `stages/gallery_compare.js` | `items`, `kept`, `onKeep`, `onStar`, `onClose`                                                                                                                                                                                                                                                                                                                    | two to four renders side by side                                                                                                                                                                                                               | a lightbox per render               |
| `PickCaption`, `PickDetail`, `usePointed` | `shared/pickdetail.js`      | `img`, `hint`; `usePointed(images)`                                                                                                                                                                                                                                                                                                                               | caption under a picker tile; the prompt of the picture pointed at                                                                                                                                                                              |                                     |
| `History`                                 | `shared/history.js`         | `kind`, `id`, `project`, `onOpen`, `empty`                                                                                                                                                                                                                                                                                                                        | the lineage of an item                                                                                                                                                                                                                         |                                     |
| `Avatar`                                  | `shared/catalog_status.js`  | `name`, `size`, `src`, `starred`                                                                                                                                                                                                                                                                                                                                  | a round portrait or initials, with a mini star                                                                                                                                                                                                 |                                     |

`Thumb` (`shared/thumb.js`; `item` as `{kind, id}` or a catalog link, or `src`; `w`, `alt`, `lazy`,
`className`, `fallback`, `onError`) is every picture where only the picture is wanted. A picture that
fails to load shows the first letter of what it is (`.thumb-none`). `renderRef(id)` and `libraryRef(id)`
make an `item`. Where a picture comes from is one record per kind in `shared/sources.js` (`SOURCES`:
`thumbUrl`, `imageUrl`, `word`, `media`, `name`, `home`, `field`, `starred`); code holding a picture asks
`sourceOf(it)` instead of testing `kind`, and a new kind is a record there.

### Pickers (choose existing pictures)

Every picker is `PickerBody` (`shared/picker.js`) with the pick shape of `ImageTile`; spec in
`sections/pickers.md`. A new place that chooses a picture uses it, never its own grid.

| component        | file                           | props                                              | use for                                              |
| ---------------- | ------------------------------ | -------------------------------------------------- | ---------------------------------------------------- |
| `PickerBody`     | `shared/picker.js`             | `places`, `given`, `keep`, `refuse`, `chosen`, `multi`, `onClick`, `onUse`, `detail`, `starredFirst`, `recent`, `onTake`, `onMark`, `place`, `inline` | tabs, filters, tiles, size and the prompt pane; inline in a step or a drawer |
| `PickerDialog`   | `shared/picker.js`             | `title`, `hint`, `footer`, `onClose`, `className`  | the modal around a body                              |
| `PicturePicker`  | `shared/picturepicker.js`      | `picked`, `onPick`, `onUse`                        | renders, library or a disk file; remembers the last six |
| `ImagePicker`    | `shared/imagepicker.js`        | `images`, `title`, `current`, `onPick`, `onClose`  | one image from a given list; a click picks           |
| `SourcesPicker`  | `shared/sourcespicker.js`      | `images`, `initial`, `onUse`, `onClose`            | several images, in order                             |
| `SourceField`    | `stages/generate_sources.js`   | `source`, `slot`, `prompts`, `images`, ...         | the generate step's source image; its filmstrip is an inline body |
| `ComposeGallery` | `stages/build/compose_gallery.js` | `picked`, `onToggle`                            | compose's gallery tab, an inline body                |
| `LinkField`      | `stages/catalog/link_field.js` | `label`, `value`, `onChange`, `portrait`, `subject`| a catalog entry's linked picture (library, frame sets) |

## 4. Scope, jobs and progress

| component / hook                                                                                                  | file                      | props                                                                                      | use for                                                                                                                                                                                                |
| ----------------------------------------------------------------------------------------------------------------- | ------------------------- | ------------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `ScopeBar`                                                                                                        | `shared/gallery_scope.js` | `images`, `kept`, `scope`, `onChange`, `showKept`, `busy`                                  | run, pipeline and kept filters; helpers `applyScope`, `sortImages`, `groupByRun`, `groupByPrompt`, `runLabel`                                                                                          |
| `RenderJob`                                                                                                       | `shared/jobpanel.js`      | `job`, `prompts`, `onStop`, `controls`, `waiting`                                          | a render in flight, a compact `ImageTile` per image; with `controls` (useJob's `renders`) pause, resume, stop now or after this image, and pause or stop one prompt                                    |
| `RenderResult`                                                                                                    | `shared/jobpanel.js`      | `images`, `prompts`, `failed`, `stopped`, `unfinished`, `onOpen`, `onRetry`, `onStar`      | what a render left behind; `onStar` stars from the tile; `unfinished` are the images a stop left unmade                                                                                                |
| `WaitingRenders`                                                                                                  | `shared/jobpanel.js`      | `queued`, `onCancel`                                                                       | the renders waiting behind the running one, each with a way off the line                                                                                                                               |
| `PromptsJob`, `PromptsOutcome`                                                                                    | `shared/jobpanel.js`      | `job`, `count`, `onStop`; `incomplete`, `received`, `wanted`, `onKeep`, `onRetry`          | prompt writing in flight and its outcome                                                                                                                                                               |
| `useRowRender`, `RowRender`, `RowTakes`, `StaleNote`                                                              | `shared/row_render.js`    | `useRowRender({rows, apply, onChanged})`; `rr`, `at`                                       | rendering one prompt's images from its row                                                                                                                                                             |
| `useProgress()`, `useJob(stage)`, `useLiveJob()`, `useJobs()`, `useIsLive()`, `useViewer(fn)`, `ProgressProvider` | `state/progress.js`       |                                                                                            | any request that takes a while; never a local spinner and poll loop. A render (`opts.render`) goes into the project's line on the server; `useJob` also hands back the line and its `renders` controls |
| `useRenderLine(key)`                                                                                              | `state/progress.js`       | the open project's id, or null                                                             | the app saying which project's render line to follow; returns it, with `resume` and `clear` for what a restart left                                                                                    |
| `RefineProvider`, `useRefineLoops()`                                                                              | `state/refine.js`         |                                                                                            | the refine loop's state, kept on the server                                                                                                                                                            |
| `ComfyHealthProvider`, `useComfyHealth()`                                                                         | `state/comfy.js`          |                                                                                            | whether ComfyUI answers (`{ok, host, version, error, checking, recheck}`), polled for the whole page; never a stage's own check                                                                        |
| `ComfyStatus`, `ComfyOffline`                                                                                     | `shared/comfy_status.js`  | `onSettings`; `what`                                                                       | the title bar's ComfyUI mark; the warning line a step that renders, refines or describes shows while ComfyUI is down                                                                                   |
| `RenderBar`                                                                                                       | `stages/generate_bar.js`  | `prompts`, `per`, `seconds`, `blocker`, `rendering`, `waiting`, `unit`, `each`, `onRender` | the render button with its estimate                                                                                                                                                                    |

## 5. Dialogs and panels

Every dialog below is a `Dialog` with its own header, body and footer.

| component           | file                          | props                                                  | use for                                       |
| ------------------- | ----------------------------- | ------------------------------------------------------ | --------------------------------------------- |
| `ConfirmDialog`     | `shared/confirm.js`           | `title`, `body`, `action`, `onConfirm`, `onClose`      | any "are you sure" (Enter answers yes)        |
| `ExportDialog`      | `shared/exportdialog.js`      | `count`, `onClose`, `onZip`, `onFolder`, `onBuild`, `onContact` | exporting a selection                |
| `BuildSheet`        | `shared/handoff.js`           | `images`, `onClose`, `onBuilt`                         | handing renders to the build stages           |
| `MakeCharacter`     | `shared/character_dialog.js`  | `images`, `onClose`, `onMade`                          | making a catalog character from renders       |
| `BatchView`         | `panels/batchview.js`         | `event`, `onClose`                                     | a past batch's pictures (starrable)           |
| `DescribeDialog`    | `stages/describe_dialog.js`   | `onInsert`, `onClose`, `initial`                       | describing a picture into a prompt            |
| `PasteDialog`       | `stages/own_prompts.js`       | `rows`, `onAdd`, `onClose`                             | pasting several prompts                       |
| `PipelineDialog`    | `stages/pipeline_dialog.js`   | `current`, `onUse`, `onClose`, `onCleared`, `onChanged`| choosing a pipeline                           |
| `RefinePanel`       | `stages/refine_panel.js`      | `row`, `slot`, `rules`, `onUse`, `onSave`, `onClose`   | the refine loop on one row                    |
| `Settings`          | `panels/settings.js`          | `settings`, `onSaved`, `onClose`                       | the settings dialog                           |
| `FrameSource`, `MirrorSheet`    | `stages/build/`           | see files                                              | import frames, mirror a set                   |
| `RemoveSheet`       | `shared/removeset.js`         | `sets` (`{name, project?}`), `onClose`, `onDone`       | remove frame sets (the set bar, the frame sets place) |
| `PromptsPane`, `StylesPane` | `shared/prompt_panes.js` | see file                                               | the saved prompts and styles lists            |
| `PromptSearch`, `VersionList`, `PromptDiff`, `PromptText` | `shared/prompt_parts.js` | `usePromptSearch(...)`, `usePromptVersions(...)`; see file | the prompt library's search, versions and diff, in the browser and the panes |
| `FolderBrowser`     | `shared/folder_browser.js`    | `folder` (`useFolder(pick)`), `onFile`, `chosen`, `fileIcon`, `badge`, `empty`, `className` | browsing the disk: path box, up, entries (open, pipeline import, frame import) |
| `DescribePipelineSelect`, `useDescribePipelines` | `shared/describe_pick.js` | `pick`, `disabled`           | choosing which pipeline describes a picture   |
| `KindTag`, `PipelineIcon`, `makesLine`, `becauseLine`, `kindOf`, `mediaOf`, `isPicture` | `shared/pipeline_kind.js` | `type`, `size`, `title` | what kind a pipeline is (image, video, audio, text) |
| `StatusTag`, `DirectionSquares`, `Ring`, `STATUSES`, `PRIORITIES` | `shared/catalog_status.js` | | catalog status, coverage and progress marks |

## 6. Plumbing (`lib/`)

Not components, but every page uses them; do not re-implement.

| module           | exports                                                                                               | use for                                           |
| ---------------- | ----------------------------------------------------------------------------------------------------- | ------------------------------------------------- |
| `lib/html.js`    | `html`                                                                                                | the one template tag (htm bound to Preact's `h`)  |
| `lib/api.js`     | `getJson`, `postJson`, and one object per area: `projects`, `prompts`, `refine`, `generate`, `gallery`, `library`, `lineage`, `promptLibrary`, `describe`, `preferences`, `settings`, `build`, `catalog` | every server call. Urls such as `generate.thumbUrl(id, w)` and `imageUrl(id)` live here |
| `lib/prefs.js`   | `usePref(key, fallback, {valid, scope})`, `pref`, `setPref`, `loadPrefs`, `flushPrefs`                | a remembered setting                              |
| `lib/hooks.js`   | `useAnswer`, `useDebounced`, `useOutOfView`, `useProgressive`, `useTheme`, `applyRememberedTheme`     | shared hooks. `useAnswer(ask, deps, {delay, onError, initial})` holds the newest answer of a request and drops stale ones; `useProgressive` grows a long grid |
| `lib/gridnav.js` | `tileInRow(tiles, from, dir)`                                                                         | arrow-key movement across a tile grid             |
| `lib/keys.js`    | `useKeys(handler, {modal, typing, active, onUp})`, `isTyping(event)`                                  | the one place keys are handled. Each part that answers keys is a layer; the newest (drawn later, or set active again) hears first; `handler(event, key)` returns true when it took the key; a modal layer ends the search. Nothing else adds a `keydown` listener. sprite-workbench keeps a copy (`static/keys.js`, compared by `tests/ui/test_copies.py`) and both share one stack |
| `lib/gridcursor.js` | `useGridCursor({count, active, batches, onEscape, onKey})`                                         | the keyboard cursor over a tile grid (gallery, library); pair it with `KeyHints` |
| `lib/route.js`   | `parseRoute`, `formatRoute`, `useHashParam`, `setHashParams`, `dropHashParam`, `hashParams`           | everything that reads or writes the url hash      |
| `lib/download.js`| `saveBlob(blob, filename)`, `copyText(text)`                                                          | saving a file; the clipboard (true when copied)   |
| `lib/format.js`  | `folderName`, `plural`, `clamp`, `pad`                                                                | path tails, "3 prompts", clamping, "01"           |

## 7. What is still not unified

Each row is a hand-rolled copy of something above. Convert one as a drive-by whenever a
change touches it.

| copy                                                     | where                                              | becomes                          |
| -------------------------------------------------------- | -------------------------------------------------- | -------------------------------- |
| handoff row's star                                       | `shared/handoff.js`                                | `StarButton` (read-only)         |
| compare's own star `icon-btn`                            | `stages/gallery_compare.js`                        | a `StarButton` variant that sits in a row, not over a picture |
| the picker's tab strip (a `Segmented`)                   | `shared/picker.js`                                 | `Tabs` (it needs a node label for the count first) |
| sprite-workbench's own `Lightbox`                         | `libs/sprite-workbench/.../static/components.js`   | `shared/lightbox.js` (it shows a frame, not a render, so it needs a frame mode first) |

sprite-workbench's general controls are a copy of `ui/components.js` (`static/controls.js`, imports
repointed; `tests/ui/test_copies.py` keeps them the same), re-exported from its `components.js`. Its
own pieces are one **`Slider`** (`layout` `knob`, `option` or `row`, for the three rows a range sits
in), `ValueChip`, `HeightBars` and `Lightbox`; `stages/edit/pills.js` `Pills` is a `Segmented` with an
optional caption row.

sprite-workbench's own **`HeightBars`** (`components.js`; `frames` as the size survey's `[{height, off}]`,
`median`, `flag`, `active`, `onPick`) draws one bar per frame against the set's median and the band a
frame may drift in, amber past it. It is the edit page's character section, and the first shared piece
of the game-asset features; the size chip is the `.size-chip` class (`warn`, `ok`, `filter`).
The normalise dialog is asset-workbench's own (`stages/build/normalise.js`, a `Dialog` of `Segmented`,
`NumberField`, `SelectBox` and `Check`), handed to the edit page as its `Normalise` prop.

sprite-workbench's frame grids (pick, animate, edit filmstrip) carry no star, sit below
asset-workbench in the layer order, and are out of scope for `ImageTile`.

## 8. Recipes

Short, copyable. Each uses only what is above.

### A grid of renders that can be starred, opened and deleted

```js
const marked = useMarked(images, setImages, api.generate.mark, useBanner());
html`<div class="gallery-grid">
  ${marked.shown.map((img) => html`<${ImageTile} key=${img.id} item=${img}
    src=${api.generate.thumbUrl(img.id, 320)}
    onStar=${() => marked.apply([img.id], { starred: !img.starred })}
    onOpen=${() => setOpen(marked.shown.indexOf(img))}
    onDelete=${() => setDeleting([img])} />`)}
</div>
${open !== null && html`<${Lightbox} items=${marked.shown.map((i) => ({ ...i, src: api.generate.imageUrl(i.id) }))}
  index=${open} onIndex=${setOpen} onClose=${() => setOpen(null)}
  onMark=${(item, change) => marked.apply([item.id], change)}
  knownTags=${[...new Set(images.flatMap(tagsOf))]} />`}
```

An action you leave out is not drawn. `selected`, `kept`, `cursor` change the look; none of
them adds behaviour.

### A list filtered by star and tags, with bulk actions

```js
html`<${Marks} marked=${marked} items=${images} onDelete=${setDeleting} />`   // FilterBar + BulkBar
```

Render `marked.shown` (not `images`); the filter has already been applied.

### A modal

```js
html`<${Dialog} label="export 3 images" wide locked=${busy} onClose=${onClose}>
  <${DialogHeader} title="export" disabled=${busy} onClose=${onClose} />
  <div class="dialog-body">…</div>
  <div class="dialog-footer">
    <button class="btn tonal" onClick=${onClose}>cancel</button>
    <button class="btn filled" onClick=${go}>export</button></div>
</${Dialog}>`
```

`label` is its accessible name, which tests find it by. A second `Dialog` opened from the
first (a picker) closes first on Escape; render it as a sibling, not a child, so its scrim
is not inside the box. Use `ConfirmDialog` for a yes or no.

### A choice between views, and a setting

```js
html`<${Segmented} label="layout" value=${layout} onChange=${setLayout} options=${[["grid", "grid"], ["list", "list"]]} />
<${Switch} label="remove numbers" checked=${strip} onChange=${(e) => setStrip(e.currentTarget.checked)} />`
```

`Segmented` hands `onChange` the value itself; `Switch`, `Select` and the text controls
hand it an event whose `currentTarget.value` or `.checked` you read.

### A request from a button

```js
const { busy, problem, run } = useAction({ inline: true });   // inline: the error is `problem`, not a banner
const save = () => run(() => api.thing.save(body), { say: "saved", onDone: (answer) => onSaved(answer) });
```

`run` ignores a second press while one runs, keeps `busy` for the button or a `Dialog`'s `locked`,
and resolves to true or false; it never rejects. A cancelled job says nothing.

### A long-running request

```js
const track = useProgress();
track("rendering", null, { stage: "generate", render: { kind: "retry", body } })
  .then(() => onChanged && onChanged())
  .catch((e) => e.cancelled || showBanner(e, true));
const { job, queued, cancel, renders } = useJob("generate");   // what it is doing, and how to stop it
```

`track(label, run, opts)` gives `run` the job's id, which the server files its state under;
`opts.stage` says which stage owns it. A render passes `opts.render` (`{kind, body}`, the body
of `POST /generate/{kind}`) and no `run`: it is put in the project's render line (`POST /renders`)
and the promise settles when it ends there, however long it waited and whatever reloads happened. Never write a spinner and a poll loop in a stage.

## Keeping this page true

- A change that adds, renames or removes an export in `ui/` or `shared/` edits this page
  in the same commit.
- A new component goes in the section for its layer, with its "instead of" column
  filled: the point of the page is to name the thing it replaces.
- When a hand-rolled copy in section 7 is converted, delete its row.
