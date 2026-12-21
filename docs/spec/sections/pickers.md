# Pickers (choose existing pictures)

## Purpose
Every place a person picks a picture the workbench already holds (a render, a library file, a frame
set, or a file from disk) is one component, `PickerBody` (`shared/picker.tsx`). Before it there were six
hand-built pickers with four tile markups, three thumbnail sizes and three kinds of search.

## Where a picture is chosen
| place                                          | file                                                        | what it does                                                 | picks   | from                                                                 |
| ---------------------------------------------- | ----------------------------------------------------------- | ------------------------------------------------------------ | ------- | -------------------------------------------------------------------- |
| describe an image, refine's "picture to match" | `shared/picturepicker.tsx` (`PicturePicker`)                | choose, then use; keeps the six used last                    | one     | renders, assets, disk                                                |
| generate: source image, prompt's start picture | `shared/imagepicker.tsx` (`ImagePicker`)                    | a click picks and closes                                     | one     | renders, assets, disk (palette: renders)                             |
| prompts: clip sources                          | `shared/sourcespicker.tsx` (`SourcesPicker`)                | clicks numbered in order, shift-click a range; clips refused | several | renders, assets, disk                                                |
| compose: assets tab of the source drawer       | `stages/build/compose_gallery.tsx` (`ComposeGallery`)       | numbered in pick order; inline                               | several | renders, assets                                                      |
| catalog: portrait, references, item sources    | `stages/catalog/link_field.tsx` (`LinkDialog`)              | choose, then "use"; returns a pointer, not an image          | one     | assets, frame sets                                                   |
| catalog: a character's references              | `stages/catalog/references_dialog.tsx` (`ReferencesDialog`) | side list of places, picked under the picture; shift-click   | several | its board, its references, renders, assets, frame sets, boards, disk |
| catalog: assign a sheet to a slot              | `shared/assign_dialog.tsx` (`PickerBody inline`)            | picks a library sheet, then its animation; inline            | one     | assets (sheets)                                                      |
| board: what is kept, added to it               | `panels/board/shelf.tsx` (`ShelfPictures`)                  | a shelf: a click adds, a drag places, it stays open          | one     | assets, renders, disk; its animations tab: assets                    |
| levels: a prop or a background layer added     | `panels/level/shelf.tsx` (`ShelfPictures`)                  | a shelf: a click adds, a drag places, it stays open          | one     | assets, renders, disk                                                |
| levels: another picture for a prop or a layer  | `panels/level/picture.tsx` (`PicturePicker`)                | choose, then use                                             | one     | renders, assets, disk                                                |
| levels: the picture to split                   | `panels/level/split.tsx` (`PicturePicker`)                  | choose, then use                                             | one     | renders, assets, disk                                                |
| sheet: a picture on the sheet                  | `stages/build/pack/pack_picture.tsx` (`PicturePicker`)      | choose, then use; one cell, an animation of one frame        | one     | renders, assets, disk                                                |
| match size: the reference                      | `shared/match_size_side.tsx` (`PickOneDialog`)              | a click picks and closes                                     | one     | assets                                                               |

**A dialog fills a field, a shelf fills a canvas.** Where a picture goes into one place (a portrait, a
source, another picture for a prop) it is chosen in a dialog, or inline in the step it belongs to.
Where things are put on a canvas (the board, a level) they come from the shelf beside it
(`Shelf`, `shared/shelf.tsx`; *The shelf*, below).

The assets place's own selection is not a picker (it selects to act on, with `ImageTile` cards).

## The shelf
`Shelf` (`shared/shelf.tsx`) is a docked `Drawer`, 384 px wide, at the right of the canvas: its title,
its `Tabs` (none for one tab), the open tab's things scrolling, and a foot that says what a click and a
drag do, with *from disk…* where a file can be added. It has no commit button: a click adds, and it
stays open until × (or the button that opened it) closes it. The second click of a double-click adds
nothing more. Enter and space on a tile are the tile's; the canvas's keys work otherwise.

- **Pictures** (`ShelfPictures`): the same `PickerBody` in a narrow shape (`shelf` with `inline`): the
  search and filter as everywhere, the places one switch (*all*, *assets*, *renders*), three tiles to a
  row. *All* is the assets under *kept in assets*, then the renders by run. `noteOf` adds a word
  under a tile (*on this board*), `onHold` makes it draggable.
- **Sounds** (`ShelfSounds`, `shared/shelf_sounds.tsx`): the kept tracks as rows, each its name, *sung* or
  *instrumental* (by its lyrics), a `TrackLine` to hear it by, and *add*. A search, and a switch *all*,
  *sung*, *instrumental*, *starred* with counts.
- **Dragging** (`shared/shelf_drag.ts`): a tile or a row carries which thing it is (`holds`); the canvas
  takes it (`carriesHeld`, `heldIn`) where it is let go.

## What the person sees
Every picker in a dialog is the one shape, the two panes (D18, approved 2026-12-19); the same grid
inline (**C**) in compose's drawer and the assign dialog.
- **Tabs** for where the pictures are (the shared `Tabs`, with counts): renders, assets, frame sets,
  only the ones the picker offers; from disk is a button, not a tab. It opens on the first with something
  in it unless the person chose. The references dialog has them as a side list instead (`side`).
- **Filters**: the shared `FilterBar` (search, all / starred, tags) on every tab, and `ScopeBar` (pipeline,
  run) on renders; its pipeline is the assets' `PipelinePick` (see [assets](assets.md)). Renders sit under their run, newest first; the library can lead with its starred
  (`starredFirst`); frame sets sit under their project.
- **Tile**: `ImageTile pick` (`.ptile`): a square picture, a caption (seed, label, or the frame set's
  name), a star, a number when several are chosen in order, a full-size button. A refused picture is
  greyed and says "not a picture". Click chooses, double click or Enter uses (pickers that choose first),
  space enlarges (`Lightbox`).
- **Show…** (`ShowMenu place="pickers"`, assets canvas 7A) beside the size: which parts a tile says
  (the first is the caption, the rest its small line; *kept and star* draws the star), remembered for
  every picker (`show.tiles.pickers`), defaults in settings › tiles and viewer (title, kind, and the star). The enlarge
  view is the one viewer with the pickers' sections (`place="pickers"`).
- **Size**: S / M / L (`TileSize`), remembered per place (`picker` for dialogs, `picker.inline` for compose's
  drawer, `assign` for the assign dialog). At S a
  tile is its picture alone.
- **Pane**: `PickDetail`, reading the picture, prompt and seed of the one pointed at (else the last
  clicked). The pane is why a tile's caption is short. An inline picker draws it beside its grid
  unless `detail={false}`.
- **Foot** (dialogs): a `DialogFoot`. Its outcome says what is chosen (the sources picker: "3 pictures
  chosen · 1 from disk"), then cancel and the commit with its count. No key hints and no subtitle in
  the head. A one-click picker (`PickOneDialog`) has cancel only. A disk file is used once and is
  not remembered, except by generate's source image, which keeps it in the project (`generate.md`).
- **Two panes** (D18, approved 2026-12-19): every picker in a dialog (`PickerDialog`, and the dialogs
  around `PicturePicker`: the sheet, the board, the levels, refine, describe and split) is a
  `Dialog size="tool"` (1120, describe's and split's second step too) whose body is a
  `TwoPane`. The bar is two plain lines: where from (the places' tabs, renders · assets) with
  *from disk…* at its end, a button that opens the system's own file window (no disk tab, no list the
  app draws); then search · all / starred · tags, *show…* and S / M / L. The grid takes the room left
  and scrolls on its own. Image files dropped on the left pane are taken as *from disk* (Q18,
  2026-12-19): each goes to `onTake` as a paste's does, so through the same upload (`uploads.py`
  on the server); a one-picture picker takes the first. While they are dragged over, a `DropVeil`
  (*drop to add it from disk*) stands over the grid. The right column (320) is `PickDetail`: the picture chosen or pointed at and
  its prompt; before one, the empty slot says what it will show, and the commit waits. Under it
  stands `aside`: the dialog's error, or the references dialog's picked list. The references dialog's
  side list of places stands at the left of the left pane. The foot is a
  `DialogFoot`: the sheet's says "one cell on the sheet, and an animation of one frame named after it"
  and its commit is *add the picture* (title *add a picture to the sheet*).
- **Files**: `imageFilesOf`, `dragsFiles` and `useFileDrop` (`lib/hooks.ts`) and `readImageFile`
  (`picker.tsx`) read a drop or a paste for a caller that takes files outside the picker too
  (generate's source rows, the sheet's sets, the board and compose).

## Code map
- `shared/picker.tsx`: `PickerBody` (tabs, filters, groups, tiles, pane, enlarge), `PickerDialog` (the modal
  around it: `size="tool"`, the head, then the body and the caller's `DialogFoot`), `usePictures` (loads renders, library, frame sets, or takes a list the caller already holds
  as `given`), `nameOf`; `picker_parts.tsx` its tabs or side list, bars, grid and tiles; `picker_disk.tsx` reads a file
  from disk (`readImageFile`, re-exported by `picker.tsx`); `picker_model.ts` what a place holds, its groups and a
  tile's words.
- `shared/imagetile.tsx`: the `pick` shape, and `PickGrid` (`pick_tile.tsx`), the grid of pick tiles,
  which the picker's groups and any other grid of them use (the hand-off's frames, copy from a game).
  `shared/pickdetail.tsx`: `PickDetail`, `usePointed`.
- An item is its record plus `from` (render, library, frameset) and `key` (`sources.ts` `keyOf`): a render's
  id and a library entry's id can be the same string. `thumbRef(item)` makes the `Thumb` item.
- A picker only says what it wants (`places`, `multi`, `chosen`, `refuse`, `keep`, `onClick`, `onUse`);
  the caller holds the choice.

## Decisions
- One body for dialogs and inline: the filmstrip and compose gained search, the tabs and enlarge.
- Generate's filmstrip no longer draws the picker inline (2026-10-23): its button opened the same
  dialog, so the inline grid was a second copy. Compose's source drawer and the catalog's assign dialog are the inline places left.
- The pane's height is fixed in a dialog (`.pkr-main`), or the dialog re-centres under the pointer as the
  pane changes.
- 2026-11-01: in a dialog only the grid scrolls. The dialog's height stays fixed (`.dialog.tool`), and
  the left pane is a column the picker and its main row fill; `.pkr-scroll` takes the height left (no
  `max-height` of its own). It was two scrollbars, the body's and the grid's. Inline pickers
  (`.pkr.inline`) keep their 300px box.
- 2026-12-20: the old dialog shape went (review S-A6): `PickerDialog` was `large wide` with a subtitle
  hint in its head, a hand foot with key hints, and its own three columns (`.pkr-cols`) for the
  references dialog; the sources picker, the one-click pickers, the link dialog and the references
  dialog now have the two panes too, so a "choose pictures" dialog looks the same wherever it opens.
  The "from disk" tab went with it: from disk is the button, a drop or a paste everywhere.
- 2026-11-01: the references dialog offers pictures only (`isPicture`), like every other picker that
  wants pictures: `usePictures` loads every render, so a picker's `keep` must leave out clips and tracks
  itself. A pick tile is square whatever it holds: `.ptile-pick` hides its overflow and a track's
  waveform (`.thumb-wave`) is laid over it, so it can never stretch a tile.
- Tabs are the shared `Tabs` (`role=tab`, arrow keys move); they were a `Segmented` until `Tabs` took a
  node label for the count (2026-10-23).
- 2026-10-26, UI consistency canvas (https://claude.ai/artifact/CuWEhZbkfKfDPbBHTzbjJc), board 3
  (I2, S2, N2, L2): an empty tab is an inline `EmptyState` with the image icon, and the grid waits
  with *reading the pictures…*.

- 2026-11-14: the board plays a library animation or sheet in a picture ([board](board.md)), so
  its dialog had to offer animation files, which `PicturePicker` leaves out (an animation is not
  one picture to describe or load into a workflow). `PicturePicker` took a `moving` prop that
  widens its `keep` to them, rather than the board getting a picker of its own: the same tabs,
  tiles and pane, and a sheet was offered already. Every other caller is as it was.
- 2026-11-14: the board's *sound…* picks a track kept in assets. `PicturePicker` took a `tracks`
  prop for it (only the assets tab, `keep` only audio, no recents, no disk), again rather than a
  second picker: a track's tile is its waveform already, and the pane and search are the same.

- 2026-12-21, board dialogs canvas (https://claude.ai/artifact/9H3sokdNautRSsWnoQQgTA), B: the board's
  picture, sound and character dialogs and the level's picture dialog and character drawer became
  one shelf. A dialog covered the canvas it was filling and closed after each thing; the shelf
  stays open beside it. `PicturePicker` lost `moving` and `tracks`, which only the board used.
  The assets and the renders are one list on the shelf alone; the other pickers keep their tabs,
  since what they are for (a run's render, a kept picture) is part of the choice there.

## Open
- Not eyeballed on real data beyond the test fixtures.
- Keyboard grid movement (`lib/gridcursor.ts`) is not wired in; Tab moves between tiles.
