# Levels (the place)

## Purpose
Every area of the catalog drawn as a level of the game: its parallax layers (the area's
backgrounds), the sprites placed in it (each a slot of the catalog, never a copy) and its markers.
It is where boards 10 (worlds) and 6 (into the game) of the feature ideas meet: tiles, play mode, a
memory budget and the Godot export are built on this page, step by step (see *Decisions and open*).

A level is a catalog **area** ("a level, a biome or a screen"). The word *scene* stays with the
catalog's Scene (sprites + sound cues, a sword swing); a level is never called a scene in the page.

## What the person sees
- A **place** on the rail (*levels*, `panels/places.ts`, route `#/levels`), under the catalog. The list
  (`panels/level/levels.tsx`) is a card per area, its drawn layers stacked as the picture, its size and
  screens, chips for its layer count, missing layers and who stands in it. Its ⋯ menu has *open* and
  *remove…*, which asks with the dialog the catalog's area form asks with (`shared/catalog_removal.tsx`,
  counted by `GET /catalog/removal`: the level, its backgrounds, placed sprites, props, markers and
  tile layers go; the story steps that happen there are left without a place; the library's pictures
  and a scene already exported to Godot stay) and removes the catalog area (`/catalog/areas/remove`). `+ level` opens a `rows`
  `Dialog` (a row each: name, kind, layer preset, width, height, tile; the foot says *an area of the
  catalog, drawn as a level*) that makes the area, applies the preset (one
  background per layer, status missing) and saves its level; the editor opens on it.
- The **editor** (`panels/level/editor.tsx`, `?level=<area id>`): a head (back to *levels*, the name,
  size, screens, tile, *saved* / *saving…* / *not saved*, a `Segmented` *edit* / *▶ play* / *budget*, and
  *export…* (*export to Tiled…* once the level has a game, naming its engine), which reads
  *live · Tiled* (a tonal button) in green while the live link is on, amber when its last write failed), then three
  columns.
  - Left: **the list** (`panels/level/list.tsx`), a `Segmented` of three views with their counts, a
    bare `TextField` *find* (only rows whose name has it, every group open), a tree of foldable groups
    in draw order, front first, and a foot.
    - *layers*: **in front** (layers drawn over the characters), a dashed **play plane** row (how
      many things and markers; it opens *things*), **tiles**, **behind**, and **tilesets, not drawn**
      (folded at first). A row: a drag handle, a thumbnail, an eye (hides it in the page only), its
      name, its scroll (or *no picture*, amber; a tile layer: *empty*, *solid*, *one way*, *none*).
    - *things*: **props in front** (when there are any), **characters** (sprites of one slot fold into
      one row, *slime ×3*, opened by a click or by selecting one of them), **props**.
    - *markers*: every marker, its x, y.
    - Layers in their group, tile layers and props are dragged by the handle to restack: a layer's
      depth is rewritten (its background's), a tile layer or prop moves in the level's list. Sprites
      are restacked with `[` `]` or the menu.
    - The foot: a `MenuButton` *+ add* (the add menu below, at the camera's centre near the ground)
      and, in *layers*, *⋯* with *split a picture into layers…* (the split dialog, below).
    - An empty view says to right-click the level.
  - **Right-click** (`panels/level/menus.tsx`, the shared `ContextMenu`; canvas 2026-10-25). On the level
    itself, *add here · x, y*: *prop…*, *character or NPC…*, *background layer…*, *marker*, *tile
    layer*, then *move the camera here*. A prop is placed with its bottom middle on the point, a
    character on its pivot, a marker on the point. On a sprite, a prop or a marker (on the level or
    its row): *duplicate* (ctrl+d, a tile to the right), *bring forward* (`]`), *send back* (`[`),
    *flip* (`h`); a prop also *in front of the characters*, *solid: stood on*, *replace the picture…*;
    then *remove from the level* (del). On a layer row: *show* / *hide*, *move in front of / behind
    the play plane* (its type becomes overlay, or parallax), *replace the picture…* (or *choose…*); on
    a tile layer row, *remove the tile layer*.
  - **The shelf** (`panels/level/shelf.tsx`; board dialogs canvas 2026-12-21, B): *prop…*, *character or
    NPC…* and *background layer…* open the shared `Shelf` ([pickers](pickers.md#the-shelf)), *add to the
    level*, in the inspector's place (`.lv-body.with-shelf`), on the tab *props*, *characters* or *background
    layers*. A click adds where the menu was opened, then in the middle of the camera, each a tile
    further along while something stands there; one dragged stands where it is let go. It stays open
    until it is closed, which brings the inspector back, and is drawn in edit mode only. Each prop and
    character added is its own step back. A picture is answered as a library entry
    (`/levels/picture`; `level_puts.ts`). A prop starts at scale 1, or smaller when its picture is over
    twice `actor_h` tall (so a 1024 px render is not a wall), named after the file. A background layer
    is a new parallax background of the area at the back, repeating when narrower than the level. The
    characters are every slot with a sheet (its first frame, owner, animation, direction, a status
    chip), with a search.
  - **Another picture** (`panels/level/picture.tsx`): every *replace the picture…* fills a field, so it
    is a `Dialog` with the shared `PicturePicker` (a render of the open project, the library, or disk)
    and *use it* (or a double click).
  - **ctrl+K** offers *add a prop…*, *add a character…*, *add a background layer…*, *add a marker*, *add
    a tile layer* (at the camera's centre) and *split a picture into layers…*, under *in <level>*.
  - A level with no drawn picture, no tiles and nothing placed says, in its middle, to right-click it.
  - Middle: undo and redo, `Switch`es *grid*, *snap to tiles* (x to half a tile, y to a tile), *animate*
    (every sprite plays its animation, each a little out of step), *edge check* (once there is a tile
    layer), a `Segmented` zoom (fit, 1×, 2×, 4×); while a tile layer is selected, a `Segmented` paint
    tool (brush, box, fill, erase) takes the place of snap and animate; the level
    (`panels/level/canvas.tsx`); a **camera strip** under it (the backmost picture, a cut per screen,
    the camera's frame dragged along it, arrows step a tile, shift a screen); `KeyHints` reading
    the `level` scope of the keymap (`lib/keymap.ts`: undo and redo, the paint tools b r f e by
    their ids, nudge (fixed), [ ] back and forward, h flip, ctrl+D duplicate, del remove, Escape
    (fixed); rebound in settings › keys).
  - Right: the inspector of what is selected. A **sprite**: its slot (`SelectBox`), name in the game,
    x, y, scale (`NumberField`), flip (`Switch`), a warning when the slot is not approved or has no
    sheet, *remove from the level*. A **prop**: its picture and *replace the picture…*, name in the
    game, x, y, scale, flip, *drawn* (`Segmented` behind the characters / in front), *solid: stood on*
    (`Switch`), what it becomes in Godot, *remove from the level*. A **marker**: name, x, y, remove. A
    **layer**: its picture and *replace* / *choose a picture…*, *in front of the characters*
    (`Switch`, drawn types only), scroll (blank uses
    the suggested speed), *repeat across* (the background's `tileable`), and while it repeats
    **wraps?**: the right edge beside the left, the mean ΔE down the seam (wraps under 5), and when it
    does not, *strip* (px) and *mend the seam*, which blends that strip at each edge into the
    picture's middle, keeps the result as a new library picture and links the layer to it (the old one
    stays in the library; the layer's picture changes in place). A **tile layer**: name,
    tileset (`SelectBox` of the area's tileset backgrounds; a warning when there is none, or it has
    no picture), the size of a tile in the tileset, the **palette** (the tileset cut into tiles: click
    a tile, drag for a block, the stamp; solid tiles hatched), *mark solid tiles* (a click then makes a
    tile solid or not), collision (`Segmented` solid, one way, none), how many edges don't meet,
    *remove the tile layer*. **Nothing**: the level's
    numbers (width, height, camera width and height, tile, how tall a character stands).
- On the level: layers are drawn at the level's height, each shifted for the camera by `cameraX × (1 −
  scroll)`, so a slow far layer lags; a sprite stands on its pivot at (x, y), a prop on its bottom
  middle; markers are yellow pins; the camera is an orange frame. From the back: layers behind, tile
  layers, props behind, sprites, props in front, layers in front (overlays), markers. Drag a sprite,
  a prop or a marker to move it; arrows nudge (shift a tile); Del removes; Esc deselects. A sprite
  whose slot has no sheet, or is gone, and a prop whose picture is gone, are dashed boxes.
- **Painting** (a tile layer selected): tile layers are drawn over the parallax and under the sprites,
  which go faint and stop taking the pointer. The brush prints the stamp at each cell a drag passes
  (no gaps on a quick drag), the box repeats it over the rectangle dragged, the fill repeats it over
  every joined cell that held the same tile (or was empty), up to 20 000; erase clears a cell. A
  ghost shows where the stamp lands. Alt-click picks the tile under the pointer up as the stamp; B, R,
  F, E choose the tool. A stroke is saved when let go.
- **Edge check**: where two painted neighbours meet, the pixels each has on that edge are compared:
  a step across the edge much bigger than the steps just inside either tile is a seam, outlined amber
  on the selected layer (on every layer when none is) and counted in the inspector. A tileset whose
  pixels cannot be read is painted without the check.
- **Export level** (`panels/level/export.tsx`, a form of rows, `FormRows` in a `rows` dialog, 680
  wide (approved 2026-12-19, "Dialogs, one set", L2)): its head is the plain title *export level*;
  the first row, *engine*, is chips (Godot, Tiled, JSON, from `/levels/engines.json`; the level's
  remembered one chosen), its hint what the chosen one writes; the *game folder* row across the
  dialog (`FolderField`; the level's own, else the catalog game export's; Godot's holds project.godot,
  the others take any folder), its hint the file it makes (the scene, the map, the level file) once
  planned, a refused plan under it; the **live link** row (`Switch`, off until the folder is taken); with no folder, *needs the
  game's folder*; and, folded, *what will be written* (its line the counts): a row per file (path, size, *new*, *update*, *unchanged*, *changed in Godot* / *changed
  since written*), that file first. Changed files are said so with a `Segmented` *keep Godot's* (*keep
  the game's*) / *replace* captioned *files changed since the workbench wrote them*
  (`ConflictChoice`, `shared/exportdialog.tsx`, the game export's too); the foot names what the engine needs (Godot 4.3, Tiled 1.10); *not going*
  lists what stays behind and why (`NotGoing`, `shared/not_going.tsx`; the server's few reasons, drawn in the page's words). *export N files* writes; *nothing to write* when all is unchanged.
  With the link on, every save writes the level, never over a file changed in Godot; a failed live
  write is a warning toast.
  In a game that lives in a Godot project ([ADR 0006](../../adr/0006-a-game-inside-its-godot-project.md)),
  the folder starts on the project unless the level's own is inside it. A Godot export into the
  project itself writes the level under the art folder (`<art>/levels/<slug>/`, as the Godot
  tab's sync writes it; `godot_sync.level_under`), so the two never write the same level twice.
  Two saved levels whose names give one slug (`Cave 1`, `Cave-1`) are both refused, by the plan, the
  export, the live link and the sync (`level.folder_shared`, naming both), until one is renamed.
- **Play** (`panels/level/play.tsx`, *▶ play* in the head): the stage shows only the camera's view and
  follows a character run through the level; the parallax moves as in the game. It starts on the
  *spawn* marker (else the first marker, else the left), runs with ← → or A / D, jumps with space, ↑
  or W, attacks with X (the `level.play` scope of the keymap, held by action until let go);
  Esc goes back to edit (fixed; a switch just clicked keeps the keys; a number field
  being typed in does not). Solid tiles and solid props (their picture's box) stop it, however fast it falls, one-way tiles
  only from above, the level's floor and sides hold it; its box is half a character's height wide and `actor_h` tall, feet on its point.
  Each state plays the character's slot for it, found by the slot's animation name (idle / stand,
  run / walk, jump / fall, attack / slash / swing / hit) and direction (left, else right or none,
  mirrored); a state with no slot plays idle. The right column: *as* (`SelectBox` of every owner with
  a slot that has a sheet), run (px/s), jump (tiles), *boxes*, *slow ×0.25* (each changed while playing
  leaves the character where it is), the state and position,
  and **what playing found**: a state with no slot, a slot not approved, left played mirrored, no
  standing height, how high the jump lifts. Nothing is saved; edit's tools, strip and grid are hidden.
- **Split a picture into layers** (`panels/level/split.tsx`, a `tool` `Dialog`, 1120 wide and one height): 1 of 2, a picture from the
  shared `PicturePicker` (a render of the open project, the library, or disk); 2 of 2, the workflow
  (`SelectBox` of picture workflows that take a picture, those named for layers first; a hint to import
  Qwen-Image-Layered's when there is none) and *split*, on the activity line as *splitting into
  layers*. Every picture the workflow saves comes back as a library picture; each is then sent, back
  to front, to a drawn layer of the area (its picture replaced), *a new layer* (a parallax background
  named *split layer N*) or *leave out* (where an empty one starts), and *place N layers* links them.
  It is a session dialog (`openSplit`, drawn by the shell): it does not hold the window while the
  split renders. The split takes its turn on the render line (a `split` job, `generate.md`): while
  renders wait before it the dialog says its place (*number 2 in line…*). Closed, the split goes on
  as a task (`state/dialog_tasks.ts`); the jobs page holds one row for it (*split · <picture>*,
  listed waiting on the line with *take it off* while it waits its turn, and which can be hidden
  while it runs), a toast says when the layers
  are ready, and *place the layers…* opens the dialog again on them, from any place. Only placing
  locks it. Closed on its results it is over: the pictures stay in assets.
- **Budget** (`panels/level/budget.tsx`, *budget* in the head): what the level keeps in memory in the
  game, measured by the server each time the mode opens. The middle: the total against the budget
  (*fits · n left* or *over by n*), a bar by kind (sprite sheets, backgrounds, tilesets, props) with a mark
  where the budget ends when over, and **biggest costs**: each picture with its size and bytes. A
  picture costs four bytes a pixel (Godot keeps a 2D texture whole, no mipmaps); a background counts
  when drawn, a tileset once for the tile layers using it, a sheet once for the sprites playing it, a
  prop's picture once for the props showing it.
  The right column: the *budget* (`NumberField`, MB, 1 to 65536, kept with the level, 32 until set)
  and **to save room**: each sheet drawn under half its packed size (its frames' height × the
  sprite's scale against `actor_h`), with what packing it at twice the game size would take.
- **Undo**: Ctrl+Z / Ctrl+Shift+Z (or Ctrl+Y) and the two buttons step through the level's changes,
  up to 100; typing in a field is one step, a drag or a stroke is one. A layer's scroll, repeat,
  depth, type and picture are its background's, saved at once, and not undone here.
- **Could not read**: when the levels' overview cannot be read, the place's body is a
  `CouldNotLoad` (*the levels could not be read*, the reason, *try again*), not a toast (desktop look canvas 2026-12-04, A4).
  One level's editor does the same (*the level could not be read*); a level that is gone is said in
  a toast and gone back from.

## State
- The level is a catalog row (`levels`, `catalog/db/level.py`): one per area
  (`area_id` unique, removed with the area), the numbers, and a JSON `doc` of `sprites`, `props`,
  `markers` and `tiles`, read and written whole. A background's `scroll` (nullable, 0 to 4) is a
  column of `backgrounds` in the same revision. See `docs/spec/catalog.md`.
- A tile layer keeps `name`, `tileset_id` (a tileset background of the same area; one removed later
  leaves the cells, drawn as nothing, and the next save makes it null), `src` (a tile in the
  tileset, its own pixels; drawn `tile` px in the level), `collision` (`solid`, `one_way`, `none`),
  `cells` (`[x, y, tile x, tile y]`, once per cell, kept row by row; the last sent for a cell wins)
  and `solid` (`[tile x, tile y]`). At most 16 layers and 200 000 cells in a level.
- `export` is `{folder, engine, live}`: the game's folder and the engine (both remembered by an
  export; `godot` until another is exported with) and the live link, never on without a folder; the
  live link writes with the remembered engine.
- A sprite keeps `animation_id`, `name`, `x`, `y`, `scale`, `flip`. A slot removed later leaves the
  sprite where it was, pointing at nothing (a save turns an unknown slot into null; it is not refused).
- A prop keeps `picture` (a library entry's id), `name`, `x`, `y`, `scale` (0.01 to 20, of the
  picture's own pixels), `flip`, `front` (drawn over the characters) and `solid` (stood on). At most
  as many as sprites. A picture removed from the library leaves the prop, drawn as a dashed box and
  held back from the export. What it draws (`/library/image/<id>`, its size) is read with the level.
- A layer is in front of the characters when its background's type is *overlay*: moving one in
  front or behind changes the type (overlay or parallax).
- **Size in the level.** A sprite is drawn `actor_h / standing height × scale` game pixels per sheet
  pixel: the owner's standing height (catalog › characters; an asset or a character without one uses
  the frame's height) becomes the level's `actor_h`. So sheets drawn at different sizes stand at the
  size the game wants.
- What a sprite draws is read on every level read (`features/catalog/levels.py` `drawing`): the slot's
  `sheet_ref` library sheet, its atlas beside it, the frames of the slot's `anim_name` (every frame
  at the slot's fps when it names none; for one kept in parts, a run until the game says, its
  `<name>_loop`, else its `<name>_start`: `levels.played_name`, which the exported level's sprite
  plays too), each frame's rectangle, its place in the untrimmed frame
  and its pivot (edit's anchors; bottom centre when none).
- A layer's suggested scroll comes from its place among the drawn types (skybox, parallax, scene,
  overlay) by depth: 0 for a skybox, 0.1 at the back to 1 at the front. A tileset background is
  listed, not drawn.
- The page saves 500 ms after a change (a drag or a stroke saves when let go); a layer's change is
  saved as its background, 400 ms after it. What still waits is sent at once when the page or the
  editor is left and before another game opens (`useSendSoon`, `lib/send_soon.ts`), one save at a
  time; the editor and the list read again only once such a save has landed. Zoom, grid, snap, animate, edge check, the paint tool, the stamp, hidden
  layers, the list's view, find and folds, the camera, the undo steps and everything of play (who, run, jump, boxes, slow) are the
  page's only, not kept.

## Routes
`features/catalog/routes/levels.py`, prefix `/levels`: `overview.json` (cards and the presets), `level.json?area=`
(the area, the level or its defaults with `id` null, layers, sprites with their slots and drawings,
every slot with a sheet, props with their pictures), `POST save` (numbers sent change; `sprites` /
`props` / `markers` / `tiles` sent replace
the list; with the live link on, the level is then written and `exported` says what was written or
the error), `POST new` (area + preset + level), `POST export/plan` (each file's state, what is held
back; writes nothing), `GET engines.json` (the engines that write levels; `?writes=sheet` those that write sheets, for the
game export), `POST export` (writes, `conflicts` ask / keep /
replace; remembers the folder and the engine),
`budget.json?area=` (what the level keeps in memory, biggest first; `budget_mb` goes through `save`),
`seam.json?background=` (whether its picture wraps), `POST mend` (a new library picture with the edges
blended, linked to the background), `split.json` (the workflows a split can run), `POST split` (one
picture through ComfyUI, every saved picture kept as a library entry; places nothing), `POST picture`
(a render, library entry or file answered as a library entry with its size and a name; places
nothing). A layer's scroll, depth, type and picture, a new layer, and where a split picture goes, go
through `/catalog/backgrounds/save`.
Contract: `schemas/workbench-api/schema/` (`levels.yaml`, the `Levels` tag).

## Code map
- `static/panels/level/` (TypeScript): `levels.tsx` (place, cards, new-level dialog), `model.ts` (the level's
  shapes and the pure list changes: `withCopy`, `restacked`, `layerDepths`, `propsReordered`), `editor.tsx`
  (`LevelEditor`), `editor_state.ts` (`useEditor`: what the editor shows, play and budget mode, the menus,
  ctrl+K), `editor_doc.ts` (the level read, saved and undone; a layer's changes), `editor_acts.ts` (the
  menus' actions: add, patch, duplicate, restack, reorder, paint), `editor_keys.ts` (the
  level scope's keys), `editor_parts.tsx` (head, tool rows, key hints, the inspector column),
  `inspectors.tsx` (the inspectors, `SeamCheck`), `tile_inspector.tsx`, `list.tsx`
  (`LevelList`) and `list_rows.tsx`, `menus.tsx` (`addItems`, `levelMenu`, `thingMenu`, `layerMenu`,
  `tilesMenu`), `shelf.tsx` (`LevelShelf`) and `level_puts.ts` (what it puts on
  the level), `picture.tsx` (`LevelPictureDialog`), `canvas.tsx` (`LevelCanvas`,
  dragging, painting) and `canvas_parts.tsx` (`ScreenStrip`, `spriteScale`, `spriteRect`, `propRect`, the
  sprite, prop and layer drawn), `tiles.tsx` (`useTileset`, `TileLayerCanvas`, `TilePalette`) and
  `tiles_paint.ts` (`seams`, the paint tools `stampAt` / `boxOf` / `fillFrom` / `eraseAt`), `export.tsx`
  (`LevelExportDialog`, `exportFolder`), `play.tsx` (`usePlay`, `PlayPanel`) and `play_model.ts`
  (`slotFor`, `playable`, `findings`, the physics), `budget.tsx` (`useBudget`, `BudgetMain`,
  `BudgetPanel`), `split.tsx` (`LevelSplitDialog`, `placements`); `static/lib/api.ts` (`levels`), `IconLevel`
- `features/catalog/levels.py` (`drawing`, `picture`, `slot_info`, `layers`, `view`, `overview`),
  `features/catalog/exports/level.py` (`gather`, `files_for`, `plan`, `write`, `picture_files`, `game_folder`; the writing is
  workbench-export's `GameFolder`),
  `features/catalog/level_budget.py` (`budget`), `features/catalog/level_layers.py` (`seam`, `mended`, `split`,
  `keep`, `folder_for`, `cover`), and in
  export-godot `level.py` (`render_level`) over `scene.py` (`level_scene`, `tileset`, `tile_map_data`), the
  neutral level in export-model (`Level`, `schema/level.schema.json`), `catalog/repository/
  catalog.py` (`level`, `save_level`, `_level_props`, `_level_tiles`), `catalog/db/level.py`, in the catalog's migration `0001_schema.py`
- Tests: `tests/catalog/test_levels.py` (routes, defaults, lists kept and replaced, removed slot and
  area, tile layers and their refusals, refusals, drawing from an atlas),
  `tests/export/test_level_export.py` (plan, write, the scene's nodes, changed files kept or
  replaced, the live link, refusals), `tests/catalog/test_level_budget.py` (a sheet counted once,
  bytes, what a smaller sheet takes, the budget kept and refused), `tests/catalog/test_level_layers.py`
  (a seam measured and mended into a new picture, refusals; a split keeping only saved pictures, in
  order, refusals), `tests/e2e/catalog/test_levels_place.py` (make, sprite, marker,
  drag, card; paint a row, fill, undo; export and the live link; play: land on a solid row, run, Esc; budget: costs, fits, over; split onto a layer and a new
  one, then mend that layer's seam).

## Decisions and open
- Canvas 2026-10-24 (https://claude.ai/artifact/7qqafGHjtDRHsr8Py29Cs5), boards L1–L8. The user
  chose: a rail place (not a project step), the name *level*, and boards 10A–C with 6A–C in it.
- Built in this order, one commit each: (1) the place, the editor, parallax layers' scroll, sprites
  and markers (L1, L2, part of L3, L5); then tiles (L4), the Godot export and live link (L8), play
  mode (L6), budget (L7), and the ComfyUI parts of parallax (split a picture into layers with
  Qwen-Image-Layered, mend a seam).
- Tiles (L4, step 2): a tileset is a catalog background of type tileset in the same area (so it has a
  status, a picture link and tags like any other), not a sheet's tiles mode. The edge check runs in
  the page on the tileset's pixels. Not built from L4: terrain (auto-picked edge tiles), z order,
  *make one from a sheet…* / *render a tileset…*, Tiled `.tsx` / `.tmx`.
- Godot export (L8, step 3): the level goes under `levels/<level>/` in the game (scene, backgrounds,
  tiles, sprites), self-contained, with a ledger `.workbench.json` of what was written by hash (Godot
  skips dot-files). Godot 4.3+ nodes only: `Parallax2D` (a `Sprite2D` scaled to the level's height,
  `repeat_size` when the background repeats), `TileMapLayer` (scaled tile / src) with a `TileSet` per
  layer (square shapes on solid tiles, `one_way` for one-way), `AnimatedSprite2D` (offset so the pivot
  is on the node, mirrored when flipped), a prop's `Sprite2D` (its picture under `props/`, offset
  so its bottom middle is on the node; in a `StaticBody2D` with a `RectangleShape2D` round it when
  solid; after the sprites when in front), `Marker2D`, a `Camera2D` held to the level. An overlay's
  `Parallax2D` comes after the sprites and props. Only approved
  slots go. A changed file is never overwritten without *replace*; L8's *add mine as _2* became
  *keep Godot's*. Not built from L8: *open in Godot*, packing per budget, writing
  when a slot the level uses is approved in the catalog (only the level's own saves write).
- The export is two halves (2026-11-04): the app gathers the level in no engine's words
  (`features/catalog/exports/level.py` `gather` -> an `export_model.Level`: what goes, what is held back, sizes,
  scales, pivots, the pictures copied under `levels/<level>/`, a gif as a png), and the engine's
  adapter (`export_godot.render_level`) adds the scene, the TileSets and the SpriteFrames and says
  `res://`. Another engine is another adapter with a `level` writer. `/levels/export` and its plan take
  an `engine` (an enum the adapters that write levels make), and a folder that is not the engine's
  project is `export.not_engine_project` with the engine's name.
- Tiled and JSON (2026-11-05): two more level adapters. `export_tiled` writes `<level>.tmx` (Tiled
  1.10 maps: image layers that scroll and repeat, embedded tilesets with a box on solid tiles, sprites
  and props as tile objects showing their first frame, markers as points; the cell is the level's
  `tile`); `export_json` writes `<level>.level.json`, the neutral model itself naming its schema.
  Neither needs a project, so any folder that is there takes them (else `export.folder_missing`).
  `GET /levels/engines.json` lists the engines (name, label) for the dialog's picker.
- Play (L6, step 4): the game runs in the page (`requestAnimationFrame`), not in Godot, on the
  level as it is; the try-it room of 6A is this mode, not a page of its own. Not built from L6: the
  feet-slide measure (it needs the stride read from the run's frames), *taller than planned* (drawn
  height against the character's planned size), and the findings' buttons (*try 14 fps*, *open the
  sheet*, *open in catalog*).
- Budget (L7, step 5): measured, not packed: the level's pictures as they are, with a tip where a
  sheet is far bigger than drawn. It counts every placed sprite's sheet, approved or not (the export
  takes only approved ones). Not built from L7: shared atlases across levels, packing per budget, the
  *pack it at 48 px* and *compare downscales* actions.
- Layers (L3, step 6): a split runs any picture workflow that takes a picture, not one bundled:
  no Qwen-Image-Layered starter ships, as none was run on a real ComfyUI here; its saved pictures
  are taken as the layers, back to front, as Qwen-Image-Layered lists them. The mend is done here, not
  by inpainting through ComfyUI as L3 drew it: the edges are blended with the picture's middle (rolled
  half a picture round), which meets by construction but shows a little of the middle in the strip.
  Made pictures go to the library's folder under `levels/<area>/` (the workbench home's when no library
  folder is set), each a new entry linked to the one it came from (`made from`, op *split* / *mend*).
- Free placement (canvas 2026-10-25, https://claude.ai/artifact/VnZRnXvUtsNVufPAbnYnUs). The user
  found the editor catalog-first (layers only from catalog › Backgrounds, *+ sprite* often empty, the
  split button looking like the page's purpose) and asked for adding things where you click, like a
  level designer, Godot or ComfyUI, simplified. Built: boards 1-6 (the right-click add menu, the
  thing menu, the PicturePicker dialog, ctrl+K, a placed prop with its inspector, the empty level) and
  the list LD (a mix of LB's views and LC's tree). ctrl+K offers the add actions, not a search of
  every picture to place as board 4 drew. Props are new: a library picture placed as it is, in the
  level's doc (no migration), a `Sprite2D` in Godot (in a `StaticBody2D` with a box when solid,
  after the sprites when in front); an overlay background is drawn and exported over the sprites.
  Not built: a character without a sheet placed as its picture (the shelf lists only slots
  with a sheet), multi-select, scale handles on the level, dragging sprites in the list.
- Not yet: patrol paths, a placed catalog Scene, the layer's *variant* field of L3. The layers-apart,
  scroll and seams views of L3 are not built; the eye, the strip and the wraps check stand in for them.
- 2026-10-26, UI consistency canvas (https://claude.ai/artifact/CuWEhZbkfKfDPbBHTzbjJc), board 3
  (I2, S2, N2, L2): the empty level is the shared `EmptyState` (still letting a right-click
  through); a card with no drawn layer is an `EmptySlot`; *needs a character with a sheet* (add a
  character, play), *needs a picture* (a layer), *needs Qwen-Image-Layered* (split) and *needs a
  Godot game folder* (export) are needs notes; the budget's empty list is *nothing to weigh yet*;
  the seam check says *measuring the edges…*.
- 2026-12-25: levels of one folder name are refused rather than told apart by a number or an id. A
  number depends on which level comes first, so removing or renaming one would move the other's
  scene under the game; both are refused for the same reason. Accents and other alphabets are
  spelled in ASCII ([catalog](../catalog.md#export)); a level exported under its old spelling stays there.
