# sprite-workbench

The chain in a browser. Opens a video or a folder of frames and walks it
through five steps — extract, pick, edit, pack, animate — where the knobs
of `extract-frames`, `pick-frames`, `remove-background`, `pack-sprites`
and `build-animation` can be turned with the result drawn on screen, a
frame can be touched up by hand at its own pixels, and every Save writes
exactly what the command line would have: the same files, the same
manifests. Projects sit side by side as tabs, and a library collects every
sheet and animation saved from any of them. `functional.md` describes all
of this from the user's side; this README is the tour.

It is one of the two projects in this repository that depend on the
others, asset-workbench being the second. The five tools stay standalone;
the workbench is a consumer of their libraries,
mounted on them with uv path dependencies. What it adds is the looking: a
video turned into frames without leaving the browser, a folder measured
once and regrouped while you watch, every frame's cutout redrawn as the key
is tuned, a sheet recomposed for every layout setting, an animation played
at its computed timings before anything is encoded.

## Setup

```powershell
uv sync
```

which also builds the five sibling projects, since the workbench imports
them.

## Usage

```powershell
uv run sprite-workbench frames/capture
uv run sprite-workbench capture.mp4
uv run sprite-workbench
```

serves the workbench on `127.0.0.1` and opens it. A folder is opened as a
project; a video is extracted first — into `frames/<video name>/` beside it
— and the resulting folder opened; with no argument the page starts on the
library, ready for a project to be added.

The page is one project at a time, chosen by a strip of tabs under the
title bar: one per project, a `+` that starts a new one, and a `library`
button that swaps the whole view for the gallery. Across the top of a
project runs a stepper — extract, pick, edit, pack, animate — where a step
that has left something on disk shows a tick instead of its number.

- **extract** — a folder browser. From a video: pick it, optionally a
  start, an end and a frame cap, and `extract & open` writes the frames
  and their manifest and opens them. From a folder: open it as it is, in
  natural order. A project already open just shows where its frames came
  from.
- **pick** — every frame a thumbnail, the run it falls into as a `#group x
  size` badge, the frame each run would give up marked `auto`. Clicking
  picks; Save writes `picked/<name>/` plus its manifest, the same
  hand-picked files `pick-frames` reads.
- **edit** — the key of `remove-background` — colour (or sampled off each
  frame's border), tolerance, soft edge, despill, everywhere — applied to a
  frame or a checked batch, then the frame at its own pixels under a
  restore brush, an eraser, a colour brush and a magic eraser, with undo,
  history and zoom. Save writes `cutouts/<name>/`: keyed frames as the
  command writes them, hand work baked in, untouched frames copied.
- **pack** — the layout knobs of `pack-sprites` — grid or shelf, columns,
  cell, padding, margin, trim, pot, square, background — with the sheet
  recomposed for every setting, an occupancy bar, and Save writing the sheet
  and its atlas. **Pixel snap** puts painted pixel art back on its own grid
  (`pack-sprites --pixel-snap`): the block size found or given, an optional
  shared palette (swatches shown) and keep size, with the first frame drawn
  before and after and the sheet drawn a whole number of times larger.
  **play** beside the preview plays the packed sheet through the atlas the
  save would write (each frame cut at its box and put back at its offset),
  marks the cell playing on a small copy of the sheet and says whether every
  box lies inside it, in packing order.
  Ticking Godot, Aseprite or Unity under **also write, for**
  writes that engine's own file beside them (`pack-sprites --export`), as one
  animation with a name, fps and loop of its own; a library copy gets its
  exports written again for its new name.
- **animate** — the timing knobs of `build-animation` — fps, durations,
  holds, repeats, loop, reverse, boomerang, scale, resample, format — with
  the frames played in the page at the durations the file will store. Under
  the player, the sequence strip shows one tile per played position with a
  `−`/`+` stepper setting how many times each frame plays; Save is the only
  thing that encodes. When the loop jumps where it starts again (the
  `build-animation` loop-seam check), the strip marks the seam and a card
  offers **show the seam**, **play there and back** (boomerang) and **it is
  fine**.

Saving picks re-aims the edit, pack and animate pages at the new folder,
and saving cutouts re-aims pack and animate again, so the chain moves forward
without retyping a path. A `picked/<name>/` or `cutouts/<name>/` left by an
earlier run counts too — the later pages open on it rather than re-reading
frames already thinned or keyed.

Every saved sheet and animation is recorded in the **library**: a gallery
across projects, sortable by date, name, dimensions or file size, filtered
by format and searched by name, with a card marked `missing` once its file
has gone. Removing a card, like closing a project tab, only forgets the
entry; nothing on disk is touched.

The gear beside the library's search field opens the settings, which can
give the library a folder of its own. When one is set, every pack and
animate save is copied into it — `sheets/<project>-<name>.png`,
`anims/<project>-<name>.<gif|png|webp>`, atlas and manifest beside — and
the library's index moves in with them as `library.json`, so the folder
and its index travel as one whole: move it, back it up, point another
machine's workbench at it. Entries recorded inside hold their paths
relative to the folder's root, so it can be relocated without a single
entry going stale. A save whose name is already taken in the library is
not refused — the project's own copy is written and a note says the
library already has one.

Everything the workbench persists lives in `~/.sprite-workbench/` —
`projects.json`, `settings.json`, and the library index while no library
folder is set. `SPRITE_WORKBENCH_HOME` moves it. A library folder inside a
git-tracked project will show `library.json` and the copies in diffs; the
index is written with sorted keys so it churns as little as it can.

Some variations:

```powershell
# open straight onto the animation page
uv run sprite-workbench frames/capture --stage animate

# six seconds of a video, at most fifty frames, into a folder of your choosing
uv run sprite-workbench capture.mp4 --start 12 --end 18 --max-frames 50 -o frames/capture

# keep the workbench's writing in one place, on a pinned port, headless
uv run sprite-workbench frames/capture -o out --port 31287 --no-browser
```

Everything lands under the output root (default `out/`), with the names the
command line chain uses: `out/picked/capture/`, `out/cutouts/capture/`,
`out/sheets/capture.png` and `out/anims/capture.gif`, `.png` (apng) or
`.webp`. Running the commands themselves would produce the same files.

A save that would overwrite earlier output is refused until the workbench is
restarted with `--force` — the same refusal every tool in the chain makes,
and the one extraction makes for a non-empty frames folder.

## Examples

[`examples/`](examples/README.md) drives one session over HTTP — the same
endpoints the pages use — and shows what each save printed and wrote.
`pwsh examples/run.ps1` or `bash examples/run.sh` runs the lot.

## How it works

The library comes first and the page sits on top:

- `chain.py` holds the `Workbench`: which folder each stage reads, where it
  writes, and the re-aiming that follows a pick or edit save.
- `pick.py` holds the pick stage, driving frame-picker's grouping in
  pieces — measure once, regroup under the page's knobs, and turn the
  clicked frames into the manifest `write_selected` writes.
- `edit.py` holds the edit stage: background-remover's
  `remove_background` keyed per frame for the page's base, and a save
  that keys each frame again under its own knobs, replaces its alpha with
  the page's mask and composites the page's paint, writing the same file
  the command would.
- `pack.py` wraps sprite-packer's `pack`/`compose`/`write_sheet`; sources
  are loaded once per trim setting and cached, so turning a knob after that
  is pure geometry.
- `animate.py` mirrors `write_animation`'s arithmetic — timing, repeats,
  reverse, boomerang, GIF's hundredths-of-a-second rounding — without
  encoding anything; the page plays the frames at the computed durations
  instead.
- `thumbs.py` shrinks frames into the JPEG thumbnails pick's grid and
  animate's sequence strip share.
- Extraction has no stage of its own: it is one call to frame-extractor's
  `write_frames`, from the command line or from the page's extract step,
  and the folder it leaves is opened like any other.
- `projects.py`, `gallery.py` and `settings.py` keep the three files that
  outlive a session, all in `~/.sprite-workbench/`: the projects added
  from the page, the settings (where the library folder is, the default
  output root, whether a browser opens), and the library index — which
  lives as `library.json` inside the library folder when one is set,
  beside the very files it describes. A folder given on the command line
  is never written to any of them.
- `server.py` only binds, serves and stops. The answering is `web/` — one
  module of routes per surface, on FastAPI and pydantic bodies — over
  `services/`: the registry of open projects, the library and its
  settings, the copy into the library that follows a pack or animate
  save, video extraction, the thumbnail cache, the save flows and the
  progress board a long request reports to while the page polls it.
  uvicorn serves it on `127.0.0.1`, and nothing leaves the machine: no
  external assets, and frames are served by their position in the folder
  rather than by path.

The page itself is [Preact](https://preactjs.com) with
[htm](https://github.com/developit/htm), vendored under
`src/sprite_workbench/ui/static/vendor/` — about 16KB of MIT-licensed
JavaScript, no build step, no node, nothing fetched at run time. Native ES
modules are served as-is; an import map in `index.html` is the only wiring.

## Options

| flag              | default                                        |                                                                                                      |
| ----------------- | ---------------------------------------------- | ---------------------------------------------------------------------------------------------------- |
| `input`           | —                                              | a folder of frames, or a video to extract them from first; omit to open straight into the library    |
| `-o, --output`    | the `default_output_root` setting, else `out/` | folder the chain writes into; for a video `input`, where the extracted frames land instead           |
| `--stage`         | `pick`                                         | which page to open on: `pick`, `edit`, `pack` or `animate`                                           |
| `--port`          | `0`                                            | port to serve on; `0` takes a free one                                                               |
| `--no-browser`    | the `open_browser` setting, else off           | do not open a browser                                                                                |
| `-r, --recursive` | off                                            | also read subfolders                                                                                 |
| `--sort`          | `natural`                                      | `natural`, `name`, `mtime` or `none`                                                                 |
| `--force`         | off                                            | let the stages write over earlier output, and a video `input` extract into a non-empty frames folder |
| `--start`         | —                                              | video `input` only: skip to this time, in seconds                                                    |
| `--end`           | —                                              | video `input` only: stop at this time, in seconds                                                    |
| `--max-frames`    | —                                              | video `input` only: stop after extracting this many frames                                           |

## Output

```
frames/capture/            frame_000018_t0.750s.png, ..., manifest.json   (a video input)
out/
  picked/capture/          frame_000018_t0.750s.png, manifest.json
  cutouts/capture/         frame_000018_t0.750s.png, keyed to RGBA
  sheets/capture.png       the sheet
  sheets/capture.json      the atlas
  anims/capture.gif        the animation
  anims/capture.json       its manifest
<library>/                 only when the settings give the library a folder
  library.json             its index, beside what it describes
  sheets/capture-capture.png   copies of every saved sheet, atlas beside
  anims/capture-capture.gif    copies of every saved animation, manifest beside
```

Each save is also noted in `<output root>/events.json` (`picked`, `cutout`,
`packed`, `animated`; the newest 200), the same shape asset-workbench's
activity log uses. A host that embeds the stages hands `SaveFlow` its own log
instead, and may pass `overwrite=True` to a single save to replace earlier
output without restarting with `--force`. A host page can also set
`window.SPRITE_EXTRA_HEADERS` (headers added to every write) and
`window.SPRITE_ON_EXISTS(message)`, which `ui/static/api.js` calls when a save is
refused with "already exists": resolve it true and the same save is sent again
with `X-Overwrite: 1`, false and the refusal stands. Neither is set when this is
the whole page. A host can also hand the pick page three optional props: `marks`
(a tag on given frames, `{index: {text, title}}`), `only` (show just these
frames), and `Toolbar`, a component drawn above the grid that is given the
frames and the selection.

Each file is written by the tool whose page asked for it, so every manifest
is byte-for-byte what `extract-frames`, `pick-frames`, `pack-sprites` or
`build-animation` would have written. A hand-picked manifest still calls
itself `"mode": "manual"` and records the grouping under `suggestions`.
`remove-background` keeps no manifest, so `cutouts/` has none either.

## As a library

```python
from sprite_workbench import Workbench, serve_workbench

workbench = Workbench("frames/capture")
serve_workbench(workbench)
```

`Workbench` builds the four stages and answers `state()` with what each
reads and writes; `note_saved_picks()` and `note_saved_edit()` re-aim the
later stages, as the page's saves do. `serve_workbench()` with no
workbench starts on the library, and both it and `workbench_server` —
which hands back the server unstarted, for embedding or testing — take
`projects_path`, `gallery_path` and `settings_path` to keep the persisted
files somewhere else. (`gallery_path` is where the library index lives
while no library folder is set; once one is, the index follows it into
the folder.) The stages (`PickStage`, `EditStage`, `PackStage`,
`AnimateStage`) are importable on their own, each with the same knobs the
page sends:

```python
from sprite_workbench import AnimateStage

stage = AnimateStage("frames/capture")
plan = stage.plan({"format": "gif", "fps": 8, "repeats": ["3=2"]})
print(plan["order"], plan["effective"], plan["notes"])
```

`plan` never writes; `save` is the call that does.

## Tests

```powershell
uv run pytest
```

The suite draws its own frames in code — three shots of noise, mismatched
sizes where a refusal is wanted, a tiny silent mp4 encoded on the fly for
extraction — and checks each stage's arithmetic, then the server over real
HTTP on a port the machine picks, then the command as a subprocess like the
rest. No network, no fixtures, no browser required.
