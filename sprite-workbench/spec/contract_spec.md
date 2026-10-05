# sprite-workbench — specification

What sprite-workbench must do, and the rules it must keep, stated so the
module could be built from this document alone. The README is the tour,
`functional_spec.md` says what the tool does for the person using it, and this
is the contract. The five sibling tools — frame-extractor,
frame-picker, background-remover, sprite-packer, animation-builder — are
assumed to exist and to be importable; their libraries are the engine, and
this module is a consumer of them and nothing more.

## Purpose and role

The chain in a browser. sprite-workbench opens a folder of frames and
serves four pages — pick, edit, pack, animate — where the knobs of
`pick-frames`, `remove-background`, `pack-sprites` and `build-animation`
can be turned with the result drawn on screen, and where a frame can be
touched up by hand at its own pixels before it is packed.

It is the one project in the repository that depends on the others: the
sibling tools are mounted as editable uv path sources, stay standalone,
and know nothing about it. What the workbench adds is the looking — a
video turned into frames without leaving the browser, a folder measured
once and regrouped while you watch, every frame's cutout redrawn as the
key is tuned, a sheet recomposed for every layout setting, an animation
played at its computed timings before anything is encoded. Saves add no
semantics: every Save writes exactly what the command line would have, the
same files under the same names, the same manifests, byte for byte — and
where the command writes no manifest (`remove-background`), neither does
the workbench.

A save that would overwrite earlier output is refused until the process
is restarted with `--force` — the same refusal every tool in the chain
makes.

## Project layout and dependencies

Hatchling build, console script `sprite-workbench =
sprite_workbench.cli:main`, Python 3.11, `[tool.uv] native-tls = true`
(kept, with its comment: the machine sits behind a TLS-inspecting proxy).
The path sources point at `../frame-extractor`, `../frame-picker`,
`../background-remover`, `../sprite-packer` and `../animation-builder`,
all editable. No other cross-dependency is wanted, and the siblings must
never import this package.

```
src/sprite_workbench/
  __init__.py     re-exports the public API
  chain.py        the Workbench: which folder each stage reads, where it writes
  pick.py         the pick stage
  edit.py         the edit stage: background-remover's key, per frame, and
                  the page's mask and paint baked into the cutouts
  pack.py         the pack stage, plus the parsing animate and edit reuse
  animate.py      the animate stage
  thumbs.py       the JPEG thumbnails pick's grid and animate's strip share
  server.py       binds, serves and stops: a uvicorn server behind the old
                  workbench_server/serve_workbench front
  web/            the routes, one module per surface, on FastAPI
  services/       the work the routes call: registry, gallery, settings,
                  the copy into the library, extraction, the thumbnail
                  cache, the save flows, the progress board
  projects.py     the persisted projects.json: load, save, add an entry
  gallery.py      the persisted library index (library.json): load, save,
                  record a save, resolve and merge its entries
  settings.py     the workbench home and the persisted settings.json:
                  load, save, and the defaults a setting stands in for
  cli.py          argument parsing, progress, save reporting
  ui/static/      the page: index.html, app.js, api.js, chrome.js, components.js, stages/, vendor/
```

The sibling-library surface each stage is allowed to touch:

| stage   | imports                                                                                                                                                                                                                                                                                                         |
| ------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| extract | `frame_extractor.extract.write_frames` — called from `services/extraction.py`/`cli.py`, no stage object of its own                                                                                                                                                                                              |
| pick    | `frame_picker.images.find_images`; `frame_picker.metrics` (`FrameStats`, `stats_for`); `frame_picker.pick` (`PICKS`, `Pick`, `group_frames`, `picks_from_runs`, `uniqueness_from_flags`, `write_selected`); `frame_picker.unique` (`DEFAULT_THRESHOLD`, `DEFAULT_SCENE_THRESHOLD`, `Uniqueness`)                |
| edit    | `background_remover` (`Cutout`, `parse_color`, `remove_background`, `sample_background`); `background_remover.mask.DEFAULT_TOLERANCE`; `frame_picker.images.find_images` for the frame order                                                                                                                    |
| pack    | `sprite_packer` (`Source`, `build_atlas`, `compose`, `find_images`, `load`, `pack`, `write_sheet`); `sprite_packer.layout.DEFAULT_MAX_WIDTH`                                                                                                                                                                    |
| animate | `animation_builder` (`find_images`, `frame_durations`, `parse_durations`, `parse_hold`, `parse_repeat`, `quantize_gif`, `repeat_counts`, `target_size`, `write_animation`); `animation_builder.animate` (`DEFAULT_COLORS`, `DEFAULT_QUALITY`, `FORMATS`, `WEBP_MAX_SIDE`); `animation_builder.frames.RESAMPLES` |

The library comes first and the page sits on top: `cli.py` parses
arguments and reports, holding no logic of its own, and the module stays
importable as well as runnable.

## The chain model

`Workbench(folder, *, output_root="out", recursive=False, sort="natural",
force=False, on_progress=None)` builds the four stages and owns the
hand-off between them.

- `name` is the resolved input folder's name. Pick writes to
  `<output_root>/picked/<name>/`; edit writes to
  `<output_root>/cutouts/<name>/`.
- At construction, if that picked folder already exists and is not empty,
  the edit, pack and animate stages read it instead of the raw input —
  a folder left by an earlier run counts, so the later pages open on
  frames already thinned rather than re-reading the originals. If the
  cutouts folder exists and is not empty too, pack and animate read that
  instead, ahead of the picks it was cut from; edit still reads the
  picks.
- `note_saved_picks()` rebuilds the edit, pack and animate stages on
  the pick stage's output, which is what a pick save from the page
  triggers; `note_saved_edit()` rebuilds pack and animate on the
  edit stage's output, after an edit save. The latest save wins,
  which is the chain's own order.
- `sheet_output()` is `<output_root>/sheets/<pack folder name>.png`;
  `anim_output(fmt)` is `<output_root>/anims/<animate folder
  name><suffix>` where suffix is `.gif`, `.png` (apng) or `.webp`.
- `state()` answers what the page sees: the input, the output root, and
  per stage the folder it reads, where it writes (pick, edit and
  pack), and how many frames it holds.

The recursive and sort settings given to the Workbench apply to every
stage; natural sort is the default, as everywhere in the chain.

## The pick stage

`PickStage(folder, *, output, ...)` measures the folder once and holds
the measurements for the rest of the session. Every frame is opened
exactly once, at construction, and grouped as it goes — the same pipeline
`pick-frames` runs, in pieces — with the progress callback fed as frames
are measured. `regroup()` rebuilds the runs from the stats already held,
never touching disk again, which is what makes retuning a threshold in
the page instant. The stage is thread-safe (an RLock around the shared
state), since the server serves each request on its own thread.

Knobs, all regroupable:

| knob              | default                |                                   |
| ----------------- | ---------------------- | --------------------------------- |
| `unique`          | `True`                 | group near-duplicates at all      |
| `threshold`       | frame-picker's default | how different neighbours must be  |
| `compare`         | `"last"`               | what a frame is compared against  |
| `scenes`          | `False`                | cut on hard scene changes too     |
| `scene_threshold` | frame-picker's default | how hard a cut must be            |
| `pick`            | `"first"`              | which frame of a run is suggested |

`payload()` is the folder as the page sees it: the folder, the count, the
knobs in force, and one entry per frame — index, name, sharpness rounded
to 0.1, the run it falls into, that run's size, and whether it is the
suggested pick.

Serving:

- `thumbnail(index, width)` — a JPEG (quality 80, bilinear) of one frame,
  width clamped to 48–640 (default 320), cached by frame and width in an
  LRU of 512 entries. Alpha is flattened over white before shrinking, so
  a folder of cutouts shows its silhouettes instead of a black rectangle.
  The flattening and the shrinking live in `thumbs.py`, one implementation
  shared with the animate stage's strip.
- `frame_bytes(index)` — the full-size frame for the lightbox, served raw
  when the suffix is one a browser decodes (`.png`, `.jpg`, `.jpeg`,
  `.webp`, `.gif`, `.bmp`) and re-encoded as PNG otherwise (TIFF, TGA,
  and friends count as frames but not as anything a browser can show).

`save(indices)` copies the clicked frames into the output folder and
writes the manifest through frame-picker's `write_selected`:

- each index must be an int (bools rejected — `True` would silently read
  as frame 1) in range; duplicates collapse; the picks carry the run and
  run size in force at the moment of saving;
- the manifest says `"mode": "manual"` and records the grouping under
  `settings.suggestions` — honest about what it was, which is advice, not
  the deciding hand — with `frames_found` the measured count;
- a non-empty output folder is a `FileExistsError` unless the stage was
  built with force.

## The edit stage

`EditStage(folder, *, output, recursive, sort, force)` finds its
images once, in the chain's order. Nothing is keyed until a preview asks
for it: each preview opens one frame and keys it at full size with
background-remover's `remove_background`. The page then works on that
keyed frame by hand, and the save takes the key's knobs and the hand work
together. The stage is thread-safe (an RLock around its cache).

Key knobs, all previewable:

| knob         | default                      | rule                                                                                                                              |
| ------------ | ---------------------------- | --------------------------------------------------------------------------------------------------------------------------------- |
| `color`      | empty                        | empty samples each frame's own border (`sample_background`); otherwise background-remover's colour grammar: hex, name, or `r,g,b` |
| `tolerance`  | background-remover's default | whole number ≥ 0                                                                                                                  |
| `soft`       | `0`                          | whole number ≥ 0                                                                                                                  |
| `despill`    | off                          | take the key colour out of faded edge pixels                                                                                      |
| `everywhere` | off                          | `edges = not everywhere`: take every matching pixel, not only those reachable from the border                                     |
| `border`     | `1`                          | whole number ≥ 1, how deep to sample from                                                                                         |

The whole-number checking is `pack.py`'s, imported — one implementation.

- `payload()` — the folder, the count, and one entry per frame (index,
  name).
- `source_png(index, width=None)` — the original frame as an **RGBA
  PNG**, since transparency is the point of the picture, shrunk to
  `width` (clamped 48–640, bilinear) when asked. Cached by frame and width
  in an LRU of 512 entries: the originals never change under a session.
- `cutout(index, knobs)` / `frame_png(index, knobs)` — the keyed frame at
  full size, as a `Cutout` or as PNG. Not cached: it is the page's base for
  hand work, asked for once per "remove background".
- `decode_edits(frames)` — the page's per-frame edits, checked and
  decoded, never writing. `frames` maps a frame index (an int, or the
  string JSON keys arrive as) to `{"key": knobs | None, "mask": data URL |
  None, "paint": data URL | None}`. A layer is a `data:image/png;base64,`
  URL of at most 16 MiB whose PNG is exactly the frame's size; the mask's
  alpha channel is the alpha the frame ends up with, the paint is RGBA
  composited over it. Every complaint is a `ValueError` naming the frame
  and the layer — not a PNG data URL, too large, not valid base64, not a
  PNG, could not be read, `mask for frame 3 is 32x32; the frame is 64x64`,
  `no frame 12 to edit` — including PIL's own failure to read a broken
  PNG, which would otherwise surface as the disk's complaint.
- `save(frames)` — every frame written into the output as
  `<stem>.png`, the name `remove-background` gives it. A frame with a key
  is keyed by the same library call the preview used, under its own knobs,
  and saved with the same call the command makes, so a keyed frame with no
  hand work is what the command writes. The mask then replaces its alpha
  and the paint goes over it. A frame the page never touched is written as
  an RGBA copy of the original, so the folder is whole for pack and
  animate. A non-empty output folder is a `FileExistsError` unless the
  stage was built with force; that refusal, and every layer refusal, is
  raised before anything is written. No manifest: the command writes none.
  The answer is a summary: the image count, how many were keyed, how many
  edited by hand, the share cleared overall (the alpha gone, averaged over
  the frames), and per cutout the file, whether it was keyed and edited,
  the key's settings, and its own share cleared.

## The pack stage

`PackStage(folder, *, recursive, sort, force)` finds its images once.
Sources are loaded once per trim setting and cached, so turning any knob
after that is pure geometry: `layout` and `preview` re-run only the
packer.

- `layout(knobs)` — the atlas as the page sees it: `build_atlas` over the
  `pack` placement, the sheet file named after the input folder, and the
  page's knobs recorded in the manifest's settings.
- `preview(knobs)` — the real sheet, composed with the background colour
  and downscaled to at most 1280px wide, as PNG so transparency survives
  the wire.
- `save(knobs, output)` — sprite-packer's `write_sheet` itself, so the
  sheet, atlas and manifest land exactly as `pack-sprites` would have
  written them. An existing output is a `FileExistsError` unless force.

Knobs:

| knob         | default                 | rule                                       |
| ------------ | ----------------------- | ------------------------------------------ |
| `mode`       | `"grid"`                | `grid` or `packed`                         |
| `columns`    | none                    | whole number ≥ 1, if given                 |
| `rows`       | none                    | whole number ≥ 1, if given                 |
| `cell`       | none                    | `WxH`, each at least 1                     |
| `padding`    | `0`                     | whole number ≥ 0                           |
| `margin`     | `0`                     | whole number ≥ 0                           |
| `max_width`  | sprite-packer's default | whole number ≥ 1                           |
| `pot`        | off                     | power-of-two sheet                         |
| `square`     | off                     | square sheet                               |
| `trim`       | off                     | trim transparent borders (reloads sources) |
| `background` | `none`                  | see the colour grammar below               |

The colour grammar, shared with the animate stage: `none`,
`transparent` or empty means see-through; otherwise a hex code, a colour
name, or `r,g,b[,a]` with every part 0–255. The number, cell (`WxH`) and
colour parsers live in `pack.py` and are imported by `animate.py`; they
are one implementation, not two. Whole-number checking rejects bools
(bool is an int), non-numbers, fractions, and anything under the
minimum.

## The animate stage

`AnimateStage(folder, *, recursive, sort, force)` reads each frame's size
off the header alone; pixels stay unread until a frame is served or an
animation saved. `thumbnail(index, width)` serves the sequence strip the
same JPEGs pick's grid gets — quality 80, bilinear, alpha flattened over
white, width clamped to 48–640 (default 320), cached in an LRU of 512
entries — from the one shared implementation in `thumbs.py`.

`animation_args(knobs)` is the single place the knobs are read; `plan`
and `save` both go through it, so the two can never disagree about what
was asked for. Validation rules:

- `format` is one of animation-builder's formats — gif, apng, webp.
- At most one of `fps`, `duration`, `durations` is set; more than one is
  an error.
- Either `scale` (a number > 0) or `resize` (`WxH`), not both.
- `resample` is one of animation-builder's resamples (nearest by
  default); `colors` 2–256 and `quality` 0–100 at their defaults; `loop`
  a whole number ≥ 0, where 0 loops forever; `holds` a list of
  animation-builder hold strings; `repeats` a list of animation-builder
  repeat strings — `3=2` puts frame 3 in the sequence twice, the count
  being total plays; `reverse`, `boomerang`, `dither` and `lossless` booleans
  at their defaults; `background` the shared colour grammar.

`plan(knobs)` mirrors `write_animation`'s arithmetic without encoding
anything — what the page previews is what the file will do:

- frames of mismatched sizes with no `resize` set are an error naming the
  shapes; the output size is `target_size` of the first frame; a webp
  longer on a side than animation-builder's limit is an error.
- The sequence is the one the writer puts frames through: time the
  originals (`frame_durations` with the rate and holds), expand each frame
  to its repeat count (`repeat_counts`; each copy carries the frame's own
  span), reverse both order and spans if asked, then append the
  boomerang's return leg — the frames between last and first, exclusive —
  when there are at least three.
- Effective durations are the spans quantized to gif's
  hundredths-of-a-second grid for gif, the spans as asked for everything
  else. Frames whose duration moved are counted, and the notes say so
  and point at webp for exact timing.
- The plan answers: folder, count, played (frames after reverse and
  boomerang), order, durations asked, effective durations, format, size,
  loop, total in effective ms, notes.

`save(knobs, output)` runs animation-builder's `write_animation` and
writes the manifest beside the file. An existing output is a
`FileExistsError` unless force. The suffix per format — `.gif`, `.png`
for apng, `.webp` — is what names the output before the format is even
validated for saving.

## Extracting frames from a video

There is no `ExtractStage` object and no place in `chain.py` that knows
about video — extraction is a one-shot write, not a live re-preview cycle
like pick, pack or animate, so it is just a function call from `server.py`
and `cli.py`: `frame_extractor.extract.write_frames(video, output_dir,
start=, end=, max_frames=)`. It decodes with PyAV (no external `ffmpeg`
binary needed), writes `frame_{index:06d}_t{time_s:.3f}s.png` files plus a
`manifest.json` beside them — filenames that already sort correctly under
`natural`, the chain's default order — and hands the resulting folder path
back to whoever asked, to be opened like any other. Extracting into a
non-empty output folder is refused (409 over HTTP, exit 2 on the command
line) unless forced, the same refusal every write in the chain makes.

## The HTTP interface

A FastAPI application served by uvicorn, bound to `127.0.0.1`
only; port 0 asks the machine for a free one. `server.py` owns the
socket — bound and ready before anything is served, stoppable by
`POST /quit` and Ctrl+C — and every route is a plain `def`, answered
from a worker thread exactly as the stdlib threads before it were.
Nothing leaves the
machine: the page carries no external assets (the UI library is
vendored), frames are served by their position in the folder rather than
by path, and static paths are never URL-decoded and must resolve inside
the static folder — there is no route from a URL to an arbitrary file.

The server holds a `Registry` of every folder opened this session
(`dict[id, Workbench]`) plus which one is active; every stage route below
answers for whichever folder is active, moved by `POST /projects/open`.
Building a `Workbench` does real work — it scans and hashes every frame —
so a folder is only ever built the first time it's opened, then kept
alive for the rest of the process; opening it again is instant. If
nothing is open yet (the server was started with no folder and none has
been opened), every stage route answers `409 {"error": "no folder
open"}` instead of touching a workbench. See `spec/new_partial_design.html`
for the page that sits on top of this.

GET:

| route                     | answers                                                                                                                                                                       |
| ------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `/`, static assets        | the page and its files, correct content types                                                                                                                                 |
| `/state.json`             | `workbench.state()` for the active folder                                                                                                                                     |
| `/pick/frames.json`       | the pick payload                                                                                                                                                              |
| `/pick/thumb/<i>?w=N`     | a JPEG thumbnail, cacheable (max-age 3600)                                                                                                                                    |
| `/pick/frame/<i>`         | the full frame, cacheable                                                                                                                                                     |
| `/edit/frames.json`       | the edit payload                                                                                                                                                              |
| `/edit/source/<i>?w=N`    | the original frame as an RGBA PNG, shrunk to `w` if given; cacheable (max-age 3600)                                                                                           |
| `/edit/frame/<i>?<knobs>` | the keyed frame at full size as an RGBA PNG, the knobs in the query (`color`, `tolerance`, `soft`, `despill`, `everywhere`, `border`); not cacheable, it depends on the knobs |
| `/animate/frame/<i>`      | the full frame, cacheable                                                                                                                                                     |
| `/animate/thumb/<i>?w=N`  | a JPEG thumbnail, cacheable (max-age 3600)                                                                                                                                    |
| `/projects.json`          | the persisted projects' entries, tagged `is_open`/`is_active`                                                                                                                 |
| `/gallery.json`           | the library's entries, each tagged `exists` by a fresh check on disk                                                                                                          |
| `/gallery/thumb/<id>?w=N` | a JPEG thumbnail of the entry's file, cacheable (max-age 3600)                                                                                                                |
| `/gallery/frame/<id>`     | the entry's file itself, cacheable                                                                                                                                            |
| `/settings.json`          | the workbench's settings                                                                                                                                                      |
| `/browse?path=<p>`        | `<p>`'s immediate subdirectories and video files, each tagged `kind: "dir"`/`"video"`; omit `path` for drive letters (Windows) or the home folder                             |

POST, with a JSON object body (anything else is a 400):

| route              | does                                                                                                                                                                                                                   |
| ------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `/pick/group`      | regroup under the six knobs (all required) → new payload                                                                                                                                                               |
| `/pick/save`       | `{"indices": [...]}`, non-empty → picks written, chain re-aimed                                                                                                                                                        |
| `/edit/save`       | `{"frames": {index: {"key": knobs?, "mask": png?, "paint": png?}}}` → every frame written, keyed and hand-edited ones as asked, pack and animate re-aimed; `{"output", "written", "keyed", "edited", "cleared"}` back  |
| `/pack/layout`     | the atlas geometry for the knobs                                                                                                                                                                                       |
| `/pack/preview`    | the composed sheet as a PNG body                                                                                                                                                                                       |
| `/pack/save`       | sheet and atlas written, copied into the library if one is set; `{"output", "atlas", "sheet", "occupancy", "library_copy", "note"}` back                                                                               |
| `/animate/plan`    | the plan                                                                                                                                                                                                               |
| `/animate/save`    | the animation encoded and written, copied into the library if one is set; `{"output", "animation", "library_copy", "note"}` back                                                                                       |
| `/projects/add`    | `{"path", "output_root"?, "label"?}` → added to `projects.json`, not yet scanned                                                                                                                                       |
| `/projects/open`   | `{"id"}` → lazily builds and activates that folder's `Workbench`, returns its state                                                                                                                                    |
| `/projects/remove` | `{"id"}` → dropped from `projects.json`, and closed if it was open                                                                                                                                                     |
| `/gallery/remove`  | `{"id"}` → forgotten by the library index; the file stays                                                                                                                                                              |
| `/settings`        | `{"library_path"?, "default_output_root"?, "open_browser"?}` → folded in, validated, saved; a changed `library_path` moves the library index into (or out of) the library folder, merging with any index already there |
| `/extract`         | `{"video", "output"?, "start"?, "end"?, "max_frames"?, "force"?}` → frames and a manifest written to `output` (default `<video folder>/frames/<video name>/`), `{"output", "frames_extracted"}` back                   |
| `/quit`            | shuts the server down, from a worker thread                                                                                                                                                                            |

Errors are JSON, `{"error": message}`: 400 for a malformed body, a knob
the library refuses, a projects path that isn't a directory, an unknown
setting, or a `library_path` that exists as a file; 404 for
an unknown route, an unknown projects or gallery id, or a frame index
that is not there; 409 for a refused overwrite or a stage route with no
folder open; 500 for the disk's own complaints. Frames do not change
under a running session, so frame and thumbnail responses carry
`Cache-Control: max-age=3600`. The request log is dropped — it would bury
the few lines that matter.

`workbench_server(workbench=None, *, port=0, on_save=None,
projects_path=None, gallery_path=None, settings_path=None)` hands back
the server bound but unstarted, `server_address[1]` holding the port it
got, for embedding and testing. A `workbench` given here is opened
directly (bootstrapped into the registry without touching
`projects.json`); omit it to start with nothing open. All three paths
default into the workbench home, `~/.sprite-workbench/` (moved by a
`SPRITE_WORKBENCH_HOME` env var): `projects.json`, `settings.json`, and
the library index — `library.json` in the home while no library folder is
set, `<library>/library.json` beside the sheets and anims once one is.
`serve_workbench(workbench=None, *, port=0, open_browser=True,
start_stage="pick", on_save=None, projects_path=None, gallery_path=None,
settings_path=None)` validates the start stage, prints the serving line
on stderr (`serving N frames from <folder> at <url> (Ctrl+C to stop)`,
or just the URL if nothing was opened directly), opens the browser
unless asked not to, and serves until Ctrl+C or a POST `/quit`, closing
the server either way. `on_save(stage, manifest, output, extra)` fires
after every successful save; `extra` says what the library made of a
pack or animate save (`library_copy` where the copy landed, `note` when
it didn't happen).

## The command line

`main(argv=None) -> int`, `build_parser()` separate, with
`RawDescriptionHelpFormatter` and a lowercase-prose epilog ending in
`examples`, per the repo's conventions.

| flag              | default                                        |                                                                                                                                                |
| ----------------- | ---------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------- |
| `input`           | none                                           | a folder of frames, or a video to extract them from first, optional — omitted, the server starts with nothing open, ready for `/projects/open` |
| `-o, --output`    | the `default_output_root` setting, else `out/` | folder the chain writes into; for a video `input`, where the extracted frames land instead (default `<video folder>/frames/<video name>/`)     |
| `--stage`         | `pick`                                         | opening page: `pick`, `edit`, `pack` or `animate`                                                                                              |
| `--port`          | `0`                                            | port to serve on; `0` takes a free one                                                                                                         |
| `--no-browser`    | the `open_browser` setting, else a browser     | do not open a browser                                                                                                                          |
| `-r, --recursive` | off                                            | also read subfolders                                                                                                                           |
| `--sort`          | `natural`                                      | `natural`, `name`, `mtime` or `none`                                                                                                           |
| `--force`         | off                                            | let the stages write over earlier output — and a video `input`'s own non-empty extraction folder                                               |
| `--start`         | none                                           | video `input` only: skip to this time, in seconds                                                                                              |
| `--end`           | none                                           | video `input` only: stop at this time, in seconds                                                                                              |
| `--max-frames`    | none                                           | video `input` only: stop after extracting this many frames                                                                                     |

A flag beats the settings, and the settings beat the built-in: `-o`
overrides `default_output_root`, `--no-browser` overrides `open_browser`,
and both settings are read fresh from the file at startup.

Exit 2 for an `input` given but not a directory or recognized video file,
`--start`/`--end`/`--max-frames` given without a video `input`, or a port
outside 0–65535; exit 1 when extraction or the workbench failed to build
(any read/decode failure, reported as `error: {message}`) or the server
failed with an `OSError`; exit 0 on a clean stop. A folder opened this way
is never written to `projects.json` — the command line's own trust in its
argument doesn't extend to silently persisting it somewhere else, and the
same holds for a folder a video was just extracted into.

Progress goes to stderr, only when it is a tty, as one line throttled to
every 0.25s: `measured N frames, M runs`. Each save is then reported on
stderr in the words its own tool would use — pick: `N of M frames` and
where they landed; edit: `N images, K keyed, M edited by hand, X% cleared
overall` (the by-hand count only when there is one) and where they
landed; pack: `N sprites packed into WxH`, the shape (grid
with columns, rows and cell, or packed) and the occupancy; animate: the
frame count, effective duration, format, size and loop count, and where
the file and manifest landed. Advisory `note:` hints fire when a
result looks wrong, naming the exact fix: a key that took under 0.1% of
every keyed frame says to check the colour or raise tolerance, one that
took over 99% of every keyed frame says to lower it (remove-background's
own two thresholds); a grid sheet with at least four sprites under 60% occupancy
suggests the packed layout with trim on; a gif whose delays moved under
hundredths-of-a-second rounding points at `build-animation <folder>
--format webp`.

## The page

Preact with htm, vendored under `ui/static/vendor/` — about 16KB of
MIT-licensed JavaScript, no build step, no node, nothing fetched at run
time. Native ES modules are served as-is; an import map in `index.html`
is the only wiring. `.js` is served as `text/javascript`, the MIME type
native modules require.

The modules, one concern each: `app.js` owns what is open and which step
is current; `api.js` names every route the server answers over the JSON
transport, so no stage spells a path; `banner.js` holds the one snackbar,
reached from anywhere through `useBanner()`; `progress.js` the one progress
bar under the title bar, reached through `useProgress()`; `hooks.js` the shared hooks
(`useDebounced`, `useKnobs` — the store-then-refetch pattern pick, pack
and animate share — and `useTheme`); `chrome.js` the title bar, tabs,
stepper and the `StageHead` row every stage opens with; `components.js`
the widgets; `format.js` path and number formatting; `library.js` the
library page; and `stages/` one module per step, with edit split into a
folder — `stages/edit/index.js` the workspace's state and pointer work,
`pixels.js` the array arithmetic, `tools.js` the brushes and wand,
`store.js` the per-folder frames and their undo history, and
`toolbars.js`, `panel.js`, `filmstrip.js` its props-only parts.

One page, laid out as `spec/new_partial_design.html` draws it
(`ui/static/chrome.js` holds the pieces): a 44px title bar with the app
mark, the name, the open folder and the theme switch; under it a strip of
project tabs — one per persisted entry (`GET /projects.json`), a "+" that
opens a "new project" tab on the extract step, and a "library" button
apart at the right end that swaps the whole view; and, for the project
being looked at, a horizontal stepper walking the chain — extract, pick,
edit, pack, animate — as numbered steps joined by hairlines. The
current step is filled; a step that has left evidence on disk (frames
extracted, picks saved, cutouts saved — read off `/state.json`, which
says which folder each later stage reads) shows a check instead of its
number. Each project keeps its own place in the chain for the session;
`?stage=` picks the opening step, `?view=library` opens the library and
`?view=new` opens a "new project" tab.
The theme persists in `localStorage`. `/state.json` and `/projects.json`
are both re-fetched after every save, so the stepper and the tabs re-aim
at whatever the chain now reads. When nothing is open at all (the server
started with no folder and none has been opened yet), the page says so and
offers to open a project; when a folder is open but no stage holds frames,
it says that instead. A folder opened from the command line, which has no
entry of its own, shows as a tab under its folder name.

Clicking a project tab calls `POST /projects/open` and swaps the active
folder without a reload; its × (`POST /projects/remove`) only drops it from
the list — it never touches files on disk. The extract step of a new
project is a folder browser backed by `GET /browse`, in two modes: "from
video" lists directories and video files, and picking a video reveals
optional start/end/max-frames fields and an "extract & open" action that
calls `POST /extract` then adds-and-opens the resulting frame folder; "open
folder" lists directories only and adds-and-opens the one browsed to. For
a project already open, the extract step just shows where its frames came
from.

Icons (`ui/static/icons.js`) are hand-copied from Lucide, ISC-licensed —
every icon draws in `currentColor` so it inherits whatever text color its
button or label already has, needing no theme-specific styling of its own.

- **pick** — every frame a thumbnail with its run as a `#group size`
  badge and its sharpness; the frame each run would give up is marked.
  Clicking toggles, shift-click spans a range from the last click. The
  selection is kept in sessionStorage, per folder, and restored when the
  indices still fit. Knob edits regroup on the server, debounced 250ms;
  a lightbox shows any frame at full size.
- **edit** — a workspace, laid out as the mockup's edit block: an
  options bar that follows the tool, a tool rail, the frame on a
  checkerboard at its own pixels, a properties panel, and a filmstrip.
  The tools are the **hand** (pan; scroll zooms, Space holds it under any
  tool), the **restore brush** (brings back the original pixels), the
  **eraser** (Alt restores), the **colour brush** (paints an RGB colour)
  and the **magic eraser** (click a colour region: tolerance, contiguous
  or anywhere). Brush-like tools have size 1–200, hardness, opacity and
  pen pressure. The panel's **background removal** is an explicit action:
  mode `auto` (sampled from the border, with a sample depth) or `colour
  key`, tolerance, edge feather (`soft`), despill, everywhere, then
  `remove background`, which fetches the keyed frame from the server and
  makes it the frame's base, so hand work sits on top of the key and the
  key's own colour work comes from the library. `preview mask` shows the
  mask as a flat tint. **Frames** counts keyed frames and selects a
  batch: checked frames take every stroke and every key together (frames
  of another size are skipped). **History** lists the frame's ops — open
  frame, remove background, eraser stroke, restore brush, colour brush,
  magic eraser, reset frame — with undo/redo, click-to-jump, and a cap of
  40. Each touched frame is held for the session as its original, its
  base, a mask (the alpha it ends up with), a paint layer and its ops;
  strokes are arithmetic on those arrays, so hardness and opacity are
  exact. The filmstrip marks keyed frames with a tick and draws a touched
  frame's tile from the page's own composite. Keys: `h b e c w`, `[ ]`
  size, `+ - 0`, `ctrl+z` / `ctrl+shift+z`, `←/→` frame. `save & continue
  to pack →` sends every touched frame's key knobs plus its mask and paint
  (each only if an op in force touched it) and reports what was written;
  pressed again it moves on, since a re-save would only be refused.
- **pack** — the layout knobs with the sheet recomposed for every
  setting and an occupancy bar under it.
- **animate** — the timing knobs with the frames played at the effective
  durations the file will store; Save is the only thing that encodes. Under
  the player sits the sequence strip: one thumbnail tile per played
  position, so repeats, reverse and the boomerang leg are all visible as
  the tiles they are. Clicking a tile seeks; the `−`/`+` under each tile
  sets how many times its source frame plays — every copy of a repeated
  frame answers to the same count — which is the page's spelling of
  `--repeat`.

Errors and refused saves show as a banner, not a silent failure.

The two requests that take a while — `POST /projects/open`, which measures
every frame the first time a folder is opened, and `POST /extract` — show a
thin progress bar under the title bar with a label. The page picks an id
and sends it as `X-Progress-Id`; the route's progress callback writes
`{label, done, total}` under that id into `services/progress.py`'s board,
and `progress.js` polls `GET /progress/{id}` every 250ms until the request
settles, whichever way. Opening reports `measured` of `total` frames (the
folder is listed first for the total); extraction reports frames kept with
no total, since a video's frame count is not known up front, so its bar
slides rather than fills. An unknown id answers the empty shape, never an
error, because a poll can land before the route registered or after it
cleared. The routes stay synchronous; they answer on the threadpool, so the
poll is answered alongside them.

## Invariants

- `plan`, `layout`, `preview`, `thumbnail`, `regroup` and the parsers
  never write. Only `save` does — one write path per stage, and it is the
  sibling tool's own writer.
- Every save is byte-for-byte what the command line would have written —
  except a cutout touched up by hand in the edit stage, which is the
  command's output with the page's mask and paint applied, and a frame
  the edit stage never keyed, which is an RGBA copy of the original;
  each manifest is its tool's format, with the workbench's knobs
  recorded under settings rather than disguised as the tool's own. A
  tool that writes no manifest gets none invented for it.
- A save that would overwrite earlier output is refused — 409 over
  HTTP, `FileExistsError` in the library — until the process is
  restarted with `--force`. The one exception is the library copy: a name
  already taken there skips the copy, records the project's own file, and
  says so, because the project's output is already written by then.
- Natural sort is the default everywhere; the shared flag spellings
  (`-o/--output`, `--force`, `--recursive`, `--sort`) match the chain.
- The library index lives beside what it describes: `library.json` in the
  workbench home until a library folder is set, then inside it. Moving it
  never breaks an entry — paths recorded relative to a library are
  written out absolute against the root being left — and never clobbers
  one: an index already at the destination is merged by id.
- Everything persisted sits in `~/.sprite-workbench/` (moved by
  `SPRITE_WORKBENCH_HOME`), and a corrupt or missing settings, projects
  or library file is never fatal — defaults, an empty list, life goes on.
  A migration only ever moves the user's own existing file, and only into
  its one canonical location.
- Nothing leaves the machine: localhost only, no run-time fetches, no
  route from a URL to an arbitrary file.
- Animate's preview is honest: played at the effective durations,
  rounding included, never at the asked ones.

## Tests

`uv run pytest` from the project folder. One test module per source
module; inputs drawn in code — three shots of noise, mismatched sizes
where a refusal is wanted, a tiny silent mp4 encoded on the fly for
extraction — so there are no checked-in fixture files and no network.

- Each stage is checked on its arithmetic: regrouping from held stats,
  the key's reachability rule (a white eye inside a red square survives
  the default and goes with `everywhere`), atlas geometry, the timing
  plan including gif rounding and the boomerang's return leg.
- The persisted files are checked on their own terms: defaults and
  round-tripping, the platform-config-dir migrations, the index's moves
  between the workbench home and a library folder (merge, never
  clobber), entries recorded relative inside a library and read back
  resolved, and the copy a pack or animate save makes — including the
  name-already-taken skip and the no-library case, which must behave
  exactly as before any of this existed.
- The server is exercised over real HTTP on a port the machine picks,
  through the same endpoints the pages use.
- The CLI is driven as a subprocess (`python -m sprite_workbench`),
  asserting on the exit code and stderr, as the rest of the repository
  does. No browser is required. The subprocess runs under a
  `SPRITE_WORKBENCH_HOME` of its own, so a test can never read — let
  alone migrate — the user's real settings.
