# Component catalogue

Every reusable piece of asset-workbench's UI in one place: what it is, where it lives,
what it takes, and what it replaces. [`ui-components.md`](ui-components.md) says *how*
a shared component is built and when to add one; [`../design/components.md`](../design/components.md)
catalogues the CSS classes. This page answers the question to ask **before writing
markup**: does one of these already do it?

Paths are under `apps/asset-workbench/src/asset_workbench/ui/static/` (`ui/`, `shared/`,
`lib/`, `state/`). The layer order is vendor → lib → ui → state → shared → stages and
panels → `app.js`; a module imports only from layers to its left
(`tests/ui/test_ui_layers.py`).

How to read the tables: **props** lists the ones a caller normally passes, not every
optional one. **Instead of** names the hand-rolled version a reviewer should send back.

## 1. General controls (`ui/`)

Know nothing about renders, prompts or projects. Any page may use them.

| component    | file                | props                                                                                | use for                                                 | instead of                      |
| ------------ | ------------------- | ------------------------------------------------------------------------------------ | ------------------------------------------------------- | ------------------------------- |
| `SelectBox`  | `ui/components.js`  | `label`, `value`, `options`, `onChange`, `searchable`, `variant` (`"chip"`), `disabled` | one value from a list (searches itself past 8 options)  | `<select>`, popover buttons     |
| `Select`     | `ui/components.js`  | `SelectBox` props plus a visible caption (`title`)                                   | the same, inside a `.knob` row with its label           | a hand-made label + `SelectBox` |
| `ComboBox`   | `ui/components.js`  | `label`, `value`, `options`, `onInput`, `placeholder`                                | free text with suggestions                              | `<input list>` + `<datalist>`   |
| `Combo`      | `ui/components.js`  | `ComboBox` props plus `title`                                                        | captioned `ComboBox`                                    |                                 |
| `MenuButton` | `ui/components.js`  | `label`, `items`, `onPick`, `disabled`, `className`                                  | a button that opens a list of actions                   | an ad-hoc dropdown of buttons   |
| `NumberField`| `ui/components.js`  | `label`, `value`, `onChange`, `min`, `max`, `step`, `stepper`                        | a number (`stepper=${false}` for ids)                   | `<input type="number">`         |
| `TextField`  | `ui/components.js`  | `label`, `value`, `placeholder`, `onInput`                                           | a short line of text                                    | a bare styled `<input>`         |
| `Switch`     | `ui/components.js`  | `label`, `checked`, `onChange`                                                       | on / off                                                | `<input type="checkbox">`       |
| `BannerProvider`, `useBanner()` | `ui/banner.js` | `useBanner()` returns the function that shows a message (`(error, isError)`) | telling the user anything                               | `alert()`, local message lines  |
| icons        | `ui/icons.js`       | `size`; `IconStar` and `IconPin` also `filled`                                       | any icon                                                | inline `<svg>`, icon fonts      |

`ui/components.js` also exports `TARGET_MODELS` (the model choices a prompt targets).

**Icons available:** Gear, Plus, X, Check, ArrowRight, ArrowUp, Trash, Folder, Refine, Clock,
Pencil, Copy, Activity, Alert, Image, Text, Film, Audio, Comfy, ChevronDown, Minus, Expand,
Refresh, Dice, Star, Pin, Bookmark, Checklist, Library. A missing icon is added to
`ui/icons.js` as a Lucide path, not drawn inline.

### Patterns still written by hand

No component yet; copy an existing one exactly (see `ui-components.md`): segmented choice
(`.fseg`), filter chip (`.fchip`), dialog (`.dialog-scrim`). They are the first candidates
for extraction.

## 2. Images, marks and selection (`shared/`)

The group the "same thing five times" problem is in. Starring, tagging, filtering and
bulk actions are **one system**: `useMarked` holds the list's state, the pieces below draw it.

| component / hook      | file                | props                                                                                                            | use for                                                                                | instead of                          |
| --------------------- | ------------------- | ---------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------- | ----------------------------------- |
| `useMarked`           | `shared/marks.js`   | `(list, setList, markFn, showBanner)` → `{filter, shown, selected, toggleSelected, selectMany, deselect, bulk, apply}` | star, tag, filter and select state for any list of renders or library entries. `apply(ids, {starred, add_tags, remove_tags})` | a page's own selection and tag code |
| `StarButton`          | `shared/marks.js`   | `on`, `onClick`, `size`                                                                                          | the star toggle on a tile or toolbar                                                   | a local star `icon-btn`, `.pk-star` |
| `TagChips`            | `shared/marks.js`   | `tags`                                                                                                           | tags shown under a tile                                                                |                                     |
| `TagEditor`           | `shared/marks.js`   | `tags`, `suggestions`, `onAdd`, `onRemove`, `inputRef`                                                           | adding and removing tags on one item                                                   |                                     |
| `FilterBar`           | `shared/marks.js`   | `items`, `filter`, `onChange`, `shown`, `searchable`                                                             | starred-only, tag chips and text search over a list                                    | a picker's own filter chips         |
| `NoMatch`             | `shared/marks.js`   | `filter`, `total`, `onClear`, `narrowing`                                                                        | the empty state when a filter hides everything                                         |                                     |
| `BulkBar`             | `shared/marks.js`   | `count`, `tags`, `allStarred`, `onStar`, `onTag`, `onUntag`, `onClear`, plus optional `onBuild`, `onExport`, `onKeep`, `onDiscard`, `onCompare`, `onDelete` | actions on the selected items; a button shows only if its handler is passed            |                                     |
| `Marks`               | `shared/marks.js`   | `marked`, `items`, optional bulk handlers, `searchable`, `bulk`                                                  | `FilterBar` + `BulkBar` wired to a `useMarked` result                                  |                                     |
| `MarksBulk`           | `shared/marks.js`   | `marked` plus bulk handlers                                                                                      | the bulk bar alone, when the filter lives elsewhere                                    |                                     |
| `SelectBox` (the tick)| `shared/marks.js`   | `on`, `onClick`                                                                                                  | a tile's selection tick. **Name collides with the dropdown**; import the dropdown as `Dropdown`. Rename to `PickTick` when touched |        |
| helpers               | `shared/marks.js`   | `tagsOf`, `tagCounts`, `NO_FILTER`, `isFiltering`, `applyFilter`, `merged`, `pickMarks`, `MAX_TAGS`              | filtering and merging server answers back into a list                                  |                                     |
| `ImageTile` *(planned)* | `shared/imagetile.js` | `item`, `src`, `caption`, `status`, `onStar`, `onOpen`, `onSelect`, `onDelete`, `onKeep`, `kept`, `selected`, `cursor` | **the** thumbnail card: gallery, library, "this run", batch dialog, pickers. Each action renders only if its handler is passed | `.gallery-tile`, `.rtile`, `.picker-tile`, `.pc` markup copied per view |
| `Lightbox`            | `shared/lightbox.js`| `items`, `index`, `onIndex`, `onClose`, `onMark` (adds star, tags, keys `s` and `t`), `onKeep`, `kept`, `onUse`, `onMore`, `onDelete`, `historyOf`, `knownTags`, `useLabel`, `heading` | any image viewed large. **Pass `onMark` wherever the items are renders**; without it there is no star | a second viewer |
| `RenderLightbox`      | `shared/lightbox.js`| `ids`, `id`, `onClose`                                                                                           | a lightbox that loads renders by id                                                    |                                     |
| `MediaBadge`          | `shared/pipeline_kind.js` | `item`                                                                                                     | the film / audio mark on a tile whose item is not a picture                            | a local badge                       |
| `CompareView`         | `stages/gallery_compare.js` | `items`, `kept`, `onKeep`, `onStar`, `onClose`                                                           | two to four renders side by side                                                       | a lightbox per render               |
| `PickCaption`, `PickDetail`, `usePointed` | `shared/pickdetail.js` | `img`, `hint`; `usePointed(images)`                                                    | caption under a picker tile; the prompt of the picture pointed at                      |                                     |
| `History`             | `shared/history.js` | `kind`, `id`, `project`, `onOpen`, `empty`                                                                       | the lineage of an item                                                                 |                                     |
| `Avatar`              | `shared/catalog_status.js` | `name`, `size`, `src`, `starred`                                                                          | a round portrait or initials, with a mini star                                         |                                     |

### Pickers (choose existing pictures)

| component        | file                       | props                                  | use for                                                         |
| ---------------- | -------------------------- | -------------------------------------- | --------------------------------------------------------------- |
| `PicturePicker`  | `shared/picturepicker.js`  | `picked`, `onPick`, `onUse`            | any picture of the project or library, filterable               |
| `ImagePicker`    | `shared/imagepicker.js`    | `images`, `title`, `current`, `onPick`, `onClose` | one image from a given list, as a dialog                  |
| `SourcesPicker`  | `shared/sourcespicker.js`  | `images`, `initial`, `onUse`, `onClose`| several images, in order                                        |
| `LinkField`      | `stages/catalog/link_field.js` | `label`, `value`, `onChange`, `portrait`, `subject` | a catalog entry's linked picture                    |

Known overlap: `PicturePicker`, `SourcesPicker` and `LinkField` each carry their own filter
bar and tile. They are the next consumers of `FilterBar` and `ImageTile`.

## 3. Scope, jobs and progress

| component / hook                    | file                  | props                                                      | use for                                                              |
| ----------------------------------- | --------------------- | ---------------------------------------------------------- | -------------------------------------------------------------------- |
| `ScopeBar`                          | `shared/gallery_scope.js` | `images`, `kept`, `scope`, `onChange`, `showKept`, `busy` | run, pipeline and kept filters; helpers `applyScope`, `sortImages`, `groupByRun`, `groupByPrompt`, `runLabel` |
| `RenderJob`                         | `shared/jobpanel.js`  | `job`, `prompts`, `onStop`                                 | a render in flight, tile per image                                   |
| `RenderResult`                      | `shared/jobpanel.js`  | `images`, `prompts`, `failed`, `stopped`, `onOpen`, `onRetry` | what a render left behind                                         |
| `PromptsJob`, `PromptsOutcome`      | `shared/jobpanel.js`  | `job`, `count`, `onStop`; `incomplete`, `received`, `wanted`, `onKeep`, `onRetry` | prompt writing in flight and its outcome       |
| `useRowRender`, `RowRender`, `RowTakes`, `StaleNote` | `shared/row_render.js` | `useRowRender({rows, apply, onChanged})`; `rr`, `at` | rendering one prompt's images from its row                    |
| `useProgress()`, `useJob(stage)`, `useLiveJob()`, `useJobs()`, `useIsLive()`, `useViewer(fn)`, `ProgressProvider` | `state/progress.js` | | any request that takes a while; never a local spinner and poll loop |
| `useWaitingRenders`                 | `state/waiting.js`    | `(projectKey, {onSettled, onFailed})`                      | renders queued behind the current one                                |
| `RefineProvider`, `useRefineLoops()`| `state/refine.js`     |                                                            | the refine loop's state, kept on the server                          |
| `RenderBar`                         | `stages/generate_bar.js` | `prompts`, `per`, `seconds`, `blocker`, `rendering`, `waiting`, `unit`, `each`, `onRender` | the render button with its estimate |

## 4. Dialogs and panels

| component           | file                          | props                                                  | use for                                       |
| ------------------- | ----------------------------- | ------------------------------------------------------ | --------------------------------------------- |
| `ConfirmDialog`     | `shared/confirm.js`           | `title`, `body`, `action`, `onConfirm`, `onClose`      | any "are you sure"                            |
| `ExportDialog`      | `shared/exportdialog.js`      | `count`, `onClose`, `onZip`, `onFolder`, `onBuild`, `onContact` | exporting a selection                |
| `BuildSheet`        | `shared/handoff.js`           | `images`, `onClose`, `onBuilt`                         | handing renders to the build stages           |
| `PromptsPane`, `StylesPane` | `shared/prompt_panes.js` | see file                                                | the saved prompts and styles lists            |
| `DescribePipelineSelect`, `useDescribePipelines` | `shared/describe_pick.js` | `pick`, `disabled` | choosing which pipeline describes a picture   |
| `KindTag`, `PipelineIcon`, `makesLine`, `becauseLine`, `kindOf`, `mediaOf`, `isPicture` | `shared/pipeline_kind.js` | `type`, `size`, `title` | what kind a pipeline is (image, video, audio, text) |
| `StatusTag`, `DirectionSquares`, `Ring`, `STATUSES`, `PRIORITIES` | `shared/catalog_status.js` | | catalog status, coverage and progress marks |
| `BatchView`         | `panels/batchview.js`         | `event`, `onClose`                                     | a past batch's pictures                       |
| `DescribeDialog`    | `stages/describe_dialog.js`   | `onInsert`, `onClose`, `initial`                       | describing a picture into a prompt            |
| `RefinePanel`, `RefineOnRow` | `stages/refine_panel.js` | `row`, `slot`, `rules`, `onUse`, `onSave`, `onClose` | the refine loop on one row                    |

Dialogs without a shared component (about a dozen `.dialog-scrim` users) are listed in
`ui-components.md`, "What is not a component yet".

## 5. Plumbing (`lib/`)

Not components, but every page uses them; do not re-implement.

| module           | exports                                                                                               | use for                                           |
| ---------------- | ----------------------------------------------------------------------------------------------------- | ------------------------------------------------- |
| `lib/html.js`    | `html`                                                                                                | the one template tag (htm bound to Preact's `h`)  |
| `lib/api.js`     | `getJson`, `postJson`, and one object per area: `projects`, `prompts`, `refine`, `generate`, `gallery`, `library`, `lineage`, `promptLibrary`, `describe`, `preferences`, `settings`, `build`, `catalog` | every server call. Urls such as `generate.thumbUrl(id, w)` and `imageUrl(id)` live here |
| `lib/prefs.js`   | `usePref(key, fallback, {valid, scope})`, `pref`, `setPref`, `loadPrefs`, `flushPrefs`                | a remembered setting                              |
| `lib/hooks.js`   | `useDebounced`, `useOutOfView`, `useProgressive`, `useTheme`, `applyRememberedTheme`                  | shared hooks (`useProgressive` grows a long grid) |
| `lib/gridnav.js` | `tileInRow(tiles, from, dir)`                                                                         | arrow-key movement across a tile grid             |
| `lib/route.js`   | `parseRoute`, `formatRoute`, `useHashParam`, `setHashParams`, `dropHashParam`, `hashParams`           | everything that reads or writes the url hash      |
| `lib/download.js`| `saveBlob(blob, filename)`                                                                            | saving a file from the browser                    |

## 6. Known duplicates to retire

Each row is a hand-rolled copy of something above. Converting one is a drive-by fix
whenever a change touches it (and the planned `ImageTile` change converts the first five).

| copy                                                     | where                                   | becomes                         |
| -------------------------------------------------------- | --------------------------------------- | ------------------------------- |
| gallery tile                                             | `stages/gallery.js:411`                 | `ImageTile`                     |
| library tile                                             | `panels/library.js:285`                 | `ImageTile`                     |
| "this run" tile, two copies (no star)                    | `shared/jobpanel.js:116`, `:185`        | `ImageTile` with `onStar`       |
| batch dialog tile                                        | `panels/batchview.js:41`                | `ImageTile`                     |
| picker tile with display-only star                       | `shared/picturepicker.js:61`            | `ImageTile`, `StarButton`       |
| catalog card with display-only star and own "starred only" chip | `stages/catalog/link_field.js:33,122` | `StarButton`, `FilterBar`  |
| handoff row's star                                       | `shared/handoff.js:201`                 | `StarButton` (read-only)        |
| `Media` (img, video, audio) in two files                 | `shared/lightbox.js`, `stages/gallery_compare.js:36` | one shared `Media` |
| compare's own star `icon-btn`                            | `stages/gallery_compare.js:57`          | `StarButton`                    |
| generated view lightbox without `onMark`                 | `stages/generate.js:486`, `shared/lightbox.js:189` | `Lightbox onMark=…`  |
| native checkbox                                          | `stages/describe_dialog.js`, `stages/own_prompts.js` | `Switch`           |
| thumb-only spots (activity, refine rounds, row takes, build summary, history) | various     | a small shared `Thumb`, later   |

## 7. sprite-workbench

`libs/sprite-workbench/.../ui/static/` keeps its own smaller set (`components.js`:
`Switch`, `Slider`, `Select`, `NumberField`, `TextField`, `Check`, a simple `Lightbox`;
`chrome.js`: `StageHead`; `gridnav.js`; stage tiles in `pick`, `animate`, `edit/filmstrip`).
It sits below asset-workbench in the layer order and shares only what the import map
(`index.html`, checked by `tests/ui/test_importmap.py`) maps across. Frame grids have no
star, since frames carry none, and are out of scope for `ImageTile`.

## Keeping this page true

- A change that adds, renames or removes an export in `ui/` or `shared/` edits this page
  in the same commit.
- A new component goes in the section whose layer it lives in, with its "instead of"
  column filled: the point of the page is to name the thing it replaces.
- `*(planned)*` rows are removed or made real by the change that builds them.
