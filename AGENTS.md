# Working in this repo

Nine tools in two lanes, plus two libraries the browser tool is built on.
Five command-line tools turn a video into a sprite sheet, or into an
animation. Three more start from an idea instead of footage: prompt-forge
expands one sprite prompt into a batch of variation prompts with an LLM,
comfy-batch renders them through a running ComfyUI, and contact-sheet lays a
folder of renders out on one page with their prompts and seeds. The ninth,
asset-workbench, drives all eight from a browser. Its two libraries are
sprite-workbench, the pick, edit, pack and animate stages (pages, routes and
the code under them) it runs for the build half of its flow, and
workbench-core, its localhost server scaffolding. sprite-workbench was an app
of its own until it was retired in favour of asset-workbench; the last such
version is tagged `sprite-workbench-standalone`. Beside them,
asset-workbench-api describes asset-workbench's HTTP API as an OpenAPI schema.
All twelve are separate uv projects that happen to share a repository. There is
no workspace, no root environment, and no shared package among the
command-line tools.

```
frame-extractor -> frame-picker -> background-remover -> cutouts/
                                                           |-> sprite-packer
                                                           `-> animation-builder

prompt-forge -> comfy-batch -> renders/ -> contact-sheet

asset-workbench  -> serves prompt-forge, comfy-batch and contact-sheet as one set
                    of pages, and, through sprite-workbench's build stages,
                    frame-extractor, frame-picker, background-remover,
                    sprite-packer and animation-builder, saving what the
                    commands would
```

docs/design/ is the design system asset-workbench and sprite-workbench's pages
share. docs/spec/ holds the conventions CONTRIBUTING.md delegates to;
docs/spec/ui-components.md says which shared component a page's control must be, so
never hand-roll a dropdown, number field or switch.

`README.md` is the tour. `CONTRIBUTING.md` is the spec for how a tool is built
and is the authority when this file is vaguer. Read the tool's own README before
changing it.

## Where work happens

Inside a tool's folder, never at the root. Each project has its own lockfile and
its own `.venv`, so syncing one leaves the others alone.

```powershell
cd tools/sprite-packer
uv sync                  # optional; uv run syncs on demand
uv run pytest
uv run pack-sprites frames/run
```

To run a sibling tool without leaving the folder you are working in:

```powershell
uv run --project ../frame-picker pick-frames frames/run --unique
```

Examples in the docs are PowerShell on Windows. Nothing in the tools is
platform-specific.

## How a tool is put together

```
sprite-packer/
  pyproject.toml          hatchling, the console script, [tool.uv] native-tls
  .python-version         3.11
  .gitignore              its own output folder
  README.md
  src/sprite_packer/
    __init__.py           re-exports the public API, __all__ sorted
    __main__.py           python -m sprite_packer
    cli.py                argument parsing and reporting
    images.py             finding and ordering the inputs
    layout.py, sheet.py   the actual work
  tests/
  examples/
    README.md             every documented command, with its real output
    input/                committed sample images, tracked
    result/               committed output, only where a picture is the point
    run.ps1, run.sh       run the lot into examples/out/
```

**The library comes first and the CLI sits on top.** `cli.py` parses arguments,
calls into the library, and prints the summary. It holds no logic of its own.
Every tool has to stay importable as well as runnable.

`images.py` is deliberately duplicated across tools rather than shared. Do not
factor it out into a common package; the projects are meant to stand alone.
sprite-workbench and asset-workbench are the two exceptions on dependencies:
sprite-workbench consumes frame-extractor, frame-picker, background-remover,
sprite-packer and animation-builder as libraries, and asset-workbench
consumes prompt-forge, comfy-batch and contact-sheet, each through uv path sources in its
`pyproject.toml`. asset-workbench also consumes sprite-workbench, whose
pick, edit, pack and animate stages and routes it runs for the build half of
its flow (it repeats sprite-workbench's own path sources, since uv reads those
from the root project only); sprite-workbench knows nothing of it, and gives
any host the same two seams (its routers' dependencies and `SaveFlow`).
asset-workbench also consumes workbench-core, its localhost server scaffolding
(server, loopback-only middleware, atomic JSON writes); nothing else may
depend on it. The tools they consume know nothing about them, and no other
cross-dependency is wanted. sprite-workbench has no command and no examples/
of its own: it is a library, and asset-workbench's tests/e2e/ drive its pages.

asset-workbench alone takes `sqlmodel` and `alembic`, for the catalog (what a game
needs and which of it exists): one SQLite file per project, with entities, a
repository and migrations under `src/asset_workbench/catalog/`. The migrations ship
in the package and run when the file is first opened; a change to an entity gets a
new revision there (`catalog/alembic.ini`), and a test fails when the two disagree.
Every other tool keeps its state in JSON.

`[tool.uv] native-tls = true` is in every `pyproject.toml` with a comment
explaining it. This machine sits behind a TLS-inspecting proxy. Do not remove it.

## Conventions to match

- `main(argv: list[str] | None = None) -> int`. Exit `2` for bad usage, a bad
  path, or refusing to overwrite; `1` when the library raised; `0` on success.
- Errors print as `error: {message}` on stderr. No logging module, no rich.
- `build_parser()` is separate from `main`, uses `RawDescriptionHelpFormatter`,
  and carries an `epilog` of lowercase prose sections ending in `examples`.
- Shared flags keep their spelling everywhere: `-o/--output`, `--dry-run`,
  `--force`, `-q/--quiet`, `--recursive`, `--sort`.
- Natural sort is the default, so `frame_2` comes before `frame_10`.
- `--dry-run` does all the reading and the arithmetic and writes nothing, but
  returns the same manifest a real run would.
- Every writer leaves a manifest recording the source, the settings, and one
  entry per file. A folder of files gets `manifest.json` inside it; a single
  file gets a `.json` sidecar beside it.
- Say what actually happened. When a format rounds a number or an encoder drops
  a frame, the summary reports it rather than letting the manifest imply
  otherwise.
- Advisory `note:` hints fire when a result looks wrong and name the exact
  command that would fix it.
- Type hints on public signatures, `from __future__ import annotations` at the
  top of every module. Comments explain why, not what.

## Tests

`uv run pytest` from inside the project you changed. Suites generate their own
inputs — PNGs drawn in code, an mp4 encoded on the fly — so there are no fixture
files and no network access. One test module per source module. The CLI is
driven as a subprocess via `python -m <package>`, asserting on the exit code and
stderr. Test names are full sentences.

Every tool has tests for the happy path, `--force` refusal, `--dry-run` writing
nothing, a missing input, and bad values.

## Documentation

Each tool's README follows the same order: what it does, setup, usage with a
couple of worked variations, how it decides whatever it decides, an options
table, the output it writes, how to use it as a library, and tests.

**Examples must be real.** Run the command and paste what it actually printed.
Update the root README when a tool joins the chain or a stage's role changes.

`examples/` carries that rule to its conclusion: every command in
`examples/README.md` is in `examples/run.ps1` and `examples/run.sh`, and the
output quoted under it is what the scripts print. Change a flag and the examples
are rerun, not edited. Sample inputs come from `samples/fox-girl.mp4`,
downscaled to 128x128 so a folder of them is worth committing. The README links
to `examples/README.md` between its usage section and whatever it explains next.

## The API schema

asset-workbench-api is a schema package, not a tool: no command, no examples/,
and it depends on nothing. Its source is the YAML under `schema/`;
`src/asset_workbench_api/openapi.yaml` and `docs/api.html` are generated by
`bundle-schema.sh` and `generate-docs.sh` (Redocly, through npx or Docker) and
are never edited by hand. A change to asset-workbench's routes, their bodies or
their answers changes the schema in the same commit: the schema's tests run
the real app through `tests/probe_app.py` and fail when the two differ.

## Housekeeping

Output folders — `frames/`, `picked/`, `cutouts/`, `anims/`, `sheets/`,
`prompts/`, `renders/`, `out/` — are ignored anywhere in the tree, since the
tools are usually run from one place.
A new tool adds its own folder to both its `.gitignore` and the root one. Check
`git status` is clean of generated files before committing.

`examples/out/` is caught by the `out/` rule, which is the whole reason the
runner writes there. `examples/input/` and `examples/result/` are tracked, so
avoid naming anything under `examples/` after an output folder — an `input/`
renamed to `frames/` would vanish from git without a word.

`samples/fox-girl.mp4` is a 640x640 clip, 5.2 seconds at 24 fps, and is
what the documented end-to-end run uses.
