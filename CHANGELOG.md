# Changelog

What has changed in the repository, newest first. The tools carry their own
version numbers in their `pyproject.toml`; this file records the collection.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## Unreleased

### Added

- **The project page** (`site/`): one static page in plum dusk, with a hero video of the
  gallery, the fox clip at every stage, the eight tools and a quick start; not published
  yet. Docs, examples and guidelines are
  placeholders for now. The `demo-record` skill takes `theme: dusk`.
- asset-workbench: **players**. Track tiles and the viewer draw the waveform in the accent
  (peaks from `GET /generate/peaks/{id}`), mark a track *sung* or *instrumental*, play from the
  tile (`p`), and show a sung track's lyrics on the stage. Clips play in a frame-stepping player:
  a strip of the clip's frames as the seek bar (`GET /generate/clip/{id}`,
  `GET /generate/frame/{id}`), `,` `.` a frame, `[` `]` a range that loops and fills in *build
  sprites*, speed ¼–2×, zoom fit / 1:1 / 2×, and *save this frame to the gallery*.
- **Music pipeline (MiniMax Music 3)**. comfy-batch maps the Music 3 graph (its prompt widget is
  `caption`) and sings each prompt's `lyrics` (`--lyrics`, or a `lyrics` field in a prompts file);
  prompt-forge has a `music` target that writes a caption and lyrics per song. In asset-workbench
  an audio pipeline's how card is a track card (a length cap, *fit the lyrics* up to 360 s, and
  tiled decode; no size, palette or seed scope); the prompts step writes songs (an idea, my
  lyrics, or instrumental) and edits caption and lyrics as two tabs with a section-tag strip;
  lyrics are kept in prompts.json, the prompt library (catalog revision 0015) and every render.
  Tracks play on their gallery tile, and the viewer's player is a themed waveform seek bar with
  the caption and lyrics beside it.
- asset-workbench: **free-form anchor outlines, and one list instead of four blocks**. A freehand
  loop or a clicked polygon is kept as drawn, concave included, up to 64 corners; *simplify*
  thins the least useful corner first, *make convex* (a check on the loop, a button on a placed
  outline) takes the hull for an engine that wants one, and only an outline that crosses itself is
  refused (by the editor and by the server). The anchors fold is now a list of the frame's marks,
  one row each and in step with the canvas selection, with `+ add ▾` and `clear ▾` and the fields
  of the selected mark only.
- asset-workbench: **character size on the filmstrip**. The character fold left edit's side panel,
  since it measures the whole set and ends in a new set while the rest of the panel acts on one
  frame. Its height bars, median and off-size count are a *size strip* over the filmstrip, with
  *guides* (the canvas chip toggles them too), *report…* and *normalise…*; the target, anchor and
  band are knobs of the normalise dialog, which also opens from *this set ▾ → character size…*. A
  *measure* switch turns it off for a set that holds an item or a tile; nothing is measured then,
  and the choice is remembered per set.
- asset-workbench: **anchor shapes and clearing**. A hurtbox or hitbox is no longer only a
  rectangle: the anchors tool's options bar has a *shape* row (rect, ellipse, capsule, polygon,
  freehand). A polygon is clicked out and closed on its first corner (Backspace drops one,
  Escape lets go, a corner can be dragged); freehand draws a loop that becomes a convex hull,
  thinned by a *simplify* slider. Polygons stay convex because physics engines refuse a concave
  one. `anchors.json` and the atlas keep `[x, y, w, h]` for a rectangle and write
  `{"shape": "ellipse" | "capsule", "box": [...]}` or `{"shape": "polygon", "points": [...]}` for
  the rest. Marks come off with Del (the selected one) and Shift+Del (the frame), and a *clear ▾*
  menu on the anchors fold that counts what each line takes; ctrl+z with the tool in hand takes
  a placement or a clear back.
- asset-workbench: **export game assets**. The coverage tab's export button is now a menu: *hand-off
  markdown…* as before, and *game assets…*, which packs every animation that links a frame set at
  an allowed status (approved, + review, all) into the game's folder: `<id>.png`, its `.json` atlas
  with each frame's anchors under `data`, an engine file (`.tres` for Godot, `.png.meta` for
  Unity) and a merged `assets.json`. The id is made from a pattern (`{character}/{animation}_{direction}`).
  A sheet whose frames' height drifts past 10% of the character's is held back (unticked, and
  says why), as is one whose files exist (unless *replace*) or whose id is taken; any row can be
  ticked anyway. `POST /catalog/export/game/plan` shows what would be written, `POST
  /catalog/export/game` writes it; nothing outside the folder is touched.
- asset-workbench: **character size**. Frames from video or a model seldom hold the character at
  one size, and an animation shows it as the sprite shrinking for a frame. Edit gains a
  **character** section (bars of each frame's height against the set's median, a target, an
  anchor of feet, centre or top, the flag percentage), guides on the canvas, a height on every
  film tile and a chip in the header; **normalise · new set** opens a dialog with the frames
  before and after and a tick per frame, and makes a new linked set (`<set>-h64`, "normalised
  from") like resize does. Pick measures the folder, flags the picks off size on their tiles
  and in the tray, with an *off size* filter and a *normalise on save* switch that opens edit on
  the dialog once. `POST /build/edit/size`, `GET /build/pick/sizes.json` and `op: "normalise"`
  on `/build/frames/derive` in the API; `sprite_workbench.size` does the measuring.
  A catalog character gains a **standing height** (migration `0008`), shown as a *sprite size*
  card with the measured spread of its linked sets; pick, edit and normalise offer it as a target
  for the sets that belong to the character. `GET /catalog/characters/{id}/sizes.json`,
  `GET /catalog/standing.json`.
- asset-workbench: **anchors**. Edit gains an anchors tool (key `a`): click or drag to put a pivot, drag a
  hurtbox or hitbox, name and place points (a hand, a head); apply to this frame, the checked ones or all,
  arrows nudge, ctrl+d copies the previous frame's marks, and *pivot follows foot line* saves a pivot on
  the feet of any frame without one. An **anchors** fold lists them by number and the filmstrip marks
  the frames that carry some. They are saved as `anchors.json` beside the cutouts. Pack gains a **frame
  data** switch and a **data** view of the sheet preview (rect, pivot, boxes, points per frame, and a note
  when a frame's height drifts); a save puts each frame's marks under its `data` in the atlas.
  `POST /build/edit/save` takes `anchors`, `GET /build/edit/frames.json` and the pack layout answer
  them back. sprite-packer's `build_atlas` and `write_sheet` take `frame_data`. The edit panel's foot
  is one row so the sixth fold still fits.
- asset-workbench: the **open in** programs are data. GIMP, Krita and Paint.NET join Aseprite,
  Clip Studio Paint and Photoshop (Clip Studio Paint also from `CLIP STUDIO/CLIPStudio.exe`), and
  `editors.yaml` in the workbench home takes more programs (name, exe, directories to search,
  command, badge) and extra search directories, read on every scan. Needs `pyyaml`. `Editor`
  gains `mark` and `builtin`, `Editors` gains `file` and `problems`, and `Editor.id` is no
  longer a closed list.
- asset-workbench: **make character** in the gallery. A tile's open-in menu (and the viewer's
  **open in…**) gains *make character…*, the selection bar gains **make character…** and a look's
  header **make character**; all open one dialog that takes a name and a role, a portrait, a look
  description read from the portrait by the describe pipeline, and the *check they match*
  likeness check. The renders are kept in the library and the catalog links them: a character
  now has **references** (a new `character_refs` table, migration `0004`), shown and editable on
  its page. `POST /catalog/characters/from-images` in the API (6.1.0), and `references` on the character
  body and answer.
- asset-workbench: **more like this** in the details view now opens the prompts step with the
  image's prompt added as a row of your own, and you launch the render from that row.
- asset-workbench: a render can be **paused, resumed and stopped**, the whole render or one
  prompt of it, and every render now waits its turn in a **render line kept by the server**.
  **stop** interrupts the image ComfyUI is on; its caret has **stop after this image** (the
  old stop) and **stop and clear waiting renders**. **pause** holds once the image it is on
  is done and the clock stops; **resume** goes on with the next image. Each prompt's row has
  its own pause (the render goes on with the others) and stop. The strip on other steps has
  pause and stop too. A stopped run lists what it did not make, interrupted images apart from
  failed ones, with **render the other N** at the seeds they would have had. The line runs on
  a thread of the project's own (`services/render_queue.py`, `render_queue.json`), so a reload,
  a dropped request or a switch to another project leaves it going, a page opened later shows
  the render running, a render asked for during another waits instead of being refused (no
  more 409), and refine rounds take their turn in it too. A server stopped mid-render comes
  back with the line paused and a note under the stepper: **resume** finishes exactly the
  images the cut-off render had left, then the waiting ones; **clear the line** drops them.
  `GET/POST /renders`, `GET/DELETE /renders/{id}`, `POST /renders/pause`, `/renders/resume`,
  `/renders/stop`, `/renders/{id}/stop` and `/renders/{id}/prompts/{prompt_index}/{action}`
  in the API (6.0.0, which drops `/generate/waiting`); the progress job gains `paused`,
  `aborted`, `held` and `stopped_prompts`, and items `aborted` and `skipped`. Designed on the
  *Run stop / pause / resume* canvas (1A).
- comfy-batch: `run_batch(gate=...)` asks before each generation whether to go on, hold the
  prompt for later, skip it or stop; `ComfyClient.interrupt(prompt_id)` stops one ComfyUI
  prompt (interrupted if running, deleted if pending, another client's never touched), and the
  wait for it raises `Interrupted`, which a batch records as `aborted`, not as a failure. A
  `submitted` event carries each generation's ComfyUI prompt id.
- asset-workbench: **open in** another program. A render in the gallery, an image in the
  library, the viewer's foot and a frame in the pick grid get an icon that starts Aseprite,
  Clip Studio Paint or Photoshop on a copy of the image, whichever of them the server found
  when it started (registry App Paths, `PATH`, the install folders, Steam libraries). Settings
  has an **Editors** section to show or hide each, scan again, and set a path by hand. The
  program is given a copy kept in `opened/` in the home (the newest 50), never the image's own
  file. `GET /editors.json`, `POST /editors/scan`, `/editors/{id}/path`, `/editors/{id}/shown`
  and `/editors/open` in the API (5.7.0); `MenuButton` takes an `icon`, item `mark`s and the
  item used `on` last, and sprite-workbench's `PickStage` a `CellAction` seam.

- sprite-workbench: undo on pick and animate, as edit already had. **Ctrl+Z** steps back
  through the picks (back to following the suggestions, as they stand now) and through
  animate's knobs, repeats and seams waved through; **Ctrl+Shift+Z** or **Ctrl+Y** steps
  forward. Inside a field the keys are the field's own. A number typed or a slider
  dragged is one step. The history holds 100 steps, dropping the oldest, and is kept until
  the page reloads or the frames under it change; `createHistory`, `useHistory` and `useUndoKeys` in
  `hooks.js` are what both pages use.
- asset-workbench: frame sets can be removed and duplicated. The set bar's **new set…**,
  which mixed bringing frames in with copying the open set, is two buttons: **+ import…**
  (folder, video, renders) and **this set ▾** (duplicate, mirrored copy, remove set…).
  Removing asks first, with the counts of what goes with the set (frames, picks, cutouts,
  sheet, animation). `POST /build/frames/duplicate`, `GET /build/frames/footprint` and
  `DELETE /build/frames/sets/{name}` in the API; `MenuButton` joins the shared components.
- asset-workbench: edit's **remove background** and a new **resize · new set** make a new
  frame set from the open one instead of changing it (`deer-nobg`, `deer-64`), with the
  page's brush work baked in, and open it. Each frame names the frame it was made from, the
  item history links the sets, and **↩ from deer** in the set bar goes back.
  `POST /build/frames/derive` in the API (5.5.0); sprite-workbench's
  `EditStage.composed_set` and the edit page's `onDerive` are the seams.
- asset-workbench: delete renders from the gallery. **Delete** takes the selection, or the
  tile under the keyboard cursor; a bin on each tile, **delete N** in the selection bar and
  **delete** in the viewer do the same. It asks first, then deletes the files from the
  project's renders folder (library copies stay). `POST /generate/delete` in the API. The
  library's **remove** asks first too, and **Delete** removes the selection or the open item.

### Fixed

- asset-workbench: saving the kept renders again no longer adds them to the library again. A save
  skips what the library already holds and says how many it left out; the library holds a file
  once (catalog revision 0011, a unique index); a sheet packed again to the same file updates its
  entry. The **save kept** button is disabled while a save runs and counts it over a progress bar.

- asset-workbench: the set bar's *+ import…* and *this set ▾* sat far apart, with a wide margin after
  the last one: a menu button carried the select's 9em minimum width.
- asset-workbench: the anchors tool's *shape* row is always shown (it was hidden until a hurtbox or
  hitbox was picked); choosing a shape from pivot or point moves to the hurtbox.

- asset-workbench: **open in** programs are found under Program Files again. The finder looked up
  `ProgramFiles` in an upper-cased copy of the environment, so only the registry and `PATH`
  found anything on Windows (Clip Studio Paint in `CELSYS\CLIP STUDIO 1.5` was missed).
- sprite-workbench: picks saved again over earlier ones reach edit and animate. The pages
  held frames by folder path and the browser cached their pictures; each stage's state now
  carries a `revision` they key on. A forced pick or edit save also clears what the earlier
  one wrote, so un-picked frames no longer linger in `picked/` and `cutouts/`.
- asset-workbench, workbench-core: a list file that is damaged (an empty or half-written
  `projects.json`, `library.json`, `lineage.json` and the like) is set aside as
  `<name>.corrupt-<time>` instead of being read as empty and written over by the next
  change; writes are flushed to disk before they replace the file.
- asset-workbench: a project cannot be removed while it is rendering or running a refine
  loop (409), removing one of two ids for a folder leaves the other its studio, and a
  project whose folder is gone no longer opens as a fresh empty one.
- asset-workbench: a preset reference only reaches `.json` files, so removing or marking one
  can no longer touch a note or kind marker beside it. Deleting a render keeps its file when
  a library entry is that file (`in_library` in the answer).
- asset-workbench: frame sets are written one at a time per project, and a set a crash left
  in `<name>.replaced` is put back; a bad tag in stored data is cut to size instead of making
  a project or the library unreadable; the landing page counts the frames of a project
  opened on a folder of frames.
- sprite-workbench: pick and edit saves drop the earlier images they did not rewrite after
  writing, not before, so a save that fails part way leaves the earlier set whole; two
  frames with one stem are refused instead of overwriting each other.
- sprite-workbench: edit saves what the canvas shows. The history keeps 40 steps, and what
  was sent was worked out from the steps still held, so an old erase was dropped from the
  save once 40 more strokes had pushed it out; it is now read off the pixels. Painting after
  a save makes the button save again instead of offering to go on to pack with the old
  cutouts. Edit keeps the frames of the last three folders, not every one it has opened, and
  does not rebuild each frame's layer images for every size preview.
- sprite-workbench, asset-workbench: an edit save, size preview or new set sent from a page
  that opened on other frames (a second tab on another set, picks saved again) is refused
  with a 409 instead of being applied to the other frames by position (`revision` in the
  bodies, API 5.6.0). Pick's pictures and remembered selection follow the same `revision`,
  and a negative frame number is a 404 and not the last frame.
- asset-workbench: moving to another build step no longer draws the last step's page on the
  new step's stage while the new page is still loading (edit was mounted on pick's folder and
  asked the server for frames that were not its own), and a stage page is made again when
  the frames it reads change, not only when its folder does.
- asset-workbench: replacing a set drops the picks and cutouts made from the old one; a new
  set made from a folder opened as a set (whatever the folder is called) and a mirrored copy
  of one work; a new set made from the picks says so, since edit reads those.

### Changed

- workbench-api: the bundled `openapi.yaml` and `docs/api.html` are no longer tracked (15k lines
  of generated YAML and a 3.3 MB page). `bundle-schema.sh` and `generate-docs.sh` build them, and
  the tests bundle first when the bundle is missing or older than `schema/`.
- `apps/asset-workbench-api` is now `schemas/workbench-api` (project `workbench-api`, package
  `workbench_api`): it is a contract, not an app. A new `schemas/` folder at the root holds it;
  `workbench-events` stays in `libs/`, since it is code that writes its `events.yaml`.
- sprite-workbench: edit's panel fits without scrolling. Background, size, frames and
  history fold to one line that says what each is set to (`size 64×64 · pad · centre`), and
  one is open at a time, remembered across reloads. A slider is one row (label, track,
  value); sample depth, despill and everywhere wait behind **more**; preview mask and
  compare are icon buttons beside **remove background**. The ten size pills become a size
  list with source, art, 128, 64 and 32 a click away, and the **→ 64×64** chip on the canvas
  opens the size section.
- asset-workbench, sprite-workbench: the pick page, decluttered. It opens with the suggested
  frames picked, and the picks follow the knobs until one is changed by hand (**back to
  suggestions** returns to that). The picks sit in a tray along the page's foot, in the order
  they are saved, played as a loop, with **save N picks →**, which now goes on to edit. `t`,
  `compare`, `scenes` and `cut` fold behind a one-line summary (`runs: t 5 · vs last · no
  cuts`), and `cut` is a proper number field. The likeness check sits in the knob row; the key
  hint is a tooltip. A strip along each tile's foot tells runs apart, the run badge shows on
  hover, and a ring marks a suggestion that was unpicked. In the set bar, **new set…** replaces
  **mirrored copy…**, **import frames…** and **new set from renders…** with one chooser.

### Removed

- asset-workbench: the one-time imports of the JSON files the catalog replaced (each project's
  `events.json`, `activity-days.json`, `library.json`, `prompt_library.json`, `prompt_styles.json`)
  and the copy of sprite-workbench's state from `~/.sprite-workbench`. Those files are no longer read;
  a home older than this must be started once with an earlier version first.
- The GitHub Actions workflows (`pages.yml`, `release-windows.yml`). Neither ever ran; the
  installer is built with `installer/build.ps1` and `site/` is plain files, both by hand.

## 5.4

### Added

- asset-workbench: the prompts step follows the chosen pipeline. A chip by the title names
  what it makes, and the target model follows its kind (`qwen` for pictures, `h3` for clips)
  until one is picked by hand. A video pipeline that starts from a picture is written for
  from pictures: choose renders (in order, with search and filters), add what moves, and
  each becomes one clip prompt written from the prompt that made its picture. Each row
  keeps that render as `source`, shows it, and can change it, and generate starts each clip
  from it (*filled from prompts*). Prompts written for pictures offer to turn into clip
  prompts from their own renders. `POST /prompts/from-sources` (schema 4.2.0).
- asset-workbench: wherever a picture is chosen (source pictures, a start frame on generate,
  **change picture**), each tile shows the prompt it was made from, and a pane beside the grid
  the whole of it with its seed and **copy**. Each chosen source picture has a **base prompt**,
  its own prompt to edit before its clip prompt is written from it, and a clip row's **base**
  shows what it was written from. `bases` on `POST /prompts/from-sources` (schema 4.4.0).
- comfy-batch 0.2.0: a workflow built on a custom sampler renders, as ComfyUI's MiniMax H3
  template is. The prompt is found through its guider (`BasicGuider.conditioning`,
  `CFGGuider.positive`), in a `prompt` widget as well as `text` (`auto_map.positive_widget`).
  A seed wired from a seed node is set on that node. `--steps`, `--sampler` and the rest go to
  the node that holds them (`BasicScheduler`, `KSamplerSelect`), and a size wired from a
  resolution selector is left alone rather than overwritten.
- asset-workbench: generate's how card shows a video pipeline's own knobs, from where its
  graph holds them:
  - **aspect ratio** and **megapixels** for a graph sized by a resolution selector;
  - **duration** in seconds, with the frames it becomes on H3's 17-frame grid, or **frames**;
  - **steps**;
  - the **frame rate**, shown as fixed.

  They go with the render as overrides, come back from the saved recipe, and leave the
  optional parameters. The render bar says how long each clip is.
  `GET /generate/knobs`, and `recipe.overrides` on `GET /generate/coverage.json` (schema 4.5.0).
- asset-workbench remembers the choices made on its pages, kept by the server rather than the
  browser, which keeps storage per port while the page is served on a free one. It remembers
  generate's size (one for pictures, one for clips), images per prompt, the seed strategy and
  scope, and the optional parameters panel. It also remembers how many prompts to write, the
  gallery's sort, layout and kept filter, the compare and export choices, and the build
  sheet's order and next step. On the build side: the frame cap, the mirror's flip, pick's
  zoom and knobs, edit's brush and background-removal settings, and the pack and animate
  knobs. Each choice is written to `preferences.json` in the workbench home and in the open
  project's `.asset-workbench/`. A project's own choice wins, and a project that never made
  one starts on the last one made anywhere. On generate the size reads this project's choice,
  then its last render, then the shared choice. The theme, the activity pin, the prompts
  place and the catalog tab moved there from browser storage.
  `GET /preferences.json`, `POST /preferences` (schema 5.2.0); sprite-workbench's stages
  take a host's store as `window.SPRITE_PREF_STORE`.
- sprite-workbench's edit saves the set at a pixel-art size. A **size** section in the
  panel offers the source size, **art** (the art's own size), 256, 128, 64, 48, 32, 24, 16
  or a custom width and height. It also has fit (pad, crop or stretch), an anchor (centre,
  or feet to keep the ground line), **trim to the sprite first**, and resample. **snap**
  takes one colour per painted block on the set's detected grid before scaling with hard
  pixels, **nearest** scales the frame as it is, and **smooth** blends. The whole set shares
  one grid, one trim box and one scale, so a walk cycle stays registered. A readout says what
  happens (`640×640 · 4 px grid → 134×150 → 128×128`), and a note names an even size when the
  step is not whole. **saved size** on the canvas shows the frame as it will be written, and
  the save banner reports the size. The choice is remembered with the other edit settings.
  `size` on `POST /build/edit/save` and in its answer, `POST /build/edit/resize`
  (schema 5.3.0); `resize_set` and `resize_settings` in the library.

### Fixed

- asset-workbench: a prompt row's render, **more like this** and a refine round reused the
  last render from the Generate step, workflow and all. After another pipeline was chosen
  they quietly rendered with the old one, so a video pipeline still made pictures. They now
  render with the chosen pipeline's own values, starting each clip from its prompt's own
  picture, and name a prompt that has none.
- asset-workbench: a prompt removed, culled or edited on the prompts step came back when the
  step was left without **apply edits**, and generate rendered the old list. Leaving the step
  now applies them.
- asset-workbench: **build sprites** on a clip refused it and pointed to build's **from a
  video**, which made you find the render's file on disk. A clip chosen on its own now opens
  the video import sheet with that clip in it: set a range or a frame cap, and its frames
  become a set that opens on pick. `render_id` on `POST /build/frames/import` (schema 5.1.0).

### Changed

- asset-workbench: refine loops run on the server, each in its own project, instead of in the
  page. A reload shows a round still going, and opening another project no longer stops it.
  Each step is kept in `.asset-workbench/refine.json`, so a round the server stopped part-way
  comes back as *cut off*, to **resume** from the step it reached (without rendering again)
  or **discard**. `GET /refine`, `POST /refine/run`, `/stop`, `/resume`, `/discard` and
  `/improve-again` (schema 4.3.0).

## 5.3

### Added

- background-remover 0.2.0: `-m/--method` picks how the background is told from the sprite.
  `smooth` is the key as it was and stays the default. The rest never fade a pixel, for pixel
  art: `pixel` (the same match with hard edges), `checker` (both squares of a painted
  transparency checkerboard), `outline` (everything outside a dark outline, whatever the
  background) and `halo` (a hard key, then the pale rim on the cut repainted in the sprite's own
  colours). `--grid auto|N` first snaps an upscaled render to its pixel grid, detected as
  sprite-packer's `--pixel-snap` detects it. A smooth run over upscaled pixel art says so and
  names the command. `examples/pixel-art/` holds a frame of the sample clip painted as an image
  model paints pixel art, on white, a checkerboard and a gradient.
- asset-workbench: the edit step's background removal has a method picker that shows only that
  method's knobs, a pixel-grid choice (off, auto, a size), and the method in the step's history.
  "compare methods" swaps the workspace for the active frame keyed every way side by side,
  zoomed and panned together; "use this" sets the panel to that method and keys the frames. A
  method that refuses the frame (a checkerboard key on a flat border) leaves the grid and says
  why in its header.
  `GET /build/edit/frame/{index}` takes `method`, `grid`, `halo_width`, `halo_tolerance`,
  `outline_dark` and `outline_gap` (schema 4.1.0).

### Fixed

- background-remover: the note for a busy border named a `--color` flag the command does not
  have; it now gives the colour as the positional argument it is.

## 5.2

### Added

- asset-workbench: the address also names the project (`#/projects/<id>/...`), the catalog
  tab, the open gallery or library image (`?image=`, `?item=`) and the library's filters, so
  a reload or a pasted link brings them back.

### Fixed

- asset-workbench: Back to another project keeps the step the address names; a query-only change
  (the viewer) no longer dismisses a draft; the address's step applies to the project reloaded on
  only; a missing project's view is not applied to the active one; closing the viewer steps back
  over its history entry; a re-sort keeps the open image; a frame set's portrait is its first
  frame in natural order.

## 5.1

### Added

- asset-workbench: the address follows the page. A reload or Back lands on the
  same place, view and step (`#/projects/workflow/<step>`, `#/projects/catalog`,
  `#/library`, `#/prompts`); `?stage=` still works as a way in.

## 5.0

### Changed

- The repository root is grouped by role instead of flat: `tools/` (the eight
  command-line tools), `apps/` (asset-workbench, asset-workbench-api), `libs/`
  (sprite-workbench, workbench-core) and `docs/` (design, spec). The ComfyUI
  sample workflow moved from `comfy-pipelines/` to `samples/workflows/`. uv path
  sources, example scripts and doc links follow; each project is still its own
  uv project.

## Unreleased

### Added

- `asset-workbench-api`: asset-workbench's HTTP API as an OpenAPI 3.1 schema,
  split under `schema/` and bundled with Redocly into a package
  (`get_schema_path`, `get_schema_content`) and a Redoc page. Written from the
  routes and checked against 2,482 recorded answers; its tests run the real app
  and fail when a route, a body or an answer no longer matches.
- `spec/cli-conventions.md`: the shape every `cli.py` keeps — the parser
  split, the `UsageError` idiom, the five moves of `main` — written down as
  a spec, with the seven grown CLIs split along it.
- `asset-workbench`, the ninth tool: the generation lane in a browser. Three
  pages — prompts, generate, gallery — write the batch with prompt-forge,
  render it through comfy-batch and keep the good ones, every save writing
  exactly what the commands would.
- `prompt-forge`, the eighth tool: expand one anchor sprite prompt into a
  batch of model-tuned variation prompts with any OpenAI-compatible LLM,
  written to `prompts/<slug>.json`.
- `comfy-batch`, the seventh tool: render a batch of prompts through a
  running ComfyUI and collect the images, with a `manifest.json` tying each
  file to its prompt and seed.
- `design/`, the design system the two browser tools share: principles, the
  token table and a component catalogue, with light and dark reference
  pages. `spec/preact-conventions.md` writes down the no-build Preact/htm
  shape both UIs follow.
- An **edit** stage in `sprite-workbench`, between pick and pack: the key
  of `remove-background` — colour or sampled border, tolerance, soft edge,
  despill, everywhere, border — with every frame's cutout drawn on a
  checkerboard as the knobs turn, and a badge per frame saying which colour
  went and how much of the frame it took. A frame can also be touched up at
  its own pixels — hand, brushes, an eraser, a magic wand — with an undo
  history per frame and strokes applying to the checked batch at once. Save
  runs background-remover's own `cut_out`, hand edits included, into
  `cutouts/<name>/` and re-aims pack and animate at it; a `cutouts/` folder
  left by an earlier run counts the way `picked/` does. background-remover
  joins the workbench's path dependencies.
- The workbench's page is arranged around project tabs and a horizontal
  stepper: a tab per project under the title bar, a `+` that starts a new
  one and a `library` button that swaps the view for the gallery, and a
  stepper across the top of a project naming the stages, ticking every step
  that has left something on disk.
- An **extract** stage at the head of the workbench: pick a video in the
  page — optionally a start, an end and a frame cap — and it decodes through
  frame-extractor's own `write_frames` into `frames/<video name>/` beside
  it, with a progress bar while it runs, then opens the folder as a
  project. `sprite-workbench capture.mp4` does the same from the command
  line. frame-extractor joins the workbench's path dependencies.
- `--repeat` in `animation-builder`: play a frame more than once, with the
  same target grammar `--hold` uses (`3=2`, `4-7=2`, `first=2`, `last=3`) and
  the count meaning total plays. Each copy carries the frame's own duration;
  the manifest records a `source_index` per copy, and the summary says when
  GIF or WebP merged identical neighbours back into one longer frame.
- The animate page's sequence strip in `sprite-workbench`: one thumbnail tile
  per played position under the player, duplicates, reverse and the boomerang
  leg all visible, click to seek, and a `−`/`+` stepper per tile setting how
  many times its source frame plays — the page's spelling of `--repeat`.
  The thumbnails come from a new shared `thumbs.py`, the one implementation
  of the flattening and shrinking pick's grid already used.
- `sprite-workbench`, the sixth tool: the chain in a browser. It serves the
  pick stage and both endings as pages — thumbnails with the runs and the
  suggestions, a sheet recomposed for every layout setting, an animation
  played at its computed timings — and every Save writes exactly what the
  command line would. The pick stage owns its session: it measures the
  folder once, regroups under the page's knobs, and turns the clicked
  frames into a `"mode": "manual"` manifest via frame-picker's
  `write_selected`.
- `examples/run.sh` beside every `examples/run.ps1`, so the examples run from
  bash as well as PowerShell. Both scripts run the same commands in the same
  order.
- `animation-builder`, the fifth tool. It reads a folder of frames and writes
  one GIF, APNG or animated WebP plus a `.json` manifest recording how long
  every frame lasts and which file it came from. Timing comes from `--fps`,
  `--duration` or a `--durations` sequence, with `--hold` for individual frames,
  `--boomerang` for a ping-pong loop and `--lossy` for smaller WebP. It is the
  other ending of the chain that `sprite-packer` also ends: a sheet to slice, or
  a file to look at.
- An `examples/` folder for `animation-builder`: seven sample cutouts, a
  `run.ps1` covering every documented command, and the animation it builds.
- `frame_picker.unique`, which turns "are these two frames the same moment?"
  into an interface. `Uniqueness` is the interface, `HashDistance` the default
  behind `--unique`, `SceneCut` the one behind `--scenes`, and `AnyOf` runs
  several at once. Library callers pass their own as `uniqueness=` to
  `pick_frames` or `write_picks`.
- The pipeline in pieces in `frame_picker.pick` — `group_frames`,
  `picks_from_runs`, `representative` and `write_selected` — so a caller that
  holds its own selection (the workbench's pick page) can land on the same
  runs and the same manifest the pipeline writes.

### Changed

- `frame-picker` manifests record the grouping test under `settings.unique` as
  the test that was used, rather than a boolean beside `threshold`, `compare`,
  `scenes` and `scene_threshold`. A custom test is named there too, so a
  manifest still says how its picks were reached. No flag or output changed.

### Removed

- `sprite-workbench`'s own app: the `sprite-workbench` command and its server,
  its projects, library and settings under `~/.sprite-workbench`, its extract
  page and its examples. asset-workbench does all of it (a video or a folder of
  frames opens into the same pick, edit, pack and animate pages) and copies the
  old saved state in on its first start. What is left of sprite-workbench is a
  library: the four stages, their routes and pages, `SaveFlow` (now told where
  the library is by its host) and `extract_frames`. The last standalone version
  is tagged `sprite-workbench-standalone`.

## 2026-09-11

### Added

- The first four tools of the chain, each its own uv project with its own
  lockfile, tests and README: `frame-extractor` decodes an mp4 to PNGs,
  `frame-picker` thins them down, `background-remover` keys the background out,
  and `sprite-packer` lays the results onto one sheet with an atlas beside it.
- `samples/fox-girl.mp4`, the 5.2 second clip every example is cut from.
- `README.md` describing the chain and `CONTRIBUTING.md` describing the shape
  every tool shares.
