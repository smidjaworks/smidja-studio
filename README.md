# scripts

Five command-line tools that turn a video into a sprite sheet, or into an
animation, each useful on its own and built to chain: every stage writes a
folder the next stage reads, plus a manifest recording what it did and why.
The last two are alternative endings rather than consecutive steps.
`asset-workbench`, the app called Smidja Studio, runs all five as pages in a browser, through
`sprite-workbench`, the library of its build stages.

```
capture.mp4
    |  frame-extractor    decode every frame to PNG
    v
frames/
    |  frame-picker       drop the near-duplicates
    v
picked/
    |  background-remover key the background out
    v
cutouts/
    |                                  \
    |  sprite-packer                    \  animation-builder
    |  lay them onto one sheet           \ play them back as one file
    v                                     v
sheets/  sheet.png + sheet.json        anims/  cutouts.gif + cutouts.json
```

In asset-workbench a video or a folder of frames opens straight into the
pick, edit, sheet and scene pages (sprite-workbench's pick, edit, pack and
compose): the knobs of each
page can be turned with the result drawn on screen, and every save writes
exactly what the command would.

## The tools

| folder                                                     | command             |                                                                                                       |
| ---------------------------------------------------------- | ------------------- | ----------------------------------------------------------------------------------------------------- |
| [`frame-extractor`](tools/frame-extractor/README.md)       | `extract-frames`    | extract the frames of an mp4 as PNGs                                                                  |
| [`frame-picker`](tools/frame-picker/README.md)             | `pick-frames`       | thin a folder of frames down to the ones worth keeping, by pipeline or by hand                        |
| [`background-remover`](tools/background-remover/README.md) | `remove-background` | key a flat background colour out of an image, judged from its edges; hard-edged methods for pixel art |
| [`sprite-packer`](tools/sprite-packer/README.md)           | `pack-sprites`      | pack a folder of images into a sprite sheet plus an atlas                                             |
| [`animation-builder`](tools/animation-builder/README.md)   | `build-animation`   | play a folder of images back as a gif, apng or animated webp                                          |

Each README covers its own tool in full: every flag, what the output looks like,
and how to call it as a library instead. [`sprite-workbench`](libs/sprite-workbench/README.md)
is not a tool of its own any more but the pick, edit, pack and compose pages
asset-workbench runs, with the cutouts, the sheet and the animation drawn live.

Each tool also has an `examples/` folder: sample frames, every documented command
run against them, and the output each one printed. They are meant to be run —

```powershell
cd tools/sprite-packer
pwsh examples/run.ps1   # or: bash examples/run.sh
```

The sample images all come from the clip below, downscaled to 128x128, so the
five folders are five consecutive stages of one piece of footage.

## End to end

`samples/fox-girl.mp4` is a 640x640 clip, 5.2 seconds at 24 fps, of a
character animating against white. The whole chain over it:

```powershell
cd tools/frame-extractor

uv run extract-frames ../../samples/fox-girl.mp4
uv run --project ../frame-picker pick-frames frames/fox-girl --unique --pick sharpest
uv run --project ../background-remover remove-background picked/fox-girl --soft 40 --despill
uv run --project ../sprite-packer pack-sprites cutouts --trim
uv run --project ../animation-builder build-animation cutouts --fps 8 --hold last=400
```

```
124 of 124 decoded frames
written to frames\fox-girl

7 of 124 frames
written to picked\fox-girl

frame_000004_t0.167s.png: 640x640, #ffffff: 52% cleared (209590 pixels, 3054 faded)
...
7 images, 51% cleared overall
written to cutouts

7 sprites packed into 1920x1920 (grid, 3x3 of 640x640 cells, 63% used)
written to sheets\cutouts.png and sheets\cutouts.json

7 frames, 1180ms, gif 640x640, loops forever
written to anims\cutouts.gif and anims\cutouts.json

note: gif stores delays in hundredths of a second, so 6 of 7 frames moved and the
      animation runs 1180ms rather than 1150ms. For exact timing:
        build-animation <folder> --format webp
```

124 frames down to 7: everything else was the frame before it again. The
background colour is not named anywhere, because `remove-background` samples it
off the border of each image and reports what it found.

The last two stages both read `cutouts/` and neither feeds the other. The sheet
is what an engine slices; the GIF is what you look at to check the animation
moves the way you meant.

The same five stages can also be driven from the browser, with the cutouts,
the sheet and the animation drawn as the knobs turn: start asset-workbench,
open a project, and choose **open and start from frames or video** with
`frames/fox-girl` or the clip itself.

```powershell
uv run --project ../../apps/asset-workbench asset-workbench
```

`uv run --project ../<tool>` runs a sibling tool in its own environment without
leaving the folder you are working in, so the whole chain happens in one place.
Every stage takes `--dry-run`, which reports what it would do and writes
nothing — worth using first, since a minute of 60 fps footage is 3600 PNGs.

## Generating assets

The chain above starts from footage you already have. A second, parallel lane
starts from an idea and *generates* the assets: an LLM writes a batch of variation
prompts, and ComfyUI renders them.

```
idea
    |  prompt-forge      one anchor -> N model-tuned variation prompts (LLM)
    v
prompts.json
    |  comfy-batch       render every prompt through ComfyUI
    v
renders/  images + manifest.json
    |  contact-sheet     lay them out on one page, each with its prompt and seed
    v
sheets/<folder>-contact.png
```

| folder                                              | command           |                                                                            |
| --------------------------------------------------- | ----------------- | -------------------------------------------------------------------------- |
| [`prompt-forge`](tools/prompt-forge/README.md)      | `forge-prompts`   | expand one sprite prompt into a batch of variation prompts with an LLM     |
| [`comfy-batch`](tools/comfy-batch/README.md)        | `batch-comfy`     | render a batch of prompts through ComfyUI and collect the images           |
| [`contact-sheet`](tools/contact-sheet/README.md)    | `contact-sheet`   | lay a folder of images out on one page, each with its prompt and seed      |
| [`asset-workbench`](apps/asset-workbench/README.md) | `asset-workbench` | write prompts, render them, and keep the best — the two above in a browser |

`asset-workbench` does this lane's work with the results on screen. A
`prompts.json` or `renders/` folder is handed between the command-line tools
by file. The two lanes meet inside `asset-workbench`, which also runs
`sprite-workbench`'s pick, edit, pack and compose pages: renders chosen in its
gallery become a frame set, as does a video or a folder of frames, and that
goes on to a sheet and an animation without leaving the page. A place of each
game, the **catalog**, tracks what the game needs (characters and the
animations each should have, backgrounds by area, props and effects) against what
exists, and writes the list of what an artist still owes you.

The API between asset-workbench's page and its server is described in
[`workbench-api`](schemas/workbench-api/README.md): an OpenAPI 3.1 schema of
every route, with a Redoc page (`docs/api.html`, built by `generate-docs.sh`) and tests that check it against
the running app.

## Layout

Each tool is an independent [uv](https://docs.astral.sh/uv/) project with its own
lockfile and its own `.venv`. There is no workspace and no shared environment,
which is deliberate: `frame-extractor` pulls in PyAV and a bundled FFmpeg, and
the other tools have no use for it.

```
animation-builder/      pillow
background-remover/     numpy, pillow
frame-extractor/        av, pillow
frame-picker/           numpy, pillow
sprite-packer/          pillow
sprite-workbench/       fastapi, pydantic, frame-extractor, frame-picker, background-remover, sprite-packer, animation-builder, workbench-events (path deps); the build stages, a library
prompt-forge/           openai
comfy-batch/            websocket-client
contact-sheet/          pillow
asset-workbench/        fastapi, uvicorn, pydantic, pillow, keyring, sqlmodel, alembic, pyyaml, pystray, prompt-forge, comfy-batch, contact-sheet, sprite-workbench, workbench-core, workbench-events, workbench-audit, workbench-export (path deps)
workbench-api/          nothing (asset-workbench's HTTP API as an OpenAPI schema; in schemas/)
workbench-core/         fastapi, uvicorn (asset-workbench's server scaffolding)
workbench-events/       pydantic (the activity log's typed, versioned events)
workbench-audit/        nothing (the audit trail's marks and sink)
workbench-export/       nothing (writing exports out: names, a game folder, bundles)
samples/                a clip to try the chain on
```

Nothing is installed globally. `uv run` builds the environment on first use.
The chain and generation tools stay standalone; `sprite-workbench` and
`asset-workbench` are the two projects allowed to depend on siblings, each only
on the tools it drives (asset-workbench drives `sprite-workbench` too, for the
build half of its flow). `workbench-core`, `workbench-audit` and `workbench-export` are
libraries only asset-workbench uses; `workbench-events` is shared with
`sprite-workbench`.

## Requirements

Python 3.11 and uv. The examples are written for PowerShell on Windows, but
nothing in the tools is platform-specific.

```powershell
cd tools/frame-extractor
uv sync
uv run pytest
```

Repeat in each folder you intend to use, or skip `uv sync` entirely and let the
first `uv run` do it.
