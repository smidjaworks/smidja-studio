# sprite-workbench

The build stages a browser host runs: pick, edit, pack (the sheet, with its named
animations) and compose, each a page where the knobs of `pick-frames`, `remove-background`, `pack-sprites`
and `build-animation` can be turned with the result drawn on screen, a frame
can be touched up by hand at its own pixels, and every save writes exactly
what the command line would have: the same files, the same manifests.

It is a library now, not an app. asset-workbench mounts these stages for the
build half of its flow, and it does what sprite-workbench's own app used to:
opening a video or a folder of frames, projects side by side, and one library
of every sheet and animation. The last version with its own app (the
`sprite-workbench` command, its projects, library and settings under
`~/.sprite-workbench`) is tagged `sprite-workbench-standalone`;
asset-workbench copies that saved state in the first time it starts.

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

which also builds the five sibling projects, since the stages import them.
To use the stages, run asset-workbench:

```powershell
cd ../../apps/asset-workbench
uv run asset-workbench
```

## What is in it

- `chain.py` holds the `Workbench`: which folder each stage reads, where it
  writes, and the re-aiming that follows a pick or edit save.
- `pick.py` holds the pick stage, driving frame-picker's grouping in
  pieces: measure once, regroup under the page's knobs, and turn the
  clicked frames into the manifest `write_selected` writes.
- `edit.py` holds the edit stage: background-remover's
  `remove_background` keyed per frame for the page's base, and a save
  that keys each frame again under its own knobs, replaces its alpha with
  the page's mask and composites the page's paint, writing the same file
  the command would. A save that carries a size then resizes the whole set
  as one, and a preview answers one frame as that save would write it.
  A frame's hand work is a source (the original, or the key) and a stack
  of layers over it (`layers.py`: a `mask` replaces the alpha under it, a
  `pixels` layer is laid over); the first wire format (`key`, `mask`,
  `paint`) is read as the stack it stands for. What a set can be made by
  (remove background, resize, normalise) is a registry (`operations.py`)
  a host's derive reads. The set's layer layout (which layers every frame
  has, in order, shown or hidden) is kept beside the work and lays each
  frame's stack out when cutouts are made (`layers.conform`).
  The hand work itself is kept as the page goes (`work.py`, one file per
  frame in `cutouts/<set>/.edit/`) and a reload picks it up again; a save
  and `composed_set` compose from it, so saving again never writes an
  edited frame back to its source, and the cutouts a save replaces are
  copied to `.previous/` first.
  `composed_set` hands back every frame with the page's hand work, keyed
  and resized, and writes nothing, for a host that makes a new set of them.
  The edit page takes the host's `onDerive(body)` the same way: given one,
  **remove background** and **resize** leave the frames alone and hand it
  the hand work with the key or the size; without it the key lands on the
  page, undoably, and the size is applied at save.
  `composed_set` hands back every frame with the page's hand work, keyed
  and resized, and writes nothing, for a host that makes a new set of them.
  The edit page takes the host's `onDerive(body)` the same way: given one,
  **remove background** and **resize** leave the frames alone and hand it
  the hand work with the key or the size; without it the key lands on the
  page, undoably, and the size is applied at save.
- `resize.py` is edit's resize: sprite-packer's pixel snap on the set's
  one detected grid, a crop to the box holding every frame's sprite, and the
  fit (pad, crop or stretch) at the centre or the feet, with a `note` when
  the scale is not a whole step.
- `size.py` measures the character in a frame (its alpha's box) and plans a normalise: every frame
  brought to one height with the feet on one line.
- `anchors.py` is `anchors.json` beside a set's frames (a box is a rectangle `[x, y, w, h]`, an
  ellipse or capsule in a box, or a polygon outline of up to 64 corners, concave allowed): a pivot, a hurtbox, a hitbox and named points
  per frame, in the frame's own pixels. Edit writes it beside the cutouts it saves (`anchors` on
  `save`); pack reads it (`frame_data`) and the atlas carries each frame's marks under `data`, a
  pivot on every frame (the first anchored frame's, else the bottom centre).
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
  `runs`, `once` or `pin`) and `render` draws the frames, which animate's own stage then times
  and encodes. The page only draws what `resolve` says, so the maths is in one place. The sets a
  layer may use come from the host (`Layers`: names and folders); alone, there are none. A layer
  may also be made of pictures imported into compose itself (`image:<name>`, kept beside
  `compose.json`, one frame each: `ComposeStage.add_image`), and may use only a window of its
  set's frames (`use: [first, last]`). Its `holds` stretch composed positions to milliseconds
  of their own, in the composed file only; the sheet's animation keeps its timing.
- `thumbs.py` shrinks frames into the JPEG thumbnails pick's grid and
  the animations' sheet strip share.
- `services/saves.py` is the `SaveFlow`: everything after a stage's save,
  the re-aiming, the copy of a finished sheet or preview file into a library
  folder (an animation stored on the sheet refreshes the library's copy of the
  sheet), and the note in the host's activity log.
- `services/extraction.py` is stage zero, `extract_frames`: a video decoded
  into a folder of frames by frame-extractor's `write_frames`, for a host to
  open like any other folder.
- `web/` is the stages' routes on FastAPI, one module per stage, and
  `create_app`, which mounts them in an app of their own.
- `ui/static/` is their pages: [Preact](https://preactjs.com) with
  [htm](https://github.com/developit/htm), vendored under `vendor/`, native
  ES modules with no build step. `stages/pick.js`, `stages/edit/index.js` and
  `stages/pack.js` each export one stage's page (pack's takes `startView`,
  `"animations"` to open on the sheet's animations, `stages/animate.js`), and
  `stages/compose.js` (with `compose_player.js`, `compose_timeline.js`, `compose_inspector.js`,
  `compose_sources.js`, `compose_strip.js` and the pure `compose_model.js`) the compose page. It
  takes an optional `Gallery` component from the host for the source drawer's gallery tab.

## Output

```
out/
  picked/capture/          frame_000018_t0.750s.png, manifest.json
  cutouts/capture/         frame_000018_t0.750s.png, keyed to RGBA
    .edit/                 the edit page's hand work, one file per frame
    .previous/             the cutouts the last save replaced
  sheets/capture.png       the sheet
  sheets/capture.json      the atlas
  anims/capture.gif        the animation
  anims/capture.json       its manifest
<library>/                 only when the host names a library folder
  sheets/capture-capture.png   copies of every saved sheet, atlas beside
  anims/capture-capture.gif    copies of every saved animation, manifest beside
```

Each file is written by the tool whose page asked for it, so every manifest
is byte-for-byte what `pick-frames`, `pack-sprites` or `build-animation`
would have written. A hand-picked manifest still calls itself
`"mode": "manual"` and records the grouping under `suggestions`.
`remove-background` keeps no manifest, so `cutouts/` has none either; its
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
    library_root=lambda: library_folder,       # None: no library copy
    label=lambda workbench: project_name,      # the copy's name prefix
    events=lambda workbench: activity_log,     # anything with .record(event): an EventSink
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
Every save takes `overwrite=True` to replace earlier output for that one call;
without it a save over earlier output is refused with a `FileExistsError`.

The pages are served from `ui/static/` as they are. Before importing one, the
host page sets:

- `window.SPRITE_BUILD_BASE`: the prefix the routers are mounted under (say
  `"/build"`).
- `window.SPRITE_EXTRA_HEADERS`: headers added to every write (optional).
- `window.SPRITE_ON_EXISTS(message)`: called when a save is refused with
  "already exists". Resolve it true and the same save is sent again with
  `X-Overwrite: 1`, false and the refusal stands (optional).
- `window.SPRITE_PREF_STORE`: `{get(key, {global}), set(key, value, {global})}`, where the pages
  remember their choices across reloads (optional); `global` marks a choice of how things are
  looked at, which every project shares. They ask for `pick.knobs`
  and `pick.view` (zoom, and whether the run-grouping knobs are open; global),
  `edit.settings` (brush, background removal, the size the set is saved at,
  and which panel section is open, never the tool in hand), `pack.knobs`, and `animate.file` (a
  preview file's format and size; an animation's own timing is kept in the sheet). A saved name
  the page no longer has, or a value of the wrong type, is ignored. Without
  a store every page starts on its defaults.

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
workbench.note_saved_picks()        # edit and pack now read the picks
workbench.pack.save({}, workbench.sheet_output())
workbench.note_saved_sheet()        # animations are made on the saved sheet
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

## Tests

```powershell
uv run pytest
```

The suite draws its own frames in code (three shots of noise, mismatched
sizes where a refusal is wanted) and checks each stage's arithmetic, the save
flow, then the routes over HTTP through FastAPI's test client. No network, no
fixtures, no browser required. The pages are exercised in a real browser by
asset-workbench's `tests/e2e/`.
