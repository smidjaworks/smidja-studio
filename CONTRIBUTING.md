# Contributing

The fourteen tools are separate projects that happen to live in one repository.
Work happens inside a tool's folder, not at the root.

## Setup

```powershell
cd tools/sprite-packer
uv sync
```

Each project has its own lockfile and its own `.venv`, so syncing one leaves the
others alone. `uv run` syncs on demand, so this step is optional.

## Task

The commands below are also gathered in `Taskfile.yml` files for
[Task](https://taskfile.dev) (`winget install Task.Task`), run from the root:

```powershell
task --list                          # every task, with what it does
task check                           # ruff format, ruff check --fix, the affected tests
task tool:test TOOL=sprite-packer    # one tool's suite, in Docker
task workbench:test AREA=frames      # one asset-workbench area, in Docker on two workers
task run                             # the desktop app from the checkout: the server in Smidja Studio's window
task workbench:dev                   # serve the workbench
task run:dev                         # the same from its .venv; uv sync only when a pyproject.toml/uv.lock changed
task schema:types                    # types/api.d.ts, skipped while schema/ is unchanged
task types DIR=libs/workbench-flags  # one project's type check (basedpyright)
task gen                             # every generated file rewritten, after a merge or a rebase
task docker:prune                    # the test volumes of checkouts that are gone
```

A task only calls the command written here, in the project's folder, so everything
still works without Task. A new command worth repeating gets a task beside it.

## Tests

```powershell
python scripts/affected-tests.py --run              # what the diff against main can break
python scripts/docker_tests.py tools/sprite-packer  # one project's suite
```

From the repo root, in Docker (the host's antivirus gets in the way; see below), for the
project you changed. The suites generate their own inputs —
PNGs drawn in code, an mp4 encoded on the fly — so there are no fixture files to
keep in step and no network access is needed. Each one tests the geometry or the
maths directly, then runs the tool end to end and checks what landed on disk.

asset-workbench's suite is large, so it runs on two workers and every
test carries the marker of its area (`-m frames`, `-m "make or refine"`, `-m "not e2e"`).
`python scripts/affected-tests.py --run`, from the repo root, runs only the projects and areas
that the diff against `main` can break (of the browser tests the `smoke` set and the files the
diff edits; `--full` for all of the areas'; for a page file, of the regular tests those that read
the page), and `--run --failed` only what failed in the last
run. A run takes three cores at most and runs queue, one at a time whichever checkout started them. When a Docker engine answers, it runs them in a Linux
container (`docker/tests/Dockerfile`: Playwright's Chromium, uv, node with the page's esbuild
and tsc, the host's root certificates) with the working tree streamed in, so the antivirus on a Windows machine never
sees what a run makes; what holds only on Windows (asset-workbench's `windows` tests, when the
change can touch them, and workbench-fs') then runs on the host. `--host` runs everything on the host; with no Docker engine
answering, `--run` refuses rather than fall back to it. One file or test:
`python scripts/docker_tests.py <project> <pytest args>` (`task test:docker`). The layout and markers are in
`apps/asset-workbench/tests/README.md`.

## asset-workbench's backend: base and feature folders

`apps/asset-workbench/src/asset_workbench/` is a base (the models, the stores, the clients,
the web plumbing: the top-level modules, `services/`, `web/`, `catalog/`, `exports/`,
`audit/`) and the areas that stand on it. Each area is its own folder,
`features/<area>/`: its services at the top of it, its routes in `features/<area>/routes/`,
and `web/app.py` mounts each area's routers from there. Every area has its folder.
`tests/core/test_boundaries.py` holds the import rules; they, and how to add an area, are in
`apps/asset-workbench/tests/README.md` (What may import what).

What the server says to a model is a model prompt, a file under `model_prompts/` in the base
(`docs/spec/model-prompts.md`), never a string in an area's code: a new writer adds its files
there and takes a `Render` (`model_prompts.render` from its route, a fake in its test).

## Style: ruff

Every project's Python is linted and formatted by [ruff](https://docs.astral.sh/ruff/), with
the one config at the repo root, `ruff.toml` (line length 100, Python 3.11). No project
depends on ruff; the version `ruff.toml` pins runs through uvx:

```powershell
uvx ruff@0.17.5 format .          # from the root or inside a project
uvx ruff@0.17.5 check --fix .
```

Each project's `tests/test_style.py` (the same file everywhere; asset-workbench's sits in
`tests/core/`) runs both checks on that project and fails on what they find; uvx fetches the
pinned ruff the first time, then works offline. `affected-tests.py` checks the changed files
first. To have it done at every commit, opt in to the hook once per clone (worktrees share it):

```powershell
git config core.hooksPath scripts/git-hooks
git config blame.ignoreRevsFile .git-blame-ignore-revs   # blame skips the big reformat
```

The hook formats and fixes the staged Python and, when ruff changed anything, stops the
commit so the change can be looked at and staged. A rule is turned off in `ruff.toml` with
a comment saying why, never file by file; a single exception is `# noqa: CODE -- reason`.

## Types: basedpyright

Every project's `src` is type-checked by [basedpyright](https://docs.basedpyright.com/), at
the level its `pyproject.toml`'s `[tool.basedpyright]` names. No project depends on it; the
pinned version runs through uvx, against the project's own environment:

```powershell
cd libs/workbench-flags
uvx basedpyright@1.40.2 --pythonpath .venv/Scripts/python.exe   # or: task types DIR=libs/workbench-flags
# .venv/bin/python on Linux and macOS
```

Each project's `tests/test_types.py` (the same file everywhere; asset-workbench's sits in
`tests/core/`) runs it and fails on what it finds. `pythonPlatform = "All"` gives the same
answer on Windows and in the Docker image. Bumping the pin: change it in every copy of
`test_types.py`, in `Taskfile.yml` and here.

- **The levels.** `standard` everywhere to start; a project moves to `strict` once it is clean
  there, and never back. Strict is the goal: no `Unknown`, so no bare `dict` or `list` in a
  signature and no unannotated parameter. Strict today: every lib but sprite-workbench
  (export-model, -json, -unity, -aseprite, -tiled, -godot, and workbench-agent, -audit, -core,
  -events, -export, -files, -flags, -llm, -prompts, -sync, -websearch); the tools and the app
  are at standard.
- **Signatures at standard.** A project at `standard` still checks its signatures as strict
  does: asset-workbench and sprite-workbench turn on `reportMissingTypeArgument` (a bare `dict`
  or `list`), `reportUnknownParameterType` (a parameter or return with no type, or a partly
  unknown one) and `reportExplicitAny` (an `Any` written out) in `[tool.basedpyright]`. What
  broke them when they came in (2026-11-18) is in the baseline; an `Any` that means anything
  carries `# pyright: ignore[reportExplicitAny] -- reason`.
- **Baselines.** A project that is not clean yet keeps its errors in
  `.basedpyright/baseline.json` (today asset-workbench and sprite-workbench, at `standard`).
  Errors in it are not reported; anything new is. The file only shrinks: fixing a file's
  errors and running `--writebaseline` takes them out, in the same commit. Never write it to
  hide a new error. basedpyright drops what was fixed on its own; after moving a line that
  holds a recorded error, `--writebaseline` records it at its new place, and the file's count
  of each rule must not grow.
- **Shapes, not `dict`.** A JSON shape that crosses a function (a board item, a chat message,
  an export's frame) is a `TypedDict`; an internal value that never meets JSON is a frozen
  `dataclass`. JSON read from disk or the wire is `object` until it is checked:
  `isinstance`, then `cast("dict[str, object]", value)`. `Any` is for what truly takes
  anything, not for silencing.
- **Turning a rule off.** In `[tool.basedpyright]` with a comment saying why (workbench-events
  turns off `reportIncompatibleVariableOverride`: a kind narrows `Event.kind` to its literal,
  pydantic's own pattern). For one line, `# pyright: ignore[rule] -- reason`.
- Every package ships `py.typed`, so its users read its types.

A function stays small: at most ten branches (`C901`) and fifty statements (`PLR0915`), for
every file; there is no baseline left, so a function that grows past either is split in the
same commit.
To move to a newer ruff, change `required-version` in `ruff.toml` and the version above,
then run `format` and `check --fix` over the repo in a commit of their own.

## Secrets: gitleaks

Nothing leaves the machine holding a secret or personal information. [gitleaks](https://github.com/gitleaks/gitleaks)
checks for it with its own secret rules plus the repo's, in `.gitleaks.toml`: Windows and
Git Bash home folders, and email addresses other than the published author one. It runs
before a push and before a release, never at commit time. It is pinned to 8.30.1:

```powershell
go install github.com/zricethezav/gitleaks/v8@v8.30.1   # or: winget install Gitleaks.Gitleaks
task hooks:push        # once per clone: the pre-push hook only, not the ruff pre-commit one
task secrets           # by hand: all history, then staged and unstaged changes
```

The hook (`scripts/git-hooks/pre-push`) scans only the commits being pushed and stops the push
on a finding. `core.hooksPath` turns it on along with the ruff hook. `installer/build.ps1` runs
the `task secrets` scan before it stages anything. A real secret is rotated first, then taken out of
history. A finding that is looked at and allowed to stay goes in `.gitleaksignore` by its fingerprint,
with a comment saying why.

## Releasing

A release is Smidja Studio's Windows setup on a GitHub release, tagged
`asset-workbench-v<version>`. The app's update check reads the latest one. There is no CI:
`scripts/release.py` (or `task release -- <version>`) does it from this machine.

1. Pick the version: a fix raises the patch (1.0.1), anything new the minor (1.1.0); a
   `-rc.1` suffix makes a prerelease, which the update check never offers.
2. Write the notes, what changed for a user, in a Markdown file outside the repository (say
   `notes.md`): they become the release notes on GitHub and in settings › updates. They must
   not be empty or longer than GitHub takes (125,000 characters). `git log` since the last
   `asset-workbench-v*` tag is where to read what changed.
3. `task release -- 1.1.0 --notes notes.md --dry-run` builds the setup, writes the notes to
   `apps/asset-workbench/installer/build/release-notes-1.1.0.md` and puts every file back.
4. `task release -- 1.1.0 --notes notes.md` on a clean `main` even with `origin`. It raises the version in every
   project at the app's version and in workbench-mcp and smidjactl (a lib that keeps its own version, such as
   workbench-agent, is left alone). It writes the same into each `uv.lock` and checks it with
   `uv lock --check`. It packs the source of the setup's GPL parts (`scripts/release-sources.py`, about
   240 MB, downloaded once), without which it stops, builds the setup (`installer/build.ps1`: the secret scan, the smoke test, the `.sha256`) and
   commits `Release 1.1.0`. After a typed `yes` it tags, pushes `main` and the tag, and makes
   the GitHub release with the setup, its `.sha256`, the sources and the notes. Last, it checks that
   `releases/latest` carries all three files.

It needs what `installer/build.ps1` needs, and [gh](https://cli.github.com/) signed in
(`winget install GitHub.cli`, `gh auth login`). The setup is not code-signed yet, so the notes
say how to get past SmartScreen; `AW_SIGN_COMMAND` signs it once there is a certificate
([installer](apps/asset-workbench/installer/README.md#signing)). A refused step changes nothing
before the commit; after it, `git reset --hard HEAD~1` undoes an unpublished release.

## How a tool is put together

All fourteen have the same shape:

```
sprite-packer/
  pyproject.toml          project metadata, dependencies, the console script
  .python-version         3.11
  .gitignore              its own output folder
  README.md
  src/sprite_packer/
    __init__.py           re-exports the public API
    __main__.py           python -m sprite_packer
    cli.py                argument parsing and reporting
    layout.py, ...        the actual work
  tests/
  examples/               sample inputs, the commands, and what they printed
```

The library comes first and the CLI sits on top of it. `cli.py` parses
arguments, calls into the library, and prints the summary; it holds no logic of
its own. That is what makes every tool importable as well as runnable, and it is
worth preserving. How `cli.py` itself is arranged — the parser split, the
`UsageError` idiom, the five moves of `main` — is specified in
[`docs/spec/cli-conventions.md`](docs/spec/cli-conventions.md).

The public API is whatever `__init__.py` lists in `__all__`. Keep that list
sorted and keep it honest — the READMEs document it as the supported surface.

## Adding a tool

Copy the shape above. The details that are easy to miss:

- `[project.scripts]` in `pyproject.toml` declares the command, pointing at
  `<package>.cli:main`.
- The build backend is hatchling.
- `system-certs = true` under `[tool.uv]`. This machine sits behind a
  TLS-inspecting proxy, so uv has to trust the system certificate store rather
  than its own bundled roots. Every project carries it with a comment saying so.
  On a command line it is `--system-certs`, in the environment `UV_SYSTEM_CERTS`.
  All three came with uv 0.11.0, which renamed `native-tls`: an older uv warns of
  an unknown field and ignores the project's `[tool.uv]` settings, and refuses the flag.
- The tool's `.gitignore` lists its own output folder. The root `.gitignore`
  also catches `frames/`, `picked/`, `cutouts/`, `cleaned/`, `anims/`, `sheets/`,
  `prompts/`, `renders/` and `palettes/` at the repo root and at each project's top level
  (where the tools are run from), and `out/` anywhere; a code folder of the
  same name deeper down (`features/frames/`) stays tracked.
- The chain tools stay standalone: no tool depends on a sibling. Only the
  consumers, sprite-workbench and asset-workbench, point at the tools they drive
  with `[tool.uv.sources]` path entries — a new tool does not get to do that
  unless it, too, is a consumer rather than a stage. The one library a tool may
  take is an export adapter (`libs/export-model` and `libs/export-<engine>`):
  sprite-packer's `--export` and its `tiled-set` write through them, so an
  engine's format lives in one place. Nothing else.
- `examples/` holds `README.md`, an `input/` of committed sample images, a
  `run.ps1` and a matching `run.sh` that run every command in that README, and a
  `result/` only where the output is a picture worth looking at. The runners
  write to `examples/out/`, which the `out/` rule already ignores. Nothing under
  `examples/` may be named after an output folder, or git will swallow it.
  asset-workbench has none: its stages need a live LLM and ComfyUI, so there is
  nothing to run headless.

If it writes a folder of files, write a `manifest.json` beside them recording
the source, the settings used, and one entry per file. That is what lets the
next stage in the chain trace a frame back to its moment in the video, and what
`--force` goes by when it takes out the last run's files
([cli-conventions](docs/spec/cli-conventions.md#what-a-folder-command-replaces-deletes-and-leaves)).

### Manifests

A path a manifest writes is `/`-separated on every system, and one naming the folder or file it
was made from is relative to the manifest's own folder (absolute only when no relative path
reaches it, another drive), so a manifest names no drive or home folder and still reads when the
whole tree moves or is opened on another system. sprite-packer (`paths.folder_seen_from`),
animation-builder, background-remover, frame-sizer, frame-placer, frame-warper and sprite-cleaner write `source.dir`; frame-picker and
frame-sequencer write `source.folder` and each frame's `source`, frame-extractor `source.path` (the video), contact-sheet `source` and
`settings.captions_from` (a list when several folders had a manifest), comfy-batch `source.prompts_file`, the same way under their old keys.
comfy-batch's `saved_as` is the file as written (from where the run started) and
palette-extractor's `source` stays absolute, as its schema says; both are `/`-separated.
contact-sheet, the one tool that reads paths back from a manifest, splits them on `\` as well as
`/`, so a manifest written before still reads. Every text file a tool writes is written with
`newline="\n"` (LF on every system, as the export adapters' goldens are), and a natural sort
breaks a tie of case (`Walk_1`, `walk_1`) on the exact name.

## Flags

Shared across the tools, and worth keeping consistent in a new one:

| flag           |                                                                                                                         |
| -------------- | ----------------------------------------------------------------------------------------------------------------------- |
| `-o, --output` | where to write                                                                                                          |
| `--dry-run`    | report what would happen, write nothing                                                                                 |
| `--force`      | write into a non-empty directory, or overwrite; a tool that writes a folder of frames replaces its last run's there     |
| `-q, --quiet`  | no per-item output and no summary                                                                                       |
| `--recursive`  | include subfolders                                                                                                      |
| `--sort`       | `natural`, `name`, `mtime` or `none`, natural by default                                                                |

Natural sort is the default everywhere, so `frame_2` comes before `frame_10`.

## Copies that stay

Some code is written twice on purpose. Do not factor these out; a fix to one copy is made to
each copy by hand.

| What                                                                                                                                                              | Where                                                                                                                                                                                                                                 | Why it stays                                                                                                                                                                          |
| ----------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `images.py`                                                                                                                                                       | animation-builder, background-remover, comfy-batch, contact-sheet, frame-picker, frame-placer, frame-sequencer, frame-sizer, frame-warper, palette-extractor, sprite-cleaner, sprite-packer; grown to each tool's needs               | tools stand alone and share no package                                                                                                                                                |
| the CLI helpers (`UsageError`, `_make_progress`, `parse_color`, `parse_size`, `_require_directory`, `_refuse_existing`, `_refuse_dirty_dir`, `_add_shared_flags`) | the tools' `cli.py` (sprite-packer's `parse_cell`/`parse_color` and animation-builder's `parse_size` in their `parsing.py`); their shapes are in [cli-conventions](docs/spec/cli-conventions.md#helpers-that-are-copied-never-shared) | the same; the copies keep one name, signature and why-comment                                                                                                                         |
| grid detection                                                                                                                                                    | `background-remover/grid.py`, `sprite-cleaner/grid.py` and `frame-sizer/pixelsnap.py`, copied from `sprite-packer/pixelsnap.py` (each says so)                                                                                        | the same                                                                                                                                                                              |
| `tests/test_style.py`, `tests/test_types.py`                                                                                                                      | every project, byte for byte (asset-workbench's in `tests/core/`); a basedpyright pin bump changes every `test_types.py`                                                                                                              | each project checks itself                                                                                                                                                            |
| the alembic `env.py` and migrations setup                                                                                                                         | `asset_workbench/catalog/migrations/` and `asset_workbench/audit/migrations/`                                                                                                                                                         | the audit trail is kept apart from the catalog                                                                                                                                        |
| the registry pattern (listed twice refused, `Unknown*` errors, overrides applied on top)                                                                          | workbench-flags, workbench-prompts, workbench-llm, export-model's `Registry`, workbench-websearch's `ProviderRegistry`                                                                                                                | libs share no code they do not already depend on; keep the vocabulary alike (websearch's, the fifth, came with no ADR: it now speaks llm's words); a sixth copy is an ADR for one lib |
| the ASGI type aliases                                                                                                                                             | `workbench_core/middleware.py` (from Starlette), `workbench_audit/middleware.py` (stdlib-only)                                                                                                                                        | workbench-audit stays stdlib-only                                                                                                                                                     |
| what an earlier run left (`earlier.py`)                                                                                                                           | every tool that writes a folder of frames ([the rule and the list](docs/spec/cli-conventions.md#what-a-folder-command-replaces-deletes-and-leaves)); only `_OWN` and `_LIST`, the keys of its own manifest, differ                    | tools stand alone and share no package                                                                                                                                                |
| the atomic writer (a temp name per write, fsync, retry on Windows, the temp removed)                                                                              | workbench-fs's `FileSystem.write_bytes` (the original, which every lib takes), `sprite_packer/atomic.py` (`write_together` puts several in place, for tiled-set), palette-extractor's `palette._write_atomic`                         | tools stand alone and share no package                                                                                                                                                |
| what a file may be named on every system, and which two paths are one file                                                                                        | workbench-fs's `names.py` and `FileSystem.key` (the original, which every lib and the app take), `sprite_packer/tiled_list.py` (`_NOT_IN_A_NAME`, `_DEVICES`, `file_key`)                                                             | tools stand alone and share no package                                                                                                                                                |

Anything else written twice is a duplicate to fold, in its own project or into base (asset-workbench's
`tests/core/test_boundaries.py` says where shared app code may live).

## Documentation

Every tool's README follows the same order: what it does, setup, usage with a
couple of worked variations, a link to `examples/`, how it decides whatever it
decides, an options table, the output it writes, how to use it as a library, and
tests. Prose is plain and declarative. Examples are real — run the command and
paste what it actually printed.

That last rule is what `examples/` is for. Every command in an
`examples/README.md` also appears in `examples/run.ps1` and `examples/run.sh`,
and the block quoted under it is what the scripts print. When a flag changes,
rerun the script and paste the new output rather than editing the old one by
hand. The sample images all come from one clip, downscaled to
128x128 so that a folder of them is small enough to commit.

Update the root README when a tool joins the chain or a stage's role changes.
