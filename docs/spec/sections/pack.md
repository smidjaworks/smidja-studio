# Pack (the sheet step)

## Purpose
The **sheet** step: `pack-sprites`' knobs in a settings card (one width, 440px, so the preview's
views never move it; one column under 1000px), the sheet drawn in a preview card beside it, and
the saved sheet's named animations made in the same card (see [animate](animate.md)). Both cards
are one fixed height, the window's below the page head and never under 480px (TODO canvas
2026-11-20, S2), so no knob, view or sheet shape changes a card's height or scrolls the page: the
settings scroll inside their card with **save sheet** at its foot, the sheet view fits the sheet
whole inside its checker (a 1-column strip as an 8-column one, never larger than its own size or
its snapped zoom), and the data and animations views scroll inside the preview card. Stacked under
1000px, each card takes its own height again and the sheet is at most 70% of the window tall. The layout is recomputed as the knobs turn; Save runs the real writer, so
the sheet and atlas are exactly what the command writes, plus the engine files when an engine is
ticked. Pack reads the set's current version (see [build](build.md), *Versions*) and writes
`sheets/<sheet>.png` and `.json`: the set's own name, or a sheet named apart. It is the *sheet*
place of the rail; its step's id stays `pack`.

## What the person sees
- **Sheets as tabs** over the set bar (`stages/build/sheet_tabs.tsx`, `SheetTabs`; editor tabs canvas
  2026-12-22, Q4 B, in place of the build places rethink canvas's select): a `TabStrip` of the sheets
  open, each its set's first frame, its name, *N sets · N sprites* (or *not packed yet*), the shown
  one pressed (the open sheet, else the open set's own). A tab opens its sheet (a set's own not
  packed yet opens its set); × closes a tab, the next one opening, and closing the last leaves no
  set open, as edit's does ([build](build.md)). The open sheet always has a tab, and the tabs are the
  game's (`frames.open_sheets`). *open a sheet ▾* lists the game's sheets with no tab (`GET
  /build/sheets`: its frame count, or *not packed yet*, the sets on it), *+ new sheet from <set>…*,
  a `NameDialog` (*sheet name*, `<set>-sheet` to start) that starts a sheet packed from the open
  set (`POST /build/sheets/new`; a name another sheet has, or has but for case, is `sheet.exists`; one another set has, whose own sheet it would be, is `sheet.set_exists`), and *all sheets, in assets →*. Choosing one opens it (`POST /build/sheets/open`): the set it is
  packed from opens, and pack and its animations work on that sheet (`Workbench.use_sheet`). A
  sheet named apart keeps its set in `sheets/sheets.json`; opening a set from elsewhere opens it
  on its own sheet again, as does a set made, or opened because the open one was removed.
- **Settings card**: layout (`grid` or `packed`) with columns / rows / cell for a grid or max width
  for packed. *cell* is a `Select` of the sizes the frames suggest (sheet grid canvas, G1): the
  frames' own (the largest canvas, what an empty knob packs to), square, a power of two each way,
  and a fifth more room rounded up to 8, each once; *a size of mine…* opens a *size* field (`WxH`),
  and a typed cell off the list opens with it. The packer refuses a cell a frame does not fit, and
  centres each frame in its cell; padding, margin, background; power-of-two and square (packed only); *trim*
  (crop transparent borders before packing).
- **Pixel snap** (*snap to the art's grid*): pixel size (a number or `auto`), a shared palette of
  at most N colours, and *keep size* (scale the clean pixels back up). A before/after preview of
  one frame (`snap-preview`) shows the new pixels as squares; the palette is drawn as swatches.
- **Exports**: Godot `.tres` (a SpriteFrames of AtlasTexture regions, one entry per animation),
  Aseprite `.aseprite.json` (one frame tag per animation, each played frame named by its place,
  `"0"`, `"1"`, ..., as Aseprite's `{frame}` item filename and Phaser's `createFromAseprite` want), Unity `.png.meta`, each beside the
  sheet; the button reads `save sheet + N exports`. A sheet with no animations yet exports the
  whole sheet as one, named after the set, at 12 fps.
- **Animations line**: the saved sheet's animation names (`animations: idle, run`), with *edit →*
  (or *make one →*) opening the animations view. Before the first save it says to save first.
- **Frame data**: write each frame's pivot, boxes and points (the anchors saved in edit) into the
  atlas under `data`. A pivot is written for every frame. It cannot share a save with pixel snap
  (snap resizes the frames the anchors sit on) or with other sets on the sheet (their frames are
  named as the open set's are); the server refuses either combination.
- **Sets on this sheet** (canvas C2, a character atlas), the settings card's first part: the open
  set's row, then each set that joined it, a row each with its tint, frame count, the name of the
  animation it brings (its set's when empty; the open set's row has one once another set joins)
  and × to take it off. *+ add* (`MenuButton`) lists the project's other sets with frames
  (`GET /pack/sets`, through the host's `Layers`, the same one compose's layers use). The rows are
  a `ReorderList`: with two or more, each drags by its grip (alt+↑/↓ on a focused row), the open
  set's row too, and the sheet packs their frames in the rows' order (knob `sets: [{set,
  animation}]` in order, `own_at` the open set's place among them, 0 first and the default, and
  `own_animation`; past the last is `pack.own_at_outside`). A set is added last; one taken off
  before the open set moves it up. The preview tints each set's frames (`pack-region`, by place: `--id-0`,
  `--id-3`, `--id-2`, …). On save, a set the sheet has no animation for (none by its name; for the
  open set, none playing only its frames) gets one playing its frames in order at 12 fps, looping;
  the line under the exports says which (`saving adds run, hop`). The atlas keeps where each
  set's frames sit, in the sheet's order (`sets: [{set, animation, first, count, folder, own}]`,
  `own` the open set's; a sheet saved before it could move marks none and has it first,
  `pack.marked`), which brings the rows back (`/pack/sets` answers `own_at` and the others as `joined`)
  when the page opens, and lets a later save move an animation with its set: a set's n-th frame
  stays its n-th while it has that many, so a retimed run keeps its timing when a set before it
  goes. Joined sets are the sheet's, not the remembered knobs'.
- **One picture on the sheet** (sheet canvas M3): *+ add* lists the frame sets, then *a
  picture…*, which opens the shared `PicturePicker` (renders, library, a file from disk) in a
  dialog, *a picture on the sheet* (D18: two panes, 1120, titled *add a picture to the sheet*, the
  commit *add the picture*; see [pickers](pickers.md)). A picture file dropped on the sets list (`useFileDrop`; the list
  is outlined while a file is over it) does the same. Either way the picture is sent to
  `POST /pack/pictures/{name}` and **copied into the project**, as a PNG under
  `<output>/pack/<sheet>-pictures/<name>.png` (the name from the file's, letters, digits, space,
  `_ . -`, up to 48; the same bytes kept twice are one file, another picture of that name gets
  `-2`, `-3`). It becomes a row like a set's: its thumbnail, `name.png`, *a picture*, count 1, the
  animation it brings (named after the picture when empty) and ×; it drags like the others. On the
  wire it is `{picture: name, animation}` among `sets`, a member `picture:<name>`, and the atlas's
  span for it carries `picture`. A picture already on the sheet is not added twice. Refusals:
  `pack.no_picture_store`, `pack.picture_too_large` (32 MB), `pack.picture_unusable`,
  `pack.picture_too_wide` (4096 px), `pack.no_such_picture`.
- **Cells moved** (sheet canvas F2a): in the *sheet* view the cells over the preview (a grid's
  cells, a packed sheet's boxes) take the pointer: one dragged onto another is put **before** it
  (onto a set's dashed end cell, last), alt+←/→ on a focused cell moves it a place, and the line
  under the preview says what is held and where it lands. A cell moves only within its own set.
  The files keep their names: the order is the knob `frame_order` (`{set or picture:name: [file
  names]}`, files missing from it follow in their own order; `pack.order_malformed`), and the
  atlas's span keeps it as `order` (a sheet of one set gets a `sets` span only then). While an
  order is on, a line reads *the pictures are in another order than their files* with **back to
  file order**. On save, every saved animation's frames (`frames` and `knobs.frames`) follow
  their files by name, so `walk` still plays the same pictures wherever they sit; runs and parts
  are positions in the animation and need no change.
- **Frames taken off**: a cell's × (shown on hover or focus) or *delete* on a focused cell takes
  that frame off the sheet; the file stays in its set. The knob `left_out` (`{set: [file names]}`,
  `pack.left_out_malformed`) leaves them out of the layout, and the atlas's span keeps them as
  `left_out` (a sheet of one set gets a `sets` span then too), so the sheet opens again without
  them (`GET /build/pack/sets` answers `own_left_out` and each joined row's `left_out`). A set's
  last frame on the sheet has no ×; every frame of a set left out is `pack.all_left_out`. An
  animation that played a frame taken off loses it on save, as with a frame gone from its set.
  **bring back n frames** beside the order line puts every one back.
- **Preview card** with three views: *sheet* (the composed sheet, shown at most 1280 wide and fitted
  inside the card, `fittedWidth` with `.pack-view`'s `--pack-fit-h`,
  with an occupancy bar and `% used`; a grid sheet has its cells drawn over it, dashed and numbered
  from 1, `pack-grid`, the numbers left off past 16 columns), *animations* second (the saved
  sheet's animations, see [animate](animate.md), the sheet's real playing), and *data* (headed by
  the atlas check, `AtlasCheck`: "6 of 6 frames found in the atlas, in packing order", how many
  were trimmed and put back at their offsets, or how many boxes lie outside the sheet and whether
  the frames are out of order; then per frame, where it sits on the sheet and its pivot, boxes and
  points, offering to turn frame data on). There was a fourth, *play*, the unsaved sheet played
  through its atlas; it went on 2026-11-18 (TODO), as the animations view plays the sheet and its
  check is the data view's line.
- With frame data on, the atlas also carries `drift`: frames whose character height is off the
  set's median, which game export uses to hold a sheet back.

## State
Nothing is kept until Save. The server loads sources once per trim / snap setting and caches them
(only the latest two snapped sets are kept), so turning a layout knob afterwards is pure geometry.
The cache is keyed on each frame's path, size and time, so a frame written over under its name (a
joined set edited in its own tab) is loaded again.
Knobs are remembered between visits (the old `animation`, `fps` and `loop` knobs are dropped).
Save refuses an existing sheet or export file unless overwrite is on, copies the finished sheet
and its manifest into the library when the host names one, and records it (`SaveFlow.pack`).
Packed again, the sheet replaces its own earlier library copy (picture, atlas and engine files);
a copy is the workbench's own when its atlas's `source.dir` is a folder this set packs (the set,
its picks or its cutouts). A file of the same name packed from anything else is never written
over: the save stays in the project and says so.
Packing again over a sheet **keeps its animations**, less the frames it no longer has (one left
with none goes); the answer's `changed` names them and the banner asks to check them.
**After a save** the toast says what was written, the server's `note` when no library copy was
made, and how many catalog slots built from this set had no sheet and now show this one
(`slots_filled`; `BuildFlow._record`). It stays 15 s and holds one way on: *assign to catalog…*
(the set bar's own *this set ▾* action, so whatever takes that row away takes this too), or
*make an animation →* (the animations view) when the save filled the slots already or the
catalog is not offered. A save that cost animations frames stays as an error, with no action. A flip
(see [animate](animate.md)) is packed without its copies and made again after, from its source.
`?stage=animate` (and every old "open animate" link) opens this step on its animations view.

## Routes
`libs/sprite-workbench/.../web/routes/pack.py` (under `/build`): `pack/layout`, `pack/preview`,
`pack/snap-preview`, `pack/save`, `pack/sets` (the sets on the saved sheet and those that may
join; `own_order` and each joined row's `order` bring a frame order back), `pack/pictures/{name}`
(POST an image body: kept for the sheet, answers `{picture, width, height}`; GET: the kept PNG).
`pack/save` also takes the page's `revision` and `sheet` (the open sheet's name), and is refused
as `conflict.stale` when another set or sheet is open by then.
Bodies are the knobs, as `KnobBody`; layout, preview and save take the host's `Layers`.

## Code map
- `static/stages/build/pack/` (`pack.tsx`: `PackStage`, the page: what is open, the save), `pack_model.ts`
  (`DEFAULTS`, `payload`, `joinedBody`, `cellSizes`, `gridCells`: no state), `pack_state.ts`
  (`usePackLayout`, the knobs and what they lay out; `useSavedAnimations`), `pack_sets.ts`
  (`useSheetSets`, the sets joining), `pack_sets_card.tsx` (`SetsCard`), `pack_settings.tsx`
  (`AtlasSettings`, `SnapSettings`, `ExportSettings`, `AnimationsLine`), `pack_preview.tsx`
  (`PreviewCard`: sheet, animations, data), `pack_check.tsx` (`AtlasCheck`), `pack_data.tsx`,
  `pack_picture.tsx` (`SheetPictureDialog`, `keepFile`), `pack_cells.tsx` (`usePackCells`, the
  cells moved)), `stages/build/animate/animate.tsx` (`SheetAnimations`, the animations view); `stage_hooks.ts`
  (`useKnobs`)
- `libs/sprite-workbench/src/sprite_workbench/pack.py` (`PackStage`, `pack_settings`, `spans`,
  `keep_picture`, `picture_file`, `ordered`, `carried_animations` with `_moves`,
  `set_animations_for`, `sheet_sets`, `marked`, `own_span`), `chain.py` (the `pictures` folder it hands `PackStage`), `anchors.py`;
  `static/ui/reorder.tsx` (`ReorderList`, the rows' drag)
- `tools/sprite-packer` is the packer, pixel snap, atlas, `animations.py` and engine writers;
  `write_sheet(paths=…)` packs files from several folders
- Game export (many sheets at once, from the catalog): `static/stages/catalog/game_export.tsx`,
  `features/catalog/exports/game.py`; see [catalog](catalog.md). It passes one animation to
  `PackStage.save(animations=...)`: the one the slot names, or every frame at the slot's fps when it
  names none.
- Tests: `libs/sprite-workbench/tests/test_pack.py`; `tests/e2e/frames/{test_pack_exports,
  test_pack_pixel_snap,test_pack_atlas_check,test_sheet_order,test_sheet_picture,test_sheet_cell_order}.py`;
  `tests/export/test_game_export.py`.

## Decisions and open
- 2026-11-03, sheet canvas (https://claude.ai/artifact/3PjAwHLG25CyARCxCUSrWx): O1 built, the sets
  drag into another order by a grip, the open set's included (the board drags a joined set above
  it); P2's `Transport` is the play view's control. Then M3 (one picture on the sheet, from the
  menu or a drop; copied into the project so a later save finds it; the canvas's drag picture for
  a file over the list was left out, the OS draws it) and F2a (cells dragged before one another;
  the order kept by file name, never by renaming the files; within a set only) built. See
  `docs/design/decisions.md`.
- 2026-11-02, sheet grid + section loops canvas (https://claude.ai/artifact/4pNxDTSCjZM4gXMEUR5n9z): G1 built (the cell sizes the frames
  suggest, the grid always drawn on a grid sheet). G2 (width and height fields, a bottom anchor,
  drawn-pixel boxes) and G3 (drag cell 1's corner) were not picked.
- 2026-10-30, generate + compose ideas canvas (https://claude.ai/artifact/RDb7iQSugTfJyhZZPWK6D7), C2 built: the sheet stays the open
  set's (`sheets/<set>.png`); other sets join it. Compose plays a joined set's animation from that
  set's folder (`played`, its anchors too), and game export packs a slot whose sheet animation
  is a joined set's from that set (one playing several sets' frames is held back, *plays frames of
  several sets*). Left out from the board: *one cell size: largest / each its own* (the packed
  layout is that), and *normalise…* heights across sets. Naming the sheet apart from its set came later, with the
  sheet opener (build places rethink, 2026-11-17).
- 2026-10-23, canvas *pack · animate · compose* (0B + B1 + D + E + F picked): pack and animate
  are one sheet page; an animation lives in its sheet's atlas, never apart from it.
- Game-asset board 2 (anchors, game export) is built; board 1 (character size) too.
- Boards 3 (palette, style, pixel art) and 4 (tiles, scene, expressions, 9-slice) are designed and
  unbuilt; see [catalog](catalog.md).
- 2026-10-26, UI consistency canvas (https://claude.ai/artifact/CuWEhZbkfKfDPbBHTzbjJc), board 3
  (I2, S2, N2, L2): before there is a sheet the preview is an `EmptySlot` (*the sheet shows here*,
  the grid icon) at the checker's size.
