# Working in this repo

Sprite and asset tooling for games. Every project is its own uv project (own
`pyproject.toml`, lockfile and `.venv`); there is no workspace, no root
environment and no shared package.

```
apps/
  asset-workbench/        browser app that drives everything below (FastAPI + Preact)
  workbench-mcp/          MCP server for the boards (Go): relays the running app's agent tools
tools/                    command-line tools, each importable and runnable
  frame-extractor -> frame-picker -> background-remover -> cutouts/
                                                             |-> sprite-packer
                                                             `-> animation-builder
  prompt-forge -> comfy-batch -> renders/ -> contact-sheet
  palette-extractor       any image(s) -> palettes/<name>.json
schemas/
  workbench-api/          OpenAPI schema of asset-workbench's HTTP API, and its agent tools
libs/
  sprite-workbench/       pick, edit, pack and animate stages and routes (pages in the app)
  workbench-core/         localhost server scaffolding, atomic JSON writes
  workbench-events/       activity log events: typed, versioned, upgraded on read
  workbench-agent/        tools a model may call: registry, a turn (PydanticAI), the chat
  workbench-audit/        audit trail: @audited, call context, middleware, sink
  workbench-export/       writing exports: names, game folders, bundles
  workbench-flags/        feature flags: registry, switches, what is enabled
  workbench-llm/          LLM providers and what their models can do
  workbench-prompts/      model prompts as files: registry, templates, overrides
  workbench-sync/         server-written documents: operations, merge, change bus
  export-model/           an export in no engine's words, and the engine Adapter
  export-{godot,unity,aseprite,tiled,json}/   one engine adapter each
docs/                     design/ (design system), spec/ (conventions), adr/ (decisions), demos/
samples/                  fox-girl.mp4 (the documented runs), workflows/ (ComfyUI exports)
site/                     the public project page: static HTML + CSS, not published yet
```

Libs marked stdlib-only in their README stay that way. No lib knows the app.

## Dependencies

- Tools stand alone and know nothing about their consumers. `images.py` is
  copied between tools on purpose; never factor it out. The one exception:
  sprite-packer takes the export adapters; no tool takes any other lib.
- `libs/sprite-workbench` consumes frame-extractor, frame-picker,
  background-remover, sprite-packer and animation-builder as libraries, and
  records its saves as workbench-events.
- `apps/asset-workbench` consumes prompt-forge, comfy-batch, contact-sheet,
  sprite-workbench, workbench-core, workbench-events, workbench-agent,
  workbench-audit, workbench-export, workbench-flags, workbench-llm,
  workbench-prompts, workbench-sync, export-model, export-godot, export-unity,
  export-tiled and export-json, all through uv path sources. It repeats
  sprite-workbench's and sprite-packer's own path sources (the export adapters
  too), since uv reads those from the root project only.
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
  ([mcp](docs/spec/mcp.md)).
- Agent tools are described once in workbench-api (`schema/agent-tools/`, never
  words in code); `scripts/agent_tools.py` regenerates the app's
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
- `site/` links into the repo; nothing links to or imports from it.
- `[tool.uv] native-tls = true` stays in every `pyproject.toml` (TLS-inspecting proxy).

## Where to look

Read the document before changing what it covers.

| When you touch                    | Read                                                                                                                     |
| --------------------------------- | ------------------------------------------------------------------------------------------------------------------------ |
| a tool, its tests, docs, examples | [CONTRIBUTING.md](CONTRIBUTING.md) (the authority when this file is vaguer), its README                                  |
| a tool's command line             | [cli-conventions](docs/spec/cli-conventions.md)                                                                          |
| an asset-workbench section        | its spec in [docs/spec/sections/](docs/spec/sections/README.md)                                                          |
| page code (Preact, TypeScript)    | [preact-conventions](docs/spec/preact-conventions.md), [preact-structure](docs/spec/preact-structure.md)                 |
| a control or component            | [component-catalog](docs/spec/component-catalog.md), [ui-components](docs/spec/ui-components.md)                         |
| the look: tokens, colour, layout  | [docs/design/](docs/design/README.md) (a changed token reruns `python scripts/design-tokens.py`)                         |
| catalog entities                  | [catalog](docs/spec/catalog.md)                                                                                          |
| a refusal or error                | [errors](docs/spec/errors.md)                                                                                            |
| the page's words                  | [i18n](docs/spec/i18n.md)                                                                                                |
| what a model is sent              | [model-prompts](docs/spec/model-prompts.md)                                                                              |
| agent tools, board chat, MCP      | [agent-tools](docs/spec/agent-tools.md), [mcp](docs/spec/mcp.md), [ADR 0001](docs/adr/0001-agent-loop-on-pydantic-ai.md) |
| the board document                | [sync](docs/spec/sync.md)                                                                                                |
| tests of asset-workbench          | [tests/README.md](apps/asset-workbench/tests/README.md)                                                                  |
| commands                          | `task --list` ([Taskfile.yml](Taskfile.yml))                                                                             |

## Rules

- Work inside a project's folder, never at the root: `cd tools/sprite-packer`,
  then `uv run pytest`. `task --list` names the common commands.
- Test what a change touches: `python scripts/affected-tests.py --run` from the
  root (runs in Docker when it answers; `--full` adds browser areas). Run `--all`
  once before fast-forwarding `main`. See [tests/README.md](apps/asset-workbench/tests/README.md).
- Tests run in Docker, not on this machine (antivirus). One file:
  `python scripts/docker_tests.py apps/asset-workbench tests/e2e/frames/test_edit_resize.py -x`.
  A Windows-only test carries `@pytest.mark.windows`.
- Python is `uvx ruff@0.17.3 format` and `check` clean, by the root `ruff.toml`
  (`test_style.py` in every project fails otherwise). Run both before
  committing; turn a rule off in `ruff.toml` with a reason, or
  `# noqa: CODE -- reason` for one line.
- A change to a section's behaviour updates its `docs/spec/sections/` file in the
  same commit, and, when a user would notice, its page in `site/docs-src/`, then
  `python site/build-docs.py` ([site/README.md](site/README.md)).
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
- New page modules are `.ts`/`.tsx`; a module you change much is converted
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
  generated files.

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
or invented classes. What the artifact lacks, add to it later rather than
drawing around it.

A design uses existing components ([component-catalog](docs/spec/component-catalog.md),
[components](docs/design/components.md)). A part the system lacks is named in a *design
system · new parts* note beside the board. Building the pick adds each such part
in the same commit: rows in `components.md` and `component-catalog.md`, any new
token in every theme with `tokens.json` regenerated, and a line in
[decisions](docs/design/decisions.md) when the choice is not obvious. A part drawn once on a
canvas and then hand-rolled in one panel is drift, not a component.

## Git

Other agents share the checkout. Implement in a new worktree and branch, and
finish by fast-forwarding `main`: the user tests on main, so a branch-only fix
looks undone. Check for ignored-but-needed files before removing a worktree.
