# Working in this repo

Sprite and asset tooling for games. Every project is its own uv project (own
`pyproject.toml`, lockfile and `.venv`); there is no workspace, no root
environment and no shared package.

```
apps/
  asset-workbench/        browser app that drives everything below (FastAPI + Preact)
  workbench-mcp/          MCP server for the boards (Go): relays the running app's agent tools; and
                          smidjactl, the same tools as commands of a terminal
  desktop-shell/          the installed app's window (Go, Wails v3): starts the server, shows its page
tools/                    command-line tools, each importable and runnable
  frame-extractor -> frame-picker -> background-remover -> cutouts/ -> frame-sizer -> sized/
                                                                                    |-> sprite-packer
                                                                                    `-> animation-builder
  frame-sequencer         frames/ -> sequenced/, the frames named, in order; instead of frame-picker
  sprite-cleaner          cutouts/ -> cleaned/, stray pixels taken out; optional, before frame-sizer
  frame-placer            cutouts/ -> placed/, each frame cut at its own place; optional, before frame-sizer
  frame-warper            cutouts/ -> warped/, laid on an isometric floor or wall, or pulled to four corners;
                          optional, last before sprite-packer
  prompt-forge -> comfy-batch -> renders/ -> contact-sheet
  palette-extractor       any image(s) -> palettes/<name>.json
schemas/
  workbench-api/          OpenAPI schema of asset-workbench's HTTP API, and its agent tools
libs/
  sprite-workbench/       pick, edit, sheet (pack + animate) and layers stages, a set's versions
  workbench-core/         localhost server scaffolding
  workbench-events/       activity log events: typed, versioned, upgraded on read
  workbench-agent/        tools a model may call: registry, a turn (PydanticAI), the chat
  workbench-audit/        audit trail: @audited, call context, middleware, sink
  workbench-export/       writing exports: names, game folders, bundles
  workbench-files/        files handed in, checked: declared kinds, content sniffed (puremagic), limits, probes
  workbench-fs/           files on every system: paths compared and read as typed, files written whole, the JSON store, names
  workbench-flags/        feature flags: registry, switches, what is enabled
  workbench-llm/          LLM providers and what their models can do
  workbench-prompts/      model prompts as files: registry, templates, overrides
  workbench-sync/         server-written documents: operations, merge, change bus
  workbench-voice/        voices, spoken lines and sound effects: the client of smidja-voice, held to its contract
  workbench-websearch/    web search and page reading behind one interface: Tavily, smidja-search
  export-model/           an export in no engine's words, and the engine Adapter
  export-{godot,unity,aseprite}/   one engine adapter each
  export-tiled/           tilesets and a project's types for Tiled: what sprite-packer's tiled-set writes
docs/                     design/ (design system), spec/ (conventions), adr/ (decisions), demos/,
                          research/, guide/ (the user docs and guide: sources, build.py, the built html/)
                          two sets: everything but guide/ is for whoever changes the code,
                          guide/src is for whoever uses the app, in another voice
samples/                  workflows/ (ComfyUI exports)
site/                     the public project page: static HTML + CSS, published by hand to
                          gh-pages; its docs/ are a copy docs/guide/build.py writes
```

Libs marked stdlib-only in their README stay that way. No lib knows the app.

## Dependencies

- Tools stand alone and know nothing about their consumers. `images.py` is
  copied between tools on purpose; never factor it out. The one exception:
  sprite-packer takes the export adapters; no tool takes any other lib.
- `libs/sprite-workbench` consumes frame-extractor, frame-picker, frame-sequencer,
  background-remover, sprite-cleaner, frame-placer, frame-sizer, frame-warper, sprite-packer and
  animation-builder as libraries, and
  records its saves as workbench-events. Its files go through workbench-fs. Pixel work a tool could do is that tool's: sprite-workbench
  wraps it (`size`, `resize`, `place`, `warp`, `sequence`, `anchors` are facades), a tool's coded `ValueError` said as an
  `Invalid` through `refusals.invalid_on`.
- `apps/asset-workbench` consumes prompt-forge, comfy-batch, contact-sheet, palette-extractor,
  sprite-workbench, workbench-core, workbench-events, workbench-agent,
  workbench-audit, workbench-export, workbench-files, workbench-fs, workbench-flags, workbench-llm,
  workbench-prompts, workbench-sync, workbench-voice, workbench-websearch, export-model,
  export-godot and export-unity, all through uv path sources. It repeats
  sprite-workbench's (frame-sizer and sprite-cleaner among them) and sprite-packer's own path sources (the export
  adapters too), since uv reads those from the root project only.
- Only asset-workbench takes workbench-core, `sqlmodel` and `alembic` (the
  catalog). Changing an entity needs a new alembic revision; a test fails when
  they disagree.
- Exports (`src/asset_workbench/exports/`, or an area's `features/<area>/exports/`)
  answer a `workbench_export.FileSet`; anything written into a user's game folder
  goes through `GameFolder`, never by hand. workbench-export knows nothing of the
  app: catalog words and engine formats stay out of it. An engine's format lives
  only in its adapter (`libs/export-<engine>`): pure, model in and text out,
  knowing nothing of the app or the catalog, with golden files. What is exported
  and what is held back stays the app's.
  See [exports/__init__.py](apps/asset-workbench/src/asset_workbench/exports/__init__.py).
- A file handed in is checked through `uploads.py` (a `workbench_files` registry and
  `uploads.read`), never decoded, measured or sniffed by hand in a route. workbench-files
  knows nothing of the app, Pillow or PyAV: those are probes the app plugs in. A new kind of
  file is a `Kind` declared, not a new check
  ([ADR 0002](docs/adr/0002-uploads-checked-by-workbench-files.md)).
- Audited calls are marked with `@audited` (or `audited_calls`), never on a tool
  itself; the trail is `audit.sqlite3` with its own alembic history. Only
  changing requests are logged ([log](docs/spec/sections/log.md)).
- Feature flags are listed once in
  [feature_registry.py](apps/asset-workbench/src/asset_workbench/feature_registry.py). Components never ask a
  flag: a registry entry is tagged `feature: "<id>"` and the accessor filters it
  ([shell](docs/spec/sections/shell.md)). `tests/ui/test_flags_boundary.py` holds who may import
  the flags. Not to be confused with `features/<area>/`.
- A document with more than one writer (the board) is written only by the server
  through `workbench_sync`; the page sends operations ([sync](docs/spec/sync.md)).
- workbench-mcp depends on no project's code; its tests run through `test.sh`
  ([mcp](docs/spec/mcp.md)). So does desktop-shell, the installed app's window: the page stays
  served by Python, and the page speaks to the window only through `lib/shell.ts`
  ([ADR 0008](docs/adr/0008-desktop-window-wails-shell.md)).
- Agent tools are described once in workbench-api (`schema/agent-tools/`, never
  words in code); `schemas/workbench-api/scripts/agent_tools.py` regenerates the app's
  `agent_tools.json` (a test fails while it is stale). Handlers live in
  `features/core/board_tools/`
  ([agent-tools](docs/spec/agent-tools.md)).
- Model prompts are files in `src/asset_workbench/model_prompts/<group>/<id>.md`,
  never inline; a changed prompt rewrites its golden file on purpose, and
  `tests/core/test_no_inline_prompts.py` keeps new literals out
  ([model-prompts](docs/spec/model-prompts.md)).
- An activity event kind lives in workbench-events' `kinds.py` and needs a
  `SHAPES` entry and a regenerated `events.yaml` (a test fails until both are
  done). Change a shape by raising `v`
  and registering an upgrader, never by editing old rows ([README](libs/workbench-events/README.md)).
- What differs between operating systems about files (comparing paths, a typed path, a file written
  whole, names) is asked of `workbench_fs`, by the app and the libs alike, never `os.path.normcase`,
  `expanduser` or a writer of your own; the tools stand alone and do not take it
  ([ADR 0011](docs/adr/0011-files-behind-workbench-fs.md)).
- What else differs is asked of `asset_workbench.platforms` (the server's programs), of a
  `_windows.go`/`_linux.go`/`_other.go` file (desktop-shell), of `lib/window_host.ts` (the page's
  window) or `lib/system.ts` (the page, about the server's system), never with a
  `sys.platform` check in place; `tests/core/test_platforms.py` holds the server's side
  ([ADR 0010](docs/adr/0010-os-specific-code-behind-platforms.md)).
- `site/` links into the repo; nothing links to or imports from it. The guide's one source is
  `docs/guide/`: the app serves its built `html/`, and `site/` carries a copy `build.py` writes,
  never edited by hand ([ADR 0003](docs/adr/0003-one-guide-in-docs-guide.md)). A setting's ?
  says its section's `> help:` line, never words of its own ([guide](docs/guide/README.md#help-lines)).
- The user pages (`docs/guide/src/`) are written for someone who has never seen the code:
  conversational, task by task, self-contained. They link to each other only, never to a spec,
  a README or source (the build stops), and the specs' terse voice stays out of them
  ([writing a page](docs/guide/README.md#writing-a-page)).
- `[tool.uv] system-certs = true` stays in every `pyproject.toml` (TLS-inspecting proxy); it needs uv 0.11.

## Where to look

Find the task, read its documents before the code. Every project has a README
too: read it before changing the project.

Tools:

- a tool's code, tests, README or examples: [CONTRIBUTING.md](CONTRIBUTING.md),
  the authority when this file is vaguer
- a new tool: [adding a tool](CONTRIBUTING.md#adding-a-tool), and the root
  [README](README.md) when it joins the chain
- a command line or a flag: [cli-conventions](docs/spec/cli-conventions.md)
- many single pictures cut from one list (`cut-list`): [sprite-workbench](libs/sprite-workbench/README.md#a-list-of-pictures-cut-list)
- tilesets and types for Tiled from one list (`tiled-set`): [sprite-packer](tools/sprite-packer/README.md#tilesets-for-tiled),
  the files' format [export-tiled](libs/export-tiled/README.md#tilesets-and-types-of-their-own); the levels
  themselves are made in Smidja Level, an app of its own ([ADR 0016](docs/adr/0016-levels-in-an-app-of-their-own.md))
- a ComfyUI workflow or pipeline: [comfy-batch](tools/comfy-batch/README.md),
  [samples/workflows](samples/workflows/README.md), [generate](docs/spec/sections/generate.md)

asset-workbench, the server:

- running it, its settings, what it keeps where: [its README](apps/asset-workbench/README.md)
- a section's behaviour: its spec, found in [docs/spec/sections/](docs/spec/sections/README.md)
- a route, body or answer: [workbench-api](schemas/workbench-api/README.md#changing-the-schema)
- a refusal: [errors](docs/spec/errors.md)
- a catalog entity or migration: [catalog](docs/spec/catalog.md#storage),
  [its section](docs/spec/sections/catalog.md)
- an export or an engine's format: [exports/__init__.py](apps/asset-workbench/src/asset_workbench/exports/__init__.py),
  [workbench-export](libs/workbench-export/README.md), [export-model](libs/export-model/README.md#an-adapter)
- what a model is sent: [model-prompts](docs/spec/model-prompts.md),
  [workbench-prompts](libs/workbench-prompts/README.md)
- an LLM provider or model: [workbench-llm](libs/workbench-llm/README.md),
  [the app's LLM section](apps/asset-workbench/README.md#llm-providers-and-models); the providers
  offered are `src/asset_workbench/providers.json`, what each model can do
  `src/asset_workbench/model_catalog.json`
- the web search, or another search provider: [workbench-websearch](libs/workbench-websearch/README.md)
- voices, spoken lines and sound effects: [sound](docs/spec/sections/sound.md), and the client,
  [workbench-voice](libs/workbench-voice/README.md); the model runs in smidja-voice, a repo
  of its own, known here only by the copy of its contract
- sounds nobody says, a character's or nobody's: [catalog](docs/spec/catalog.md#sound), the same client,
  [ADR 0015](docs/adr/0015-sound-effects-from-smidja-voice.md)
- agent tools and the board chat: [agent-tools](docs/spec/agent-tools.md),
  [workbench-agent](libs/workbench-agent/README.md), [ADR 0001](docs/adr/0001-agent-loop-on-pydantic-ai.md)
- the MCP server: [mcp](docs/spec/mcp.md), [workbench-mcp](apps/workbench-mcp/README.md); the same
  tools from a terminal, `smidjactl`: [ctl](docs/spec/ctl.md)
- a recipe, a step, a run or the recipes planner: [recipes](docs/spec/sections/recipes.md);
  a line of long jobs (the render line, the recipes line): `jobs/line.py`
- the board, or any document two writers change: [sync](docs/spec/sync.md),
  [workbench-sync](libs/workbench-sync/README.md), [board](docs/spec/sections/board.md)
- a file handed in (an upload, an import, a new kind of file): [workbench-files](libs/workbench-files/README.md),
  `src/asset_workbench/uploads.py`, [ADR 0002](docs/adr/0002-uploads-checked-by-workbench-files.md)
- a path compared, typed or written to, a JSON file read and written back, or a file name: [workbench-fs](libs/workbench-fs/README.md)
- a feature flag or a setting: [shell](docs/spec/sections/shell.md),
  [workbench-flags](libs/workbench-flags/README.md)
- the audit trail: [log](docs/spec/sections/log.md), [workbench-audit](libs/workbench-audit/README.md)
- an activity event: [workbench-events](libs/workbench-events/README.md)
- the frame places and stages (pick, edit, sheet = pack + animate, layers = compose) and a set's
  versions: [build](docs/spec/sections/build.md), [sprite-workbench](libs/sprite-workbench/README.md),
  [ADR 0004](docs/adr/0004-frame-set-versions.md)

The page:

- page code: [preact-conventions](docs/spec/preact-conventions.md), and
  [where a new file goes](docs/spec/preact-structure.md#where-a-new-file-goes)
- a control or component: [component-catalog](docs/spec/component-catalog.md) (which
  one to use), [ui-components](docs/spec/ui-components.md) (their contract, adding one)
- the look, tokens and themes: [docs/design/](docs/design/README.md) (a changed token
  reruns `python scripts/design-tokens.py`)
- arranging a place, a dialog, a drawer, settings: [patterns](docs/design/patterns.md)
- a label, hint or error sentence: [voice](docs/design/foundations/voice.md),
  [i18n](docs/spec/i18n.md)
- CSS that looks like a precedent: [drift](docs/design/drift.md) lists what already
  breaks the rules; do not copy it
- a vendored library: [vendor](apps/asset-workbench/src/asset_workbench/ui/static/vendor/README.md)

Around the code:

- tests, where one goes, markers, Docker: [tests/README.md](apps/asset-workbench/tests/README.md)
- commands: `task --list` ([Taskfile.yml](Taskfile.yml))
- secrets before a push: [gitleaks](CONTRIBUTING.md#secrets-gitleaks)
- a decision that changes how the projects fit together: an ADR, [docs/adr/](docs/adr/README.md)
- what is left to build: [next-steps](docs/next-steps.md); take a built item out of it
- a release or the installer: [installer](apps/asset-workbench/installer/README.md); the window
  it installs: [desktop-shell](apps/desktop-shell/README.md)
- the user docs and the guide, the ?'s words, its runs' videos: [docs/guide](docs/guide/README.md)
- the site's own page, publishing it (`task site:publish`): [site/README.md](site/README.md)
- factoring out a duplicate: [copies that stay](CONTRIBUTING.md#copies-that-stay) says which
  copies are meant

## Rules

- Work inside a project's folder, never at the root. `task --list` names the common commands.
- Test what a change touches: `python scripts/affected-tests.py --run` from the
  root (runs in Docker, and refuses when Docker is down: start it). It runs the areas' regular tests (for a
  page file only those that read the page, marked `page`), those that read the whole source (`guard`), the
  smoke set and the browser tests you edited; name the browser files your change is about yourself, `--full`
  runs the areas' whole. After a failure rerun with `--run --failed`, not the lot. Runs queue, one at a time
  on this machine: never start one around the queue. Run it once, when the change is done.
- Whether `--all` (every project, about half an hour) is needed before fast-forwarding `main` is yours to
  decide. A targeted change does without it. Run it when a mistake could show where nobody would think to
  look: a shared part much of the app stands on changed how it behaves (a dialog, a hook, the base, a lib
  several projects take), the dependencies moved, or a release is being made. When only one area is in
  doubt, `--full` or its browser files by name are enough. Say which you ran and why.
  See [tests/README.md](apps/asset-workbench/tests/README.md#running-only-what-a-change-touches).
- Tests run in Docker, not on this machine (antivirus). One file:
  `python scripts/docker_tests.py apps/asset-workbench tests/e2e/frames/test_edit_resize.py -x`.
  Where a README says a bare `uv run pytest`, run `python scripts/docker_tests.py <project>` instead.
  A Windows-only test carries `@pytest.mark.windows`.
- Leave nothing of a test run in Docker. The runner's containers remove themselves; one you start by hand
  gets `--rm`, and one a killed run left behind is removed. A worktree's test volume stays until you ask:
  after removing a worktree run `python scripts/docker_tests.py --prune --remove`. Only what this repo's
  tests made: other projects share the engine, so never `docker system prune`, nor a container, image or
  volume that is not yours.
- The desktop window, and anything that opens a window, a system dialog or takes the mouse or the
  keyboard, is checked in Windows Sandbox, never on this desktop, where someone is working:
  `task shell:check`; the Linux window in Docker: `task shell:check:linux` ([desktop-shell](apps/desktop-shell/README.md#checking-the-window)).
- Python type-checks with basedpyright at its project's level (`[tool.basedpyright]`;
  `tests/test_types.py`, asset-workbench's `tests/core/test_types.py`, fails otherwise): no new bare `dict`/`list` or `Any` in a signature,
  a JSON shape is a `TypedDict`, a baseline only shrinks ([types](CONTRIBUTING.md#types-basedpyright)).
- Python is `uvx ruff@0.17.5 format` and `check` clean, by the root `ruff.toml`
  (`test_style.py` in every project fails otherwise). Run both before
  committing; turn a rule off in `ruff.toml` with a reason, or
  `# noqa: CODE -- reason` for one line.
- A change to a section's behaviour updates its `docs/spec/sections/` file in the
  same commit, and, when a user would notice, its page in `docs/guide/src/`, then
  `python docs/guide/build.py` ([docs/guide](docs/guide/README.md)).
- asset-workbench's Python is base plus areas (`catalog core frames gallery make
  refine`), listed in `tests/core/test_boundaries.py`: base never imports an area,
  an area imports another only along an `ALLOWED` edge with its reason, a route
  never imports another route, and nobody imports a `_name`. An area is its
  folder, `src/asset_workbench/features/<area>/` (routes under `routes/`), and a
  new module of it goes there. What two areas share moves into base.
- Shared CLI flags keep their spelling: `-o/--output`, `--dry-run`, `--force`,
  `-q/--quiet`, `--recursive`, `--sort`.
- Examples must be real: rerun `examples/run.ps1`/`run.sh`, never edit quoted output.
- Never hand-roll a control that has a shared component
  ([component-catalog](docs/spec/component-catalog.md)).
- Page modules are `.ts`/`.tsx`, never `.js` (the locales are data)
  ([preact-conventions](docs/spec/preact-conventions.md)). Imports keep naming `.js`. Components and
  hooks stay near 50 lines, plain functions near 30 (`tests/ui/test_shape.py`
  fails past 80); names say what a value is.
- A failure is `{code, message, params, errors}`; the server never translates.
  Say no with a code through `Invalid`,
  `Missing`, `Gone`, `Exists` or `Conflict`, registered in `CODES` and
  `ErrorCode`, with Czech in `lib/locales/cs/errors.js` ([errors](docs/spec/errors.md)).
- The page's words go through `t()`/`tn()`/`tx()`, errors through `errorText(e)`;
  new sentences get Czech in `lib/locales/cs/` in the same commit ([i18n](docs/spec/i18n.md)).
- A change to the API changes `schemas/workbench-api/schema/` in the same commit.
  `openapi.yaml`, `docs/api.html` and `types/api.d.ts` are generated, never edited.
- Output folders (`frames/`, `cutouts/`, `renders/`, ...) are gitignored at the
  root and a project's top level only; `out/` and `build/` everywhere. A new file
  under `ui/static/stages/build/` needs `git add -f`. Keep `git status` free of
  generated files. After a merge or a rebase, `task gen` rewrites the tracked ones (`events.yaml`,
  `agent_tools.json`, `tokens.json`, the built guide); `task gen:check` says which is stale.

## Design

When asked to design something (a view, a panel, a flow, options), the design
is a Claude Design artifact: Artifact `quickstart` with `intent: "design"`, then
publish it for the user to pick from. Not a chat description, local HTML or
`.pen` file. Design first, the user picks, then implement.

Every canvas installs the "Smidja Studio" Design System artifact
(`https://claude.ai/artifact/QAfyb5a8BhExZJw7agD4cS`) and draws with the page's
real stylesheet and markup: `ui/static/style.css`, `build.css` under
`.build-scope`, and the classes the components render (`.btn`, `.fchip`,
`.fseg`, `.dd-list.ctx-menu`, `.layer-row`, ...). Never a look-alike stylesheet
or invented classes. What the artifact lacks, add to it rather than drawing
around it.

The page as it is lives on the "Smidja Studio as is" canvas
(`https://claude.ai/artifact/NeFQHZQLSWEuguv96CoUcY`): every place, its empty and filled states,
settings, drawers and the three themes, each board the page's own markup frozen. A design starts
from copies of its boards, never a redrawn screen; refresh it after a UI change
([tests/atlas](apps/asset-workbench/tests/atlas/README.md)).

A design uses existing components ([component-catalog](docs/spec/component-catalog.md),
[components](docs/design/components.md)). A part the system lacks is named in a *design
system · new parts* note beside the board. Building the pick adds each such part
in the same commit: rows in `components.md` and `component-catalog.md`, any new
token in every theme with `tokens.json` regenerated, and a line in
[decisions](docs/design/decisions.md) when the choice is not obvious. A part drawn once on a
canvas and then hand-rolled in one panel is drift, not a component.

A change a user would see is not done, or merged to `main`, until both artifacts show it. The
"as is" canvas is captured again and published (a new screen, dialog, menu or tab gets its line in
`tests/atlas/states.py` first). The design system is resynced: its tokens and `bundle.css` from
`python scripts/design-system-artifact.py`, a card for each new part and an updated card for each
changed one ([docs/design](docs/design/README.md)). Say which boards and cards changed.

## Git

Other agents share the checkout. Implement in a new worktree and branch, and
finish by fast-forwarding `main`: the user tests on main, so a branch-only fix
looks undone. Check for ignored-but-needed files before removing a worktree.
