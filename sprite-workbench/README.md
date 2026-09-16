# sprite-workbench

The chain in a browser. Opens a folder of frames and serves three pages —
pick, pack, animate — where the knobs of `pick-frames`, `pack-sprites`
and `build-animation` can be turned with the result drawn on screen, and
every Save writes exactly what the command line would have: the same files,
the same manifests.

It is the one project in this repository that depends on the others. The
three tools stay standalone; the workbench is a consumer of their libraries,
mounted on them with uv path dependencies. What it adds is the looking: a
folder measured once and regrouped while you watch, a sheet recomposed for
every layout setting, an animation played at its computed timings before
anything is encoded.

## Setup

```powershell
uv sync
```

which also builds the three sibling projects, since the workbench imports
them.

## Usage

```powershell
uv run sprite-workbench frames/capture
```

serves the workbench on `127.0.0.1` and opens it. The three pages:

- **pick** — every frame a thumbnail, the run it falls into as a `#group x
  size` badge, the frame each run would give up marked `auto`. Clicking
  picks; Save writes `picked/<name>/` plus its manifest, the same
  hand-picked files `pick-frames` reads.
- **pack** — the layout knobs of `pack-sprites` — grid or shelf, columns,
  cell, padding, margin, trim, pot, square, background — with the sheet
  recomposed for every setting, an occupancy bar, and Save writing the sheet
  and its atlas.
- **animate** — the timing knobs of `build-animation` — fps, durations,
  holds, repeats, loop, reverse, boomerang, scale, resample, format — with
  the frames played in the page at the durations the file will store. Under
  the player, the sequence strip shows one tile per played position with a
  `−`/`+` stepper setting how many times each frame plays; Save is the only
  thing that encodes.

Saving picks re-aims the pack and animate pages at the new folder, so the
chain moves forward without retyping a path. A `picked/<name>/` left by an
earlier run counts too — the later pages open on it rather than re-reading
frames already thinned.

Some variations:

```powershell
# open straight onto the animation page
uv run sprite-workbench frames/capture --stage animate

# keep the workbench's writing in one place, on a pinned port, headless
uv run sprite-workbench frames/capture -o out --port 31287 --no-browser
```

Everything lands under the output root (default `out/`), with the names the
command line chain uses: `out/picked/capture/`, `out/sheets/capture.png` and
`out/anims/capture.gif`, `.png` (apng) or `.webp`. Running the commands
themselves would produce the same files.

A save that would overwrite earlier output is refused until the workbench is
restarted with `--force` — the same refusal every tool in the chain makes.

## Examples

[`examples/`](examples/README.md) drives one session over HTTP — the same
endpoints the pages use — and shows what each save printed and wrote.
`pwsh examples/run.ps1` or `bash examples/run.sh` runs the lot.

## How it works

The library comes first and the page sits on top:

- `chain.py` holds the `Workbench`: which folder each stage reads, where it
  writes, and the re-aiming that follows a pick save.
- `pick.py` holds the pick stage, driving frame-picker's grouping in
  pieces — measure once, regroup under the page's knobs, and turn the
  clicked frames into the manifest `write_selected` writes.
- `pack.py` wraps sprite-packer's `pack`/`compose`/`write_sheet`; sources
  are loaded once per trim setting and cached, so turning a knob after that
  is pure geometry.
- `animate.py` mirrors `write_animation`'s arithmetic — timing, repeats,
  reverse, boomerang, GIF's hundredths-of-a-second rounding — without
  encoding anything; the page plays the frames at the computed durations
  instead.
- `thumbs.py` shrinks frames into the JPEG thumbnails pick's grid and
  animate's sequence strip share.
- `server.py` only binds, serves and stops. The answering is `web/` — one
  module of routes per surface, on FastAPI and pydantic bodies — over
  `services/`: the Registry, the gallery, video extraction, the thumbnail
  cache and the save flows. uvicorn serves it on `127.0.0.1`, and nothing
  leaves the machine: no external assets, and frames are served by their
  position in the folder rather than by path.

The page itself is [Preact](https://preactjs.com) with
[htm](https://github.com/developit/htm), vendored under
`src/sprite_workbench/ui/static/vendor/` — about 16KB of MIT-licensed
JavaScript, no build step, no node, nothing fetched at run time. Native ES
modules are served as-is; an import map in `index.html` is the only wiring.

## Options

| flag             | default |                                                       |
| ---------------- | ------- | ----------------------------------------------------- |
| `input`          | —       | the folder of frames                                  |
| `-o, --output`   | `out/`  | folder the chain writes into                          |
| `--stage`        | `pick`  | which page to open on: `pick`, `pack` or `animate`    |
| `--port`         | `0`     | port to serve on; `0` takes a free one                |
| `--no-browser`   | off     | do not open a browser                                 |
| `-r, --recursive`| off     | also read subfolders                                  |
| `--sort`         | `natural` | `natural`, `name`, `mtime` or `none`                |
| `--force`        | off     | let the stages write over earlier output              |

## Output

```
out/
  picked/capture/          frame_000018_t0.750s.png, manifest.json
  sheets/capture.png       the sheet
  sheets/capture.json      the atlas
  anims/capture.gif        the animation
  anims/capture.json       its manifest
```

Each file is written by the tool whose page asked for it, so every manifest
is byte-for-byte what `pick-frames`, `pack-sprites` or `build-animation`
would have written. A hand-picked manifest still calls itself
`"mode": "manual"` and records the grouping under `suggestions`.

## As a library

```python
from sprite_workbench import Workbench, serve_workbench

workbench = Workbench("frames/capture")
serve_workbench(workbench)
```

`Workbench` builds the three stages and answers `state()` with what each
reads and writes; `note_saved_picks()` re-aims the later stages, as the
page's save does. `workbench_server` hands back the server unstarted, for
embedding or testing. The stages (`PickStage`, `PackStage`, `AnimateStage`)
are importable on their own, each with the same knobs the page sends:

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
sizes where a refusal is wanted — and checks each stage's arithmetic, then
the server over real HTTP on a port the machine picks, then the command as a
subprocess like the rest. No network, no fixtures, no browser required.
