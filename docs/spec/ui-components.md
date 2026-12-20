# Reusable UI components

When to reach for a shared component, what contract a general one keeps, and how to
add or change one. [`preact-conventions.md`](preact-conventions.md) says how a module is
written and [`preact-structure.md`](preact-structure.md) where it lives; this says how
the pieces many pages share are used and built. The catalogue of every class and its
look is [`../design/components.md`](../design/components.md).

The rules are drawn from asset-workbench's `src/asset_workbench/ui/static/`, which has
the most shared widgets. The build steps' pages, which came from sprite-workbench, now live there
too and import the same controls (see [The build pages](#the-build-pages)).

[`component-catalog.md`](component-catalog.md) lists every reusable component with its
props, what it replaces and the known hand-rolled copies still to retire. Look there first.

## Two kinds of shared component

| kind        | lives in  | knows about                      | examples                                                      |
| ----------- | --------- | -------------------------------- | ------------------------------------------------------------- |
| **general** | `ui/`     | nothing but values and callbacks | `SelectBox`, `ComboBox`, `NumberField`, `Switch`, icons       |
| **shared**  | `shared/` | renders, prompts, images, jobs   | `Lightbox`, `ScopeBar`, `Marks`, `RenderJob`, `PicturePicker` |

A general component could be dropped into any page of any tool unchanged. It takes
values and callbacks, imports nothing from `lib/api.ts`, `state/` or `shared/`, and
never names a render, a prompt or a project in its markup. `tests/ui/test_ui_layers.py`
fails when a `ui/` module imports upward.

A shared component is domain-aware and used by two or more stages or panels. It is
built from general components, never beside them: the gallery's run picker is a
`SelectBox` with run options, not a list of its own.

## Use what exists

Before writing markup for a control, take it from this table. A hand-rolled
version of something listed here is a bug, however small: it misses the keyboard,
the theme, the clipping fix and the tests the shared one already has.

| the page needs                                               | use                                                                            | not                                                   |
| ------------------------------------------------------------ | ------------------------------------------------------------------------------ | ----------------------------------------------------- |
| one value from a list                                        | `Select` (with its label) / `SelectBox`                                        | `<select>`, a button with a popover                   |
| a button that is only an icon                                | `IconButton` (`label` is its tooltip too; `look` for another part's look)      | a `<button>` holding only an `<Icon…/>`, any class    |
| one value from a long list (runs, sets, files)               | `SelectBox` (searches by itself past 8)                                        | a scrolling `<div>` of buttons                        |
| a list choice dressed as a filter chip                       | `SelectBox variant="chip"`                                                     | a `.fchip` that opens a popover                       |
| several values from a list (a filter's pipelines)            | `SelectBox multiple` (with `variant="chip"` in a filter bar)                   | a `Chip` per value, which runs off the bar            |
| a value a picture says best (a set's version)                | `SelectBox` with a `thumb` on each option (`VersionSelect`)                    | cards or a `Segmented` per value                      |
| free text with suggestions                                   | `Combo` / `ComboBox`                                                           | `<input list>` with a `<datalist>`                    |
| a number                                                     | `NumberField` (`stepper={false}` for ids)                                      | `<input type="number">`                               |
| a short line of text                                         | `TextField`                                                                    | a bare `<input>` styled in place                      |
| a name renamed where it stands (a title, a tag)              | `InlineName` (`ui/inline_name.tsx`)                                            | a button swapped for a `TextField` by hand            |
| lines of text (a prompt, an instruction, a note)             | `TextArea` (`ui/fields.tsx`)                                                   | a bare `<textarea>`, a `label.field` per form         |
| on / off                                                     | `Switch`                                                                       | `<input type="checkbox">`                             |
| tick rows in a list                                          | `Check`                                                                        | a bare checkbox                                       |
| files chosen from disk (*choose files…*)                     | `useFileInput` (`ui/file_input.tsx`)                                           | a hidden `<input type="file">` and its ref            |
| a folder or a file on disk, by its path                      | `FolderField` (`shared/folder_browser.tsx`): typed, or the system's own window | a folder list drawn in the page                       |
| a modal                                                      | `Dialog` (`ui/dialog.tsx`); `ConfirmDialog` for a question                     | a `.dialog-scrim` and an Escape listener              |
| a dialog's foot: the outcome, cancel, the commit             | `DialogFoot` (`ui/dialog_foot.tsx`)                                            | a `.dialog-footer` by hand, key hints in it           |
| a form in a dialog, one decision a row                       | `FormRows` of `FormRow` (`ui/form_rows.tsx`)                                   | knobs stacked in a `.form-col`                        |
| a tool's or a picker's body: looked at left, decisions right | `TwoPane` (`ui/two_pane.tsx`)                                                  | a flex row with inline widths in a body               |
| a side panel beside the page                                 | `Drawer` (`ui/drawer.tsx`)                                                     | an `aside` with its own Escape listener               |
| keys a view answers                                          | `useKeys` (`lib/keys.ts`)                                                      | a `window`/`document` `keydown` listener              |
| a picture, clip or track at size                             | `Media` (`shared/media.tsx`)                                                   | a local `<img>` / `<video>` switch                    |
| play / pause, a seek bar, a speed in a player                | `PlayButton`, `SeekSlider`, `SpeedChoice` (`shared/play_controls.tsx`)         | a `.track-btn` by hand, a `role=slider` of its own    |
| how loud a player plays                                      | `VolumeControl` (`ui/volume.tsx`)                                              | a mute button alone, a range beside a mute of its own |
| a render or library picture as a card                        | `ImageTile` (`shared/imagetile.tsx`)                                           | `.gallery-tile` / `.rtile` markup per view            |
| two to four views of the same thing                          | `Segmented`                                                                    | a hand-written `.fseg`, tabs, radio inputs            |
| the parts of a dialog, each its own panel                    | `Tabs` (`ui/tabs.tsx`)                                                         | a `.fseg`, a row of `.btn`s                           |
| the keyboard shortcuts of a grid or view (never in a dialog) | `KeyHints` (`ui/key_hints.tsx`), with `useGridCursor` for the cursor           | a hand-written `.key-hints` div                       |
| a way into the ctrl+K palette from a bar                     | `CommandSearch` (`ui/command_search.tsx`)                                      | a field that searches on its own                      |
| a place's count and selection at the window's foot           | `usePlaceStatus` (`lib/place_status.ts`)                                       | a footer of the place's own                           |
| what is watched, at the window's foot                        | an entry in `app/status_bar_items.ts` (`StatusBar`)                            | a title-bar mark per service                          |
| the desktop window's minimise, maximise, close               | `WindowControls` (`ui/window_controls.tsx`)                                    | a post to `chrome.webview` by hand                    |
| a filter that is on or off                                   | `Chip` with `on` (`ui/chip.tsx`), a row of them `ChipGroup`                    | a checkbox, a hand-written `.fchip`                   |
| an icon                                                      | an export of `ui/icons.tsx`, sized `xs`–`xl`                                   | an inline `<svg>`, a glyph (▾ ⋯ ✕), a font            |
| telling the user anything                                    | `useBanner()`                                                                  | `alert()`, a stage-local message line                 |
| removing a thing                                             | `ItemMenu`'s last line; `RemoveSelected` in a bar                              | a trash icon on a tile, "delete"                      |
| a request that takes a while                                 | `useProgress()` / `useJob(stage)`                                              | a stage-local spinner and poll loop                   |
| what kind a pipeline is (image, video, audio, text)          | `KindTag` / `PipelineIcon` / `makesLine` (`shared/pipeline_kind.tsx`)          | a grey badge with the word, a local icon map          |
| an image looked at large                                     | `Lightbox` / `RenderLightbox`                                                  | a second viewer                                       |
| two to four renders weighed against each other               | `CompareView` (`shared/compare_view.tsx`)                                      | a lightbox per render, a page's own columns           |
| a prompt's images rendered from its row                      | `useRowRender` with `RowRender`                                                | a render button wired to `api.generate`               |
| star, tags, a filter bar and bulk marks                      | `Marks` with `useMarked`                                                       | a page's own selection and tag code                   |

Patterns without a component yet are written the same way everywhere. Copy an
existing one rather than inventing a variant:

- (none at the moment; the filter chip became `Chip` / `ChipGroup`.)

## The contract a general component keeps

### Props

- **One props object, destructured in the signature**, like every component.
- **Drop-in for the element it replaces.** A control calls `onChange` (a choice) or
  `onInput` (typing) with `{ currentTarget: { value }, target: { value } }`, so a
  stage reads `e.currentTarget.value` whether it is native or not, and switching
  between them changes one line. Values are strings, as a DOM element's are. The
  caller converts: `Number(e.currentTarget.value)`. A choice of several, which no
  element's value can hold, is the one exception: `SelectBox multiple` calls
  `onPick(values)` with the array instead of `onChange`.
- **`label` is the accessible name.** It becomes the control's `aria-label`, and it
  is the name tests find it by. Every instance has one, even when a caption beside
  it says the same.
- **A bare control and a captioned one.** A control used both inline in a knob row
  and inside a form that lays out its own labels comes as a pair: `SelectBox`
  (bare) and `Select` (a `.knob` with its `.knob-label`), likewise `ComboBox` and
  `Combo`. The captioned one only wraps the bare one, and passes every prop through.
- **Optional props never change what the old call sites see.** `searchable`,
  `variant`, `placeholder`, `className`, `disabled` all default to how the control
  behaved before they existed.
- **Variants are a prop, not a new component.** One look that differs (the chip
  trigger) is `variant="chip"`. A second component is warranted only when the
  behaviour differs (`ComboBox` accepts a value off the list, `SelectBox` does not).

### Options

A list control takes `options` in any of three spellings, normalised once inside:

```js
["qwen", "h3"]                                   // value is the label
[["all", "all projects"], ["p1", "p1"]]          // [value, label, description]
[{ value: "", label: "any run", detail: "40 images", search: "2026-10-12" }]
```

`desc` is a short mono note on the right; `detail` is a second line under the label;
`search` is extra words the search field matches that are not shown. Callers build
option arrays in render: they are cheap, and the component keeps no copy of them.

### Look

- **Tokens only.** Colours, radii and shadows come from the custom properties in
  `style.css`, so both themes work without a second rule. A raw hex in a component's
  CSS is a bug.
- **A component owns its class prefix** (`.dd-*` for the dropdowns, `.num-*` for the
  number field). Callers never restyle those globally.
- **A caller sizes it through `className` or its own wrapper**, scoped to that place, for its
  width only: `.lib-pick .dd { min-width: 10em; }`. Its height is one of the two control heights,
  `size="sm"` or the md default (`--control-sm`, `--control-md`), never a height of the place's own.
- CSS sits in `style.css` under the section banner of the module it belongs to.

### Keyboard and focus

Every control works without a pointer, the way its native counterpart does:

| key                          | a list control                                                          |
| ---------------------------- | ----------------------------------------------------------------------- |
| ↓ / ↑                        | open the list; then move the highlight, wrapping at the ends            |
| Home / End                   | first / last row (when the list has no search field)                    |
| Enter (Space without search) | pick the highlighted row and close                                      |
| Escape                       | close, keep the value, focus back on the trigger                        |
| Tab, or a click elsewhere    | close, keep the value                                                   |
| a letter, list closed        | jump to the next row starting with it, or open the search with it typed |

- The pointer and the keyboard share one highlight (`.dd-hi`), and the highlighted
  row is scrolled into view.
- Rows are picked on `mousedown` with `preventDefault()`, so focus does not leave
  the control before the pick lands.
- The list closes on `focusout` from the whole control (checked against
  `relatedTarget`), not on the trigger's `blur`, because focus moves into the search
  field and the list's scrollbar.

### Popovers and placement

A list, menu or tooltip that floats over the page:

- is `position: fixed` and placed from its trigger's `getBoundingClientRect()`
  (`useAnchoredList` in `ui/anchored_list.tsx`), so a parent with `overflow: auto`, like
  a dialog body, cannot clip it;
- opens under the trigger, or over it when there is more room above, and is capped
  to the room on that side (at most 320px) so it scrolls rather than leaving the
  window;
- is kept 8px inside the window's edges, horizontally as well;
- is placed again on `resize` and on any `scroll` (capture phase), so it follows a
  dialog that scrolls under it;
- is measured in `useLayoutEffect` and drawn transparent until placed, so it never
  flashes in the wrong spot, and tests never find it there;
- sits at `z-index: 1300`, above dialogs and the lightbox.

`position: absolute` under the trigger is not enough anywhere a scrolling container
might hold the control. The next popover reuses `useAnchoredList` rather than
repeating its arithmetic.

Help floats one way: a setting's ? (`HelpTip`) and a choice's hover card (`HoverTip`) draw the
same popover, `HelpPop` in `ui/help_tip.tsx`, never a tooltip look of their own. `HoverTip`
wraps one control (its wrapper is `display: contents`, so a row or grid keeps its layout) and:

- opens after 400 ms of hover, or at once on a keyboard focus (`:focus-visible`); a click's
  focus opens nothing, so choosing never leaves a card over the panel;
- stays open while the pointer crosses the gap into the card (200 ms), so its guide link can
  be pressed, and takes no focus: Tab from the control reaches the link;
- closes on the pointer leaving both, a press on the control, Escape (stopped there) or the
  focus leaving;
- leaves the control no `title`: the card is its words. A control that is off and has a card
  is `aria-disabled` rather than `disabled`, or it could not be hovered or focused to say why
  (`Segmented`'s `wrap` does this); its handler does nothing while off.

### Roles

Tests find controls by role and name, so the roles are part of the API:

| control            | roles                                                                                                                                           |
| ------------------ | ----------------------------------------------------------------------------------------------------------------------------------------------- |
| `SelectBox`        | trigger `button[role=combobox]` with `aria-expanded`, `aria-controls`; `listbox`, `option` with `aria-selected`                                 |
| `ComboBox`         | the `input[role=combobox]`; the same list; Enter in it presses a dialog's yes while the list is closed                                          |
| `QueryInput`       | the `input[role=combobox]`; its chips are `button`s named `remove {term}`; suggestions are `option`s                                            |
| the open list      | a `listbox` carrying the id its box or field's `aria-controls` names                                                                            |
| the lit row        | an `option` with an `id`, named by its box or field's `aria-activedescendant` while the list is open                                            |
| its search field   | a text input labelled `search {label}`                                                                                                          |
| `MenuButton`       | a `button`, `aria-haspopup=menu`, `aria-expanded`; open, its `menu` takes the focus and names the lit row (`aria-activedescendant`); `menuitem` |
| `ContextMenu`      | a focused `menu` with `aria-activedescendant`; `menuitem` (`menuitemcheckbox`); closed, the focus goes back                                     |
| `Tabs`             | `tablist`, `tab` with `aria-selected`; given `panel`, `aria-controls` and a `tabpanel` named by its tab                                         |
| `TabStrip`         | a `toolbar` with an `aria-label`; a tab a `button` with `aria-pressed`, × a `button` named `close {name}`                                       |
| a toggle button    | `aria-pressed`                                                                                                                                  |
| a dialog           | `role=dialog` with an `aria-label`                                                                                                              |
| a hover card       | `role=tooltip` (`HoverTip`), named in its control's `aria-describedby` while it shows                                                           |
| a group of toggles | `role=group` with an `aria-label`                                                                                                               |
| `CouldNotLoad`     | `role=alert` holding its title and why, with a `button` *try again*; `EmptyState needs` is a `note`                                             |
| `ChipGroup` of one | `radiogroup` of `radio` chips (`aria-checked`): one tab stop (the chosen chip, else the first); ←→↑↓ Home End move and choose                   |
| `NumberField`      | `aria-invalid` while out of range, with `aria-describedby` naming the line that says why                                                        |
| a dialog's close   | a `button` named by `DialogHeader`'s `closeTitle` (*close* unless closing does more)                                                            |
| `DataTable`        | a `table` with an `aria-label`; a sortable heading a `button` in a `th` with `aria-sort`; cursor `aria-current`                                 |
| a selected row     | said by its `check` box (a plain table's row is never `aria-selected`)                                                                          |
| `DetailsPane`      | an `aside` with an `aria-label`; its fold a `button` with `aria-expanded`                                                                       |
| `StatusBar`        | a `footer` named *status bar*; an item a `button`, with `aria-expanded` while it opens a panel                                                  |
| `CommandSearch`    | a `button` named *search or run a command*, `aria-haspopup=dialog`; its `kbd` hidden                                                            |
| `WindowControls`   | `role=group` named *window*; `button`s *minimise*, *maximise* or *restore*, *close*                                                             |

### Tables and the details pane

`DataTable` (`ui/data_table.tsx`) and `DetailsPane` (`ui/details_pane.tsx`) are general: they
know rows and slots, never assets. What they leave to the place is part of their contract.

- **A table's columns are data** (`{id, label, cell(row)}`), and so are its groups (`{key, head,
  rows}`): the place draws a group's head (a run's title and *keep these N*) and a cell's
  content; the table draws the `table`, its headings, the heading rows and the rows.
- **The sort is the caller's state.** A sortable heading calls `onSort(id)`; `lib/table_sort.ts`
  says what a click makes of the sort (`nextSort`: by it, then turned around), the heading's
  `aria-sort`, and the rows in that order (`sortedRows`: values of none last, ties in their
  order). A place may map a heading to a sort of its own (the assets' *made* is the server's
  newest and oldest).
- **One selection model with the tiles.** A row carries `data-at`, its place in the order the
  cursor walks, so the grid's `useGridCursor` (on the table's `boxRef`) moves along the rows as
  along tiles, and a click goes to `onRowClick`, where the place picks with `useRangePick` as a
  tile's click does. The table holds no selection of its own: `isSelected` and `cursor` are read.
  A click on a control in a row (a star, a menu, the check) is that control's alone.
- **The pane stands beside the list, never over it**; the place lays them out side by side. It
  takes slots (`pictures`, `title`, `hint`, `facts`, `marks`, `tags`, `actions`, `note`) and
  draws nothing of its own but its head and fold. Its key is declared in the place's keymap
  scope (`...PANE_ACTIONS`), whose handler calls the toggle `useDetailsPane(key)` answers.

## Escape and layers

Several things close on Escape and can be open at once: a dropdown inside the refine
panel, over the gallery, with the lightbox opened from the panel. One press closes
one layer, the innermost.

- **A control's own popover** handles Escape on its element, calls
  `stopPropagation()` and `preventDefault()`, and the layers under it never see the
  key.
- **Remove** (canvas 2026-10-23, 4A) is said "remove…" everywhere and always asks with
  `RemoveDialog` (canvas 2026-10-24, 1A; a question of the one set, 2026-12-19): 440 wide,
  "remove <name>?", a *Goes with it* table when anything else goes, what stays, *cannot be undone*
  once in the foot (`DialogFoot`), and a filled red button naming what goes ("remove Moss Imp",
  "remove “anim”"; "remove <kind>" where there is no one name) that Enter presses and Esc refuses.
  No key hints. `ConfirmDialog` is for every other question, never a remove. A × on a
  chip (a collection, a saved search) asks the same. On a thing it is the last, red line of its ⋯ `ItemMenu`; `OpenIn` only opens.
  A selection bar ends with a red "remove N…". A drawer or viewer has red-text "remove…" at the
  start of its foot. It is never a trash icon on a tile and never in another menu.
- **A dialog's size** is one of the one set's four (approved 2026-12-19, "Dialogs, one set"), by
  its job: `question` (440: a yes or no, a name), `rows` (680: a form of `FormRows`), `chooser`
  (880: a picker of words, a list or a table beside a little) and `tool` (1120: `TwoPane`, a
  picture or a grid to look at beside the decisions). Question and rows are as tall as they need, up
  to min(760px, 90vh), the body scrolling past it; chooser and tool keep that one height on every
  tab and step. A chooser or a tool whose body is a grid of pictures or clips is also `wide`
  (min(1600px, 94vw)). `page` is settings' alone (96% of the window's width, at most 1440px, 92% of
  its height). No dialog sets its
  own width or height (`tests/ui/test_design_system.py` lists the few that do: the palette, review,
  compare). Every foot is `DialogFoot`.
- **Enter** in a dialog presses the filled button in its foot, its yes, once (`Dialog` does it
  for all of them): not while the focus is on a button, a link, a select or in a textarea, not
  when a field already took the key (it calls `preventDefault`: a path that browses, a
  suggestion picked), and not while the yes is disabled. A dialog's own `onKey` is asked first.
- **A dialog** is a `Dialog` (`ui/dialog.tsx`), which owns Escape. Dialogs register in the
  order they open and only the innermost answers, so a picker opened from a dialog closes
  first. The lightbox (`.lbx-scrim`) handles Escape itself and is left to close before any
  dialog; `Dialog` checks for it.
- **A dialog busy with a job** is `locked`: neither Escape, a click on the scrim nor its header's
  × closes it (`DialogHeader` reads `locked` from the `Dialog` round it), and a `DialogFoot` that is
  `busy` locks it too (`useDialogLock`); its stop button says how to end it.
- **A question** (`ConfirmDialog`, `RemoveDialog`) focuses its yes as it opens (`useYesFocus`), so
  Enter is the focused button's own or `Dialog`'s; it has no key handler of its own. Like every
  dialog it is a modal key layer, so the page's own keys never see a key while it is open.

## Names

- **An export is named for what it is.** A second meaning gets its own name. The tile's
  selection tick is `PickTick` (`shared/marks.tsx`), so `SelectBox` means only the dropdown; the filter's
  empty result is `FilterNoMatch` (`shared/filter_bar.tsx`), so `NoMatch` means only `ui/empty.tsx`'s.
  Some modules still import it as `SelectBox as Dropdown`; that alias is harmless but
  needs no comment now.
- Hooks a component needs and nothing else uses stay private in its module. What
  several list controls share (`useAnchoredList`, `useScrollToHighlight`, `Options`,
  `normalize`, the `changed` event) is exported from `ui/anchored_list.tsx` for its
  siblings; a page outside `ui/` takes only `useAnchoredList` from it (and `Options` with
  `optionId`, for a combobox that keeps the focus and names its lit row, as the guide's search).

## Adding a general component

Add one when a **second** page needs the same control, not before. The first page
keeps its own until then; when the second arrives, the change that adds the component moves the first page onto it.

1. **Check it is general**: describable without the words render, prompt, image,
   project or job. If not, it is a shared component and goes in `shared/`.
2. **Put it in its own `ui/<name>.tsx`**, named for what it exports, or beside its
   family (`ui/select.tsx`, `ui/menus.tsx`, `ui/fields.tsx`) while that stays under the
   300 lines `preact-structure.md` asks for.
3. **Keep the contract above**: the props shape, the change event, `label`, tokens
   only, the keyboard, the roles, fixed popovers.
4. **Convert every hand-rolled copy in the same change.** Search for the native
   element or the class pattern it replaces (`grep -rn "<select"`), and leave none
   behind unless the reason is written next to it.
5. **Catalogue it** in `docs/design/components.md`: class, props, states, where it is used.
6. **Test it** (below).

## Changing a general component

It is used everywhere, so a change ripples further than it looks.

- New behaviour comes in behind an optional prop or a threshold (the search field
  appears past 8 options), so call sites that did not ask for it look the same.
- Never change the change-event shape, a role or `label`'s meaning. Those are what
  stages and tests depend on.
- Run the **whole** e2e suite, not the stage you had in mind.
- Update the row in `docs/design/components.md` in the same commit.

## Tests

- **The hard cases for the general controls live in `tests/e2e/core/test_controls.py`**:
  a long list that must stay in the window and scroll, a list inside a scrolling
  dialog, Escape and outside clicks. A new general control adds its cases there.
- **Pages test through roles and names**:
  `page.get_by_role("combobox", name="run").click()`, then
  `page.get_by_role("option", name="5×").click()`. Never select by `.dd-*` class
  except to measure the list's box, and never `select_option`, since the control is
  not a `<select>`.
- A page test ends with `assert page.problems == []` (or
  `problems_beyond_no_project(page)` from `tests/conftest.py` before a project is
  open), so a console error the control raised fails the test that caused it.
- A layout claim ("the list is not clipped") is checked with `elementFromPoint` at
  the element's middle, not with `to_be_visible`, which passes for a clipped element.

## The build pages

The build steps' pages (pick, edit, pack, animate, compose, under `stages/build/`) came from
sprite-workbench and import the shared controls like every other place; the pieces only those pages
use are one file each (`zoom_box.tsx`, `height_bars.tsx`, `frame_lightbox.tsx`; `Slider` moved to `ui/slider.tsx`).
A prop a build page grows for its host (`marks`, `only`, `Toolbar` on pick) follows the same rule as
an optional prop here: the page looks the same when it is not passed.

## What is not a component yet

The extracted ones (`Dialog`, `Segmented`, `Check`, `ImageTile`, `Media`, `Tabs`, `TabStrip`) are in
[`component-catalog.md`](component-catalog.md). What is still written by hand is listed there, in
*What is still not unified*; each extraction converts every copy, as in
[Adding a general component](#adding-a-general-component).
