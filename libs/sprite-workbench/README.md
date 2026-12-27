# sprite-workbench

The build stages a browser host runs: pick, edit, pack (the sheet, with its named
animations) and compose (the host's *layers* place), on a frame set whose frames have
versions, each a page where the knobs of `pick-frames`, `remove-background`, `pack-sprites`
and `build-animation` can be turned with the result drawn on screen, a frame
can be touched up by hand at its own pixels, and every save writes exactly
what the command line would have: the same files, the same manifests.

It is a library now, not an app. asset-workbench mounts these stages for the
build half of its flow, and it does what sprite-workbench's own app used to:
opening a video or a folder of frames, projects side by side, and one library
of every sheet and animation. The last version with its own app (the
`sprite-workbench` command, its projects, library and settings under
`~/.sprite-workbench`) is tagged `sprite-workbench-standalone`.

It is one of the two projects in this repository that depend on the others,
asset-workbench being the second. The chain tools stay standalone;
sprite-workbench consumes their libraries through uv path dependencies, and
records its saves as `workbench-events` (`libs/workbench-events`). What
it adds is the looking: a folder measured once and regrouped while you watch,
every frame's cutout redrawn as the key is tuned, a sheet recomposed for every
layout setting, an animation played at its computed timings before anything is
encoded.

## Setup

```powershell
cd sprite-workbench
uv sync
```

which also builds the tools and libraries it consumes, since the stages import them.
To use the stages, run asset-workbench:

```powershell
cd ../../apps/asset-workbench
uv run asset-workbench
```

## What is in it

- `versions.py` holds a set's **versions** ([ADR 0004](../../docs/adr/0004-frame-set-versions.md)):
  v1 is the set's own folder, and every pick save and edit save makes the next
  one (the newest plus one), a folder `<output_root>/versions/<set>/<n>/` never written again. `versions.json`
  beside them lists each (`n`, `what`, `detail`, `at`, `count`, `by`, `base`) and says which is
  `current` and which one edit works on (`edit_base`). `pick_source` is what pick chooses
  from: what the current version was picked from when it is a pick, so picking again offers
  every frame. Going back is `make_current(n)`: a switch, no version made and the later ones
  kept, so the next save on top of `n` is still the newest plus one. Edit then works on what `n`
  was made on when it was an edit save, else on `n` itself (rows `by: revert` are copies the
  old going back made, before 2026-11-22). An edit save keeps the hand work it was saved with
  (`<n>/.edit/`), and a switch makes edit's cutouts and work `n`'s: its own when it is an edit
  save, else none (an edit save from before 2026-11-23 kept none and is worked on itself), work
  no version keeps (not saved yet, or a pre-2026-11-23 save's) set aside in `cutouts/<set>/.unsaved/<when>/` first. It answers as a host's route does
  (`versions.no_version` for an `n` there is not, then the versions with `n`'s row as `made`),
  the stages re-aimed when it is `Workbench.make_current`; `forget_all` drops
  older ones, all or none (`forget` one): not v1, the current, edit's or the current pick's base
  (`protected`, and `kept_why` says which is which; `versions.keep_this_one`), nor one the host
  says something else holds (`holds`, a `Kept` per version: a sheet, a link; `versions.in_use`),
  and a number is never made again. A host hands its holds to `Workbench.version_holds`, which
  `forget_versions` and the routes ask. `space` says each version's bytes and why it stays, and
  `older(held, holds, keep=N)` which ones a clear-out keeping the newest N removes. A save asked
  to replace (`SaveFlow.edit(replace=True)`, edit's `replace` body field; a host's derive through
  `Workbench.replace_version`) makes the next version as ever, then `Versions.replace` forgets
  the one current before it unless the set keeps it or a hold names it, answering `{n, kept}`
  (ADR 0004, amended 2026-11-24); the new row says `replaced`. `reset`
  forgets every version but v1, for a host whose set's own frames were replaced (frames added
  to it leave the versions be: each is a snapshot of its own). A set
  from before versions is read into them once (`adopt`: its `picked/<set>` as v2, picked from
  v1, its cutouts as v3 when they were current); nothing is deleted. `stored(output_root, name)`
  reads `versions.json` as kept and writes nothing, for a host that only looks.
  A take of the set (a removal, a resize, a normalise: a host's derive) is the next version too,
  `by: derive`, through `derived(folder, what=, mark=)`: the frames written into a
  scratch of their own (`.derive-<id>/`, so two takes at once never share one) are
  moved in, the version becomes edit's base, and unsaved work is set aside first. A set folded
  into another brings every version it has (`folded(other, what=, mark=)`), oldest first and its
  current last: its own frames `by: fold`, the others as they were, their bases renumbered, their
  kept hand work with them; it answers the current's row and each version's number here, and
  `unsaved_work()` says how many frames have hand work it would leave. Every row has a `mark`, its kind in a word
  for a version select: the one stored (an operation's suffix, `nobg`, `32`, `art`, `h64`), else
  `nobg` for an edit save that removed the background, else its `by` (`import`, `pick`, `edit`,
  `back`).
- `remove.py` takes frames out of a set (`remove_frames(workbench, indices, anchors=, replace=)`,
  `SaveFlow.remove_frames`, `POST /edit/remove`): edit's frames but those are copied into the next
  version (`Versions.removed`, `by` `remove`, mark `remove`), and edit works on it. The hand work
  and the anchors are kept by the frames' names, so they carry over as they are and the frames
  after a removed one keep theirs; the removed frames' work, cutouts and marks go. Over an edit
  save (the current is not edit's base) the frames kept are cut out again at once, a second
  version on the first, so the current keeps the hand work. Refused, nothing written, for no
  frame (`frameset.nothing_to_remove`), one the set has not (`frameset.no_such_frame`) and every
  frame (`frameset.last_frame`). Compose's layers made of the set's frames follow them at once
  (`compose.frames_removed`); the saved sheet, packed again, carries its animations by file name
  (`pack.carried_animations`), so nothing shifts by one.
- `chain.py` holds the `Workbench`: which folder each stage reads, where it writes, and the
  re-aiming that follows a save (`versions_of` reads a set's versions, adopting an old set
  first). Pick, pack, animate and compose read the current version; edit reads `edit_base`
  with its kept hand work and writes `cutouts/<set>/`, and `note_saved_edit` copies those
  cutouts in as the next version (`note_saved_picks` does the same for pick's save, written
  first to `versions/<set>/.pick/`), so the hand work is never laid on twice. `note_derived`
  saves a derive's pictures as the next version and `note_folded` copies another set's versions in;
  `operations.version_words` says such a version's words and mark. A sheet is named
  by the workbench (`sheet=`, the set's name by default), never after a version's folder.
- `colours.py` holds a set's colour groups and a recoloured copy of it: sprite-packer's
  `recolour` finds the groups in the frames as they show (the hand work laid on), the table
  is kept beside that work (`.edit/.colours.json`) with the names and locks given to its
  groups, and a **look** (what happens to which group, under a name) can be laid on another
  set. `recolour` is a set operation (`operations.py`).
- `pick.py` holds the pick stage, driving frame-picker's grouping in
  pieces: measure once, regroup under the page's knobs, and turn the
  clicked frames into the manifest `write_selected` writes. Its `skip_blur`
  knob (on unless turned off) is `pick-frames --skip-blur` at the tool's
  margin: a frame blurrier than the frames near it is never suggested. It
  rests while nothing groups, so near-duplicates off suggests every frame.
  `poses(count, loop=, within=)` answers the frames a set number would suggest (`pick-frames
  --count`, one round of a `loop`) without regrouping, for a host that picks for the person (an
  agent's `pick_frames`).
- `cut_list.py` cuts a list of pictures into game pieces with no set, page or game: each through the
  chain of the tools, as a JSON file says (*A list of pictures* below); `cut_list_cli.py` is its
  command.
- `edit.py` holds the edit stage: background-remover's
  `remove_background` keyed per frame for the page's base, and a save
  that keys each frame again under its own knobs, replaces its alpha with
  the page's mask and composites the page's paint, writing the same file
  the command would. A save that carries a size then resizes the whole set
  as one, and a preview answers one frame as that save would write it.
  A frame's hand work is a source (the original, or the key) and a stack
  of layers over it (`layers.py`: a `mask` replaces the alpha under it, a
  `pixels` layer is laid over); the first wire format (`key`, `mask`,
  `paint`) a page sends is read as the stack it stands for, but a kept work
  file is read only at its current version (2): an older one is set aside. What a set can be made by
  (edit, remove background, resize, normalise, recolour, crop, place, warp, sequence, redraw) is a registry (`operations.py`)
  a host's derive reads. The set's layer layout (which layers every frame
  has, in order, shown or hidden) is kept beside the work and lays each
  frame's stack out when cutouts are made (`layers.conform`).
  The hand work itself is kept as the page goes (`work.py`, one file per
  frame in `cutouts/<set>/.edit/`) and a reload picks it up again; a save
  and `composed_set` compose from it, so saving again never writes an
  edited frame back to its source. The cutouts a save replaces are not
  backed up: every save is the set's next version, and any version can be switched back to.
  `composed_set` hands back every frame with the page's hand work, keyed
  and resized, and writes nothing, for a host that makes a new set of them.
  The edit page takes the host's `onDerive(body)` the same way: given one,
  **remove background** and **resize** leave the frames alone and hand it
  the hand work with the key or the size; without it the key lands on the
  page, undoably, and the size is applied at save.
- `resize.py` is edit's resize: pixel snap on the set's one detected grid, a crop to the box
  holding every frame's sprite, and the fit (pad, crop or stretch) at the centre or the feet, with a
  `note` when the scale is not a whole step. The work is frame-sizer's (`frame_sizer.resize`, what
  `size-frames --to` runs); this module re-exports it and says a knob out of range as an `Invalid`.
- `crop.py` is edit's *crop…*: `find` answers every frame's box (the character as `size.py`
  measures it, or every pixel that shows) grown by the room, with their union and the cell, for
  `POST edit/crop/find`; the `crop` operation cuts the composed frames to one box and moves the
  set's anchors with them (`sprite_packer.anchors.moved`), which a version made of the frames
  carries. The pixels are frame-sizer's (`frame_sizer.crop`, `size-frames --crop`); its
  `SizeError` is said as an `Invalid` with the same code.
- `place.py`, `warp.py` and `sequence.py` are three operations a host's derive runs with no button on the page:
  `place` cuts every composed frame to a box of one size at a place of its own and moves the set's
  anchors with it (`frame_placer.place_set`, `place-frames`); `warp` lays them on the floor or a wall of an
  isometric room or pulls their four corners, the anchors going where their pixels went
  (`frame_warper.warp_set`, `warp-frames`); `sequence` takes the frames named, in
  the order named and as often (`frame_sequencer.parse_sequence`, `sequence-frames`), each called
  after its place and then its own name (`003_walk_7`). `order_asked` says an order's frames without
  making them. Each tool's refusal is said as an `Invalid` with the same code.
- `strays.py` is edit's *strays* tab: `find` answers what a background removal left in each composed
  frame (`cleaned_png` one frame without it) for `POST edit/strays`, and the `clean` operation takes
  it out of the frames asked for, but for the finds kept. The work is sprite-cleaner's
  (`sprite_cleaner.clean`, `clean-sprites`); its `CleanError` is said as an `Invalid` with the same
  code. The background's colour, when none is named, is the one that was removed
  (`EditStage.background_of`: the frame's own edge, else the set's first version's, found by the name
  a sequenced frame had before). `speck_size` is the holes' size too unless `hole_size` names one.
- `redraw.py` is edit's *with AI*: `shown` composes frames as the page shows them, to send to a model;
  the `redraw` operation puts the pictures that came back in their frames' places, each fitted to the
  frame's size (`fitted`: snapped when it has a pixel grid, else smooth), the others left as composed.
- `size.py` measures the character in a frame (its alpha's box) and plans a normalise: every frame
  brought to one height with the feet on one line. The work is frame-sizer's (`frame_sizer.size`,
  `size-frames --normalise`); this module hands it a `silhouette` that keys a frame not yet cut with
  background-remover's smooth key, so an uncut frame is measured as a cut would leave it (on a
  magenta or green painted to be keyed by its median and a tolerance of 48, as a model shades it
  towards the corners, read along the top alone when a figure drawn to the waist fills the lower edge;
  on any other ground by the default 12), `told_apart` says whether the box
  found is a figure's or only the whole canvas of a picture not cut, and says
  the tool's `SizeError` as an `Invalid` with the same code.
- `anchors.py` is `anchors.json` beside a set's frames: a pivot, a hurtbox, a hitbox and named
  points per frame, in the frame's own pixels. The file, its checks and what the atlas carries are
  sprite-packer's (`sprite_packer.anchors`, so `pack-sprites` reads what edit writes); this module
  re-exports them and says a mark that does not fit as an `Invalid` with the tool's code. Edit
  writes it beside the cutouts it saves (`anchors` on `save`); pack reads it (`frame_data`) and the
  atlas carries each frame's marks under `data`, a pivot on every frame (the first anchored
  frame's, else the bottom centre).
- `pack.py` wraps sprite-packer's `pack`/`compose`/`write_sheet`; sources
  are loaded once per trim setting and cached, so turning a knob after that
  is pure geometry.
- `animate.py` mirrors `write_animation`'s arithmetic (timing, repeats,
  reverse, boomerang, GIF's hundredths-of-a-second rounding) without
  encoding anything; the page plays the frames at the computed durations
  instead. `SheetStage` does it on a saved sheet's own frames (cut out at their
  atlas boxes) and keeps the sheet's **named animations** in its atlas:
  `store(name, knobs)`, `remove(name)`, and `save` for a preview file of one.
  The `Workbench` has one only once the sheet is saved (`note_saved_sheet`);
  until then `sheet_stage()` raises `NoSheet`.
- `compose.py` is the compose stage: layers attached to points of the open set (a weapon on a
  `hand`). `compose.json` holds them, one per base set; `resolve` works out where every layer
  stands on every composed position (the grip on the point, keys for the frames moved by hand,
  the frames between keys worked out, the layer's own frames lined up with the base's by `fit`,
  `runs`, `once` or `pin`) and `render` draws the frames (`drawn_frames`, which a host makes a
  new set of: the app's *make a set of it*), timed by animate's own stage. The page only draws what `resolve` says, so the maths is in one place. The sets a
  layer may use come from the host (`Layers`: names and folders); alone, there are none. A layer
  may also be made of pictures imported into compose itself (`image:<name>`, kept beside
  `compose.json`, one frame each: `ComposeStage.add_image`), and may use only a window of its
  set's frames (`use: [first, last]`). Its `holds` stretch composed positions to milliseconds
  of their own, in the composed timing only; the sheet's animation keeps its timing.
- `thumbs.py` shrinks frames into the JPEG thumbnails pick's grid, the
  animations' sheet strip and compose's base strip share, serves a frame as
  it is when a browser can read it (`frame_bytes`), and holds the stages'
  caches (`LockedLRU`, a least-recently-used cache safe across request threads).
- `knobs.py` checks the numbers a page's knobs carry (`is_number`, `whole`, `maybe_whole`),
  for pack, animate, edit and compose alike; a bad one is an `Invalid`, never a bare builtin.
- What a name must be to be a file on every system, so a game made on Linux opens on Windows, is
  [workbench-fs](../workbench-fs/README.md)'s (`name_problem`, `same_name`, `portable_part`,
  `portable_name`), which also writes the stages' files whole.
  The stages and asset-workbench check set, sheet and animation names with it, and refuse two
  that differ only by case. `outputs.ignores_case` asks a folder (not the system) whether its
  file system tells case apart, so a save drops stale files by their exact names on Linux.
- `services/saves.py` is the `SaveFlow`: everything after a stage's save,
  the re-aiming, the copy of a finished sheet or preview file
  into a library folder (a sheet packed again, or an animation stored on it, copies
  the sheet over its own earlier library copy, picture and atlas whole; a copy is its
  own when its atlas was packed from this workbench's set, one of its versions or its
  cutouts, and any
  other file of that name is left alone), and the note in the host's activity log.
- `services/extraction.py` is stage zero, `extract_frames`: a video decoded
  into a folder of frames by frame-extractor's `write_frames`, for a host to
  open like any other folder.
- `web/` is the stages' routes on FastAPI, one module per stage, and
  `create_app`, which mounts them in an app of their own.
- Their pages are asset-workbench's, under `ui/static/stages/build/` there (`pick.tsx`,
  `edit/index.tsx`, `pack/pack.tsx` with `animate/animate.tsx`, `compose.tsx`), beside the host that mounts them.

## Output

```
out/
  versions/capture/        the set's versions (v1 is the set's own folder, not copied)
    versions.json          each version, the current one and edit's
    2/                     frame_000018_t0.750s.png, manifest.json (a pick)
    3/                     the cutouts an edit save made, as a version
    .pick/                 pick's save, before it becomes a version
  cutouts/capture/         frame_000018_t0.750s.png, keyed to RGBA (edit's output)
    .edit/                 the edit page's hand work, one file per frame
  sheets/capture.png       the sheet
  sheets/capture.json      the atlas
  anims/capture.walk.gif   a preview file of the sheet's animation `walk`
  anims/capture.walk.json  its manifest
<library>/                 only when the host names a library folder
  sheets/capture-capture.png   copies of every saved sheet, atlas beside
  anims/capture-capture.walk.gif   copies of every saved preview file, manifest beside
```

Each file is written by the tool whose page asked for it, so every manifest
is byte-for-byte what `pick-frames`, `pack-sprites` or `build-animation`
would have written. A hand-picked manifest still calls itself
`"mode": "manual"` and records the grouping under `suggestions`.
`cutouts/` has no manifest (edit's save answers with a summary instead); its
hidden folders are not images, so pack and animate never read them.

## Hosting the stages

A host app mounts the routers and overrides two dependencies: which
workbench is open, and which save flow its saves go through.

```python
from fastapi import FastAPI

from sprite_workbench import STAGE_ROUTERS, SaveFlow, Workbench
from sprite_workbench.web import deps

app = FastAPI()
flow = SaveFlow(
    library_root=lambda: library_folder,  # None: no library copy
    label=lambda workbench: project_name,  # the copy's name prefix
    events=lambda workbench: activity_log,  # anything with .record(event): an EventSink
)
app.dependency_overrides[deps.get_workbench] = lambda: open_workbench
app.dependency_overrides[deps.get_save_flow] = lambda: flow
for router in STAGE_ROUTERS:
    app.include_router(router, prefix="/build")
```

`create_app(workbench, flow)` is the same with nothing around it. A host with
a library of its own subclasses `SaveFlow` and overrides `_record`, which is
handed each finished sheet or preview file and where its library copy landed,
and `_record_animation`, told each animation stored (and the name it had).
The saves that write a file of their own (edit, pack, an animation's preview file) take
`overwrite=True` to replace earlier output for that one call; without it a save over earlier
output is refused with a `FileExistsError`. A pick is the set's next version and an animation
is kept in the sheet's atlas, so neither is ever refused for what it replaces. An edit is a
version too: a host that shows the versions passes `overwrite=True` for every one, as
asset-workbench does.

The pages live in asset-workbench (`ui/static/stages/build/`); they import that app's
controls and preferences store directly. A page remembers its choices under `pick.knobs`
and `pick.view` (zoom, and whether the run-grouping knobs are open; global, every project
shares them), `edit.settings` (brush, background removal, the size the set is saved at, and
which panel section is open, never the tool in hand), `pack.knobs`, and `animate.file` (a
preview file's format and size; an animation's own timing is kept in the sheet). A saved
name the page no longer has, or a value of the wrong type, is ignored.

The host also chooses the theme (`document.documentElement.dataset.theme`)
and loads `style.css`. The pick page takes these optional props: `marks` (a tag
on given frames, `{index: {text, title}}`), `only` (show just these frames),
`Toolbar`, a component drawn at the end of the knob row that is given the
frames and the selection, and `CellAction`, a component drawn in the corner of each frame
and given its `index` and `frame` (a host's own action on one frame). With `onContinue`, a
save goes on to the next stage.

The pick page opens with the suggested frames picked, and while no pick has
been changed by hand a knob turned picks the new suggestions; **back to
suggestions** returns to that. Only a selection made by hand is held across a
reload. The picks sit in a tray along the page's foot, in frame order (the
order they are saved and animated in), played as a loop, with the save.

## As a library

The stages work without any server, each with the same knobs the page sends:

```python
from sprite_workbench import AnimateStage, Workbench

stage = AnimateStage("frames/capture")
plan = stage.plan({"format": "gif", "fps": 8, "repeats": ["3=2"]})
print(plan["order"], plan["effective"], plan["notes"])

workbench = Workbench("frames/capture", output_root="out")
workbench.pick.save([0, 4, 8])
workbench.note_saved_picks()  # the picks are the next version; every stage reads it
workbench.pack.save({}, workbench.sheet_output())
workbench.note_saved_sheet()  # animations are made on the saved sheet
workbench.animate.store("idle", {"frames": [0, 1], "fps": 6})
```

`plan` never writes; `save` is the call that does. `Workbench.state()`
answers with what each stage reads and writes.

Edit's resize works on any list of RGBA frames, sized as one set:

```python
from pathlib import Path
from PIL import Image
from sprite_workbench import resize_set, resize_settings

images = [Image.open(p) for p in sorted(Path("cutouts/fox").glob("*.png"))]
frames, info = resize_set(images, resize_settings({"width": 64, "anchor": "feet"}))
print(info["art_pixel"], info["content"], info["to"])
print(info["note"])
```

```
4 [134, 150] [64, 64]
note: 134×150 to 57×64 is not a whole step, so some pixels come out wider than others; art keeps every pixel even
```

The fox was painted on a 4 px grid, so snapping leaves 160×160 art, and the
trim leaves the 134×150 the sprite covers. No smaller size divides that
evenly, so the note points to `{"art": true}`, which keeps it as it is.

## A list of pictures: cut-list

A game's furniture, signs and people are single pictures, dozens of them, each cut the same way and
each with a size of its own. `cut-list` takes the lot from one JSON file:

```powershell
uv run cut-list art/inn.json
```

```json
{
  "pictures": "pictures",
  "output": "art/inn",
  "trim": true,
  "cut": { "tolerance": 60, "halo_width": 3 },
  "pieces": [
    { "name": "counter", "picture": "80ad936c.png", "size": "304x208" },
    { "name": "people/guest", "size": "x125" },
    { "name": "sacks", "size": 151, "shadows": ["#017401"], "speck_size": 60 },
    { "name": "night", "size": "1216x832", "cut": false, "trim": false }
  ]
}
```

A picture goes through these steps, in this order, by the tools the frame sets go through:

| setting            | step                                                                      | unless told                                      |
| ------------------ | ------------------------------------------------------------------------- | ------------------------------------------------ |
| `cut`              | the background goes (background-remover); `false` cuts nothing            | `halo`, 60, everywhere, the colour read (below)  |
| `inside`           | what is left of it in gaps (sprite-cleaner): `tolerance`, `leftover_size` | 60, 4000                                         |
| `edge`             | what is left of it along the cut                                          | 90, 400                                          |
| `shadows`          | drawn shadows, each a colour or `{"color", "tolerance", "leftover_size"}` | none; 40, 40000                                  |
| `speck_size`       | loose parts of up to so many pixels go with each of those                 | every loose part but the largest                 |
| `trim`, `inset`    | cut to the piece, then pixels off each side                               | not trimmed, 0                                   |
| `size`, `resample` | a width (`512`) or a height (`"x300"`), or both, stretched (`"230x26"`)   | its own, `nearest`                               |

The colour is the median of what lies four pixels in from the top and the bottom
(`background_remover.median_background`), of the top alone with `"sample_from": "top"`, or the one
`color` names. A patch of that colour which belongs to the piece stays only with both
`"cut": {"everywhere": false}` and `"inside": false`: either step alone takes it.

A setting stands at the top for every piece or in a piece for it alone; in `cut`, `inside` and `edge`
a piece changes only what it names. The folders are read from where the file lies. A key the list
does not know, or says twice, is refused, so a misspelt one is not passed over in silence; so is a
setting of a piece that would do nothing (`shadows` of one that is not cut). A `note` may stand at the
top and in a piece.

- The file is checked whole before anything is cut (exit 2): names that are no file names, two pieces
  of one file, a piece that would be written over a picture of the list.
- With `--this-computer` a list that names a folder or a picture on another computer (`//host/share`)
  is refused too; the workbench's `files_cut_list` asks for it, since a list can come from anyone.
- A piece that fails does not stop the others: they are written, it is named, and the exit code is 1.
  That holds for a picture too large for the memory too, which ends the process it is cut in.
- A cut can go wrong and still make a picture, so one that looks it has a `note` and is named at the
  end (`noted`): hardly anything was cut or left, much of its edge is there still, or over a tenth of
  it went as loose parts.
- `--only NAME` (again for more) cuts some, `--keep-steps FOLDER` keeps a picture per step of each,
  `--dry-run` does the work and writes nothing, `--json` answers every piece as data.
- A piece already there is refused unless the list says `"overwrite": true` or `--force` is given.
- Four pieces are cut at a time (`--at-once`), each in a process of its own, which ends when the
  command does. `--minutes` begins no further one after so long and names those left (exit 1); the
  workbench's `files_cut_list` runs it so.

From Python: `cut_list(read_list("inn.json"))`, or `cut_piece(picture, piece)` for one in memory. It
cuts one at a time unless `at_once` says more; a script that does must call it under
`if __name__ == "__main__":`, since each process imports the script anew.

## Tests

```powershell
uv run pytest
```

The suite draws its own frames in code (three shots of noise, mismatched
sizes where a refusal is wanted) and checks each stage's arithmetic, the save
flow, then the routes over HTTP through FastAPI's test client. No network, no
fixtures, no browser required. The pages are exercised in a real browser by
asset-workbench's `tests/e2e/`.
