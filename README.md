<p align="center">
  <img src="apps/asset-workbench/branding/smidja-studio/smidja-studio-logo.svg" alt="Smidja Studio logo: a pixel anvil with a blue gem and sparks" width="96" height="96">
</p>

<h1 align="center">Smidja Studio</h1>

<p align="center">
  <b>The asset forge.</b> Make sprites, animations and music for your game on your own machine,
  from an idea or from a video.
</p>

<p align="center">
  <img src="docs/images/sheet.png" alt="The sheet step: twenty frames of a walk, cut out and packed into a sprite sheet" width="900">
</p>

## What it does

- **Generate**: gather the game's ideas on a board, an LLM writes variation prompts, ComfyUI
  renders them (images, clips, music), and you keep the best in the game's assets.
- **Build**: turn renders, a video or a folder of frames into clean cutouts, a sprite sheet and
  an animation. Pick frames, remove the background, edit by hand, pack.
- **Plan**: a catalog of what the game needs against what exists, a story, and voices that speak
  its lines. Exports go straight into a Godot project.
- **Local**: the app runs on your computer, with no account and no telemetry. Your work goes only
  to the services you connect ([what is sent where](SECURITY.md)). Every step is also a
  command-line tool you can script.

| Pick frames                          | Edit a frame                          | Catalog                                                |
| ------------------------------------ | ------------------------------------- | ------------------------------------------------------ |
| ![Pick frames](docs/images/pick.png) | ![Edit a frame](docs/images/edit.png) | ![A character in the catalog](docs/images/catalog.png) |

## Why it exists

Smidja Studio is a free, open-source hobby project, mostly vibe-coded: written with AI coding
agents more than by hand. It is for developers who want to learn to make games but have no time
to put into art: it gets them sprites, animations and sounds good enough to build and play the
game. It also fits a prototyping workflow, for a quick playable version of an idea before anyone
draws a thing.

It is in no way meant to replace artists or the way games are usually made. What it makes is a
stand-in; a game that grows past its prototype deserves an artist.

## Get started

Smidja Studio is a Windows app with a window of its own. Download **SmidjaStudio-Setup** from the
[releases page](https://github.com/smidjaworks/smidja-studio/releases) and run it: it needs no admin
rights and brings its own Python. It asks two programs you run: a
[ComfyUI](https://github.com/comfyanonymous/ComfyUI), and an LLM: an OpenAI-compatible one
(ollama, LM Studio, vLLM or a cloud endpoint) or Anthropic's API. Set the ComfyUI host and the LLM
in settings, then open or start a game.

On macOS and Linux, or to change the code, run it from the repository. You need
[git](https://git-scm.com/), [uv](https://docs.astral.sh/uv/) 0.11 or newer (it brings the right
Python; `uv --version` says yours) and [Node.js](https://nodejs.org/) 18 or newer (its `npx` builds
the page on first start, which needs the internet):

```powershell
git clone https://github.com/smidjaworks/smidja-studio
cd smidja-studio/apps/asset-workbench
uv sync
uv run asset-workbench
```

It picks a free port and opens the page in your browser. On Windows, with
[Go](https://go.dev/) and [Task](https://taskfile.dev) too, `task run` at the root shows it in
the app's window instead ([CONTRIBUTING.md](CONTRIBUTING.md#task)). Which models and custom nodes the bundled ComfyUI
pipelines need is in the guide, [setting up ComfyUI](docs/guide/src/app-generate.md#setting-up-comfyui). To update,
stop the app, then `git pull` and `uv sync`.

To learn the app, open its guide: press **F1** anywhere, or choose **guide** in the rail. It
walks one character from a first idea to a finished sprite sheet, and has a page for every
place in the app and every tool (their sources are in [`docs/guide/src`](docs/guide/src)).
The app's own [README](apps/asset-workbench/README.md) is the reference for running and
changing it.

## The command-line tools

Each step of the app is also a standalone tool. Every tool writes a folder the next one reads,
and most add a manifest recording what they did.

```
from footage                                 from an idea

video.mp4                                    an idea
  | extract-frames     every frame to PNG      | forge-prompts   N variation prompts (LLM)
  | pick-frames        drop near-duplicates    | batch-comfy     render them in ComfyUI
  | remove-background  key the background out  | contact-sheet   one page of what came back
  | clean-sprites      stray pixels out        v
  | size-frames        one height, one size    renders/
  | pack-sprites       a sheet + an atlas
  | build-animation    gif, apng or webp
  v
sheets/  anims/
```

Two more stand in for a step when you know what you want: `sequence-frames` takes the frames you
name instead of picking them, and `place-frames` cuts each frame at a place of its own before
`size-frames`. For a room seen from a high corner, `warp-frames` comes last, before the sheet: it
lays a flat drawing, a rug or a sign, on the floor or a wall.

For stills by the dozen there is `cut-list`, a command of
[sprite-workbench](libs/sprite-workbench/README.md#a-list-of-pictures-cut-list): a JSON file says how
each picture is cut and how large it comes out, and one run makes them all. And for levels laid out
in [Tiled](https://www.mapeditor.org/) there is `tiled-set`, which writes the tilesets and the types.

| Tool                                                       | Command             | What it does                                                   |
| ---------------------------------------------------------- | ------------------- | -------------------------------------------------------------- |
| [`frame-extractor`](tools/frame-extractor/README.md)       | `extract-frames`    | extract the frames of an mp4 as PNGs                           |
| [`frame-picker`](tools/frame-picker/README.md)             | `pick-frames`       | thin a folder of frames down to the ones worth keeping         |
| [`frame-sequencer`](tools/frame-sequencer/README.md)       | `sequence-frames`   | copy the frames you name, in the order they play, repeats too  |
| [`background-remover`](tools/background-remover/README.md) | `remove-background` | key a flat background out; hard-edged methods for pixel art    |
| [`sprite-cleaner`](tools/sprite-cleaner/README.md)         | `clean-sprites`     | take stray pixels out of cutouts: specks, pinholes, leftovers  |
| [`frame-placer`](tools/frame-placer/README.md)             | `place-frames`      | cut every frame to one box, each at a place of its own         |
| [`frame-sizer`](tools/frame-sizer/README.md)               | `size-frames`       | bring a set to one character height, or to one pixel-art size  |
| [`frame-warper`](tools/frame-warper/README.md)             | `warp-frames`       | lay flat pictures on an isometric floor or wall; pull corners  |
| [`sprite-packer`](tools/sprite-packer/README.md)           | `pack-sprites`      | pack images into a sprite sheet plus an atlas (engine formats) |
| [`sprite-packer`](tools/sprite-packer/README.md)           | `recolour-sprites`  | find a set's colour groups; write a recoloured copy by a look  |
| [`sprite-packer`](tools/sprite-packer/README.md)           | `tiled-set`         | tilesets and a project's types for Tiled, from one JSON list   |
| [`animation-builder`](tools/animation-builder/README.md)   | `build-animation`   | play a folder of images back as a gif, apng or animated webp   |
| [`prompt-forge`](tools/prompt-forge/README.md)             | `forge-prompts`     | expand one sprite prompt into variation prompts with an LLM    |
| [`comfy-batch`](tools/comfy-batch/README.md)               | `batch-comfy`       | render a batch of prompts through ComfyUI and collect them     |
| [`contact-sheet`](tools/contact-sheet/README.md)           | `contact-sheet`     | lay a folder of images out on one page; figures at one scale   |
| [`palette-extractor`](tools/palette-extractor/README.md)   | `extract-palette`   | read a palette (dominant colours, accents) out of images, JSON |

Each tool's README covers every flag, and each tool has an `examples/` folder you can run
(`pwsh examples/run.ps1` or `bash examples/run.sh`).

Run them from any folder: the app's environment holds all of them, and what they write lands where
you stand. With `$smidja` set to where you cloned the repository:

```powershell
uv run --project $smidja/apps/asset-workbench extract-frames clip.mp4
```

### Example: a video to a sprite sheet

Run on `clip.mp4`, a 5-second clip of a character against white; put one of your own in its place:

```powershell
cd tools/frame-extractor

uv run extract-frames clip.mp4
uv run --project ../frame-picker pick-frames frames/clip --unique --pick sharpest
uv run --project ../background-remover remove-background picked/clip --soft 40 --despill
uv run --project ../sprite-packer pack-sprites cutouts/clip --trim
uv run --project ../animation-builder build-animation cutouts/clip --fps 8 --hold last=400
```

```
124 of 124 decoded frames
written to frames\clip

7 of 124 frames
written to picked\clip

frame_000004_t0.167s.png: 640x640, #ffffff: 52% cleared (209590 pixels, 3054 faded)
...
7 images, 51% cleared overall
written to cutouts\clip

7 sprites packed into 1920x1920 (grid, 3x3 of 640x640 cells, 63% used)
written to sheets\clip.png and sheets\clip.json

7 frames, 1180ms, gif 640x640, loops forever
written to anims\clip.gif and anims\clip.json

note: gif stores delays in hundredths of a second, so 6 of 7 frames moved and the
      animation runs 1180ms rather than 1150ms. For exact timing:
        build-animation <folder> --format webp
```

124 frames down to 7, the background found from each image's border. Every stage takes
`--dry-run` to report what it would do and write nothing.

## The repository

```
apps/asset-workbench/   Smidja Studio: the app (FastAPI + Preact, TypeScript per file)
apps/workbench-mcp/     an MCP server (Go) that offers an agent the app's board tools, and
                        smidjactl, which offers them to a terminal
apps/desktop-shell/     the installed app's window (Go, Wails v3): starts the server, shows its page
tools/                  the fourteen command-line tools
libs/                   sprite-workbench (the build stages), the workbench-* libraries, and
                        export-model with one export-* adapter per engine, and export-tiled
schemas/workbench-api/  the app's HTTP API as an OpenAPI 3.1 schema, and its agent tools
docs/                   design system, specs, decisions, next steps, and guide/: the user docs
                        and guide the app and the site show
samples/                real ComfyUI workflows the tests load
site/                   the project page (its docs are a copy of docs/guide/)
```

Every Python project is its own [uv](https://docs.astral.sh/uv/) project with its own lockfile
and `.venv`; there is no workspace. The tests run in Docker: `task test` (or `python
scripts/affected-tests.py --run`) runs those a change can break, `task test:all` every suite;
workbench-mcp's run through its `test.sh` (`task mcp:test`).
How a tool is built, tested and documented is in [CONTRIBUTING.md](CONTRIBUTING.md).

## License

[MIT](LICENSE). The Windows setup also contains parts under the GPL (x264 and x265, inside PyAV's
FFmpeg); their source goes out with every release, and [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)
lists what it carries.
