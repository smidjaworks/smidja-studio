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
  palette-extractor       any image(s) -> palettes/<name>.json (its own JSON Schema)
schemas/
  workbench-api/          OpenAPI schema of asset-workbench's HTTP API
libs/
  sprite-workbench/       pick, edit, pack and animate stages and routes (their pages
                          are asset-workbench's, under ui/static/stages/build/)
  workbench-core/         localhost server scaffolding (server, loopback-only
                          middleware, atomic JSON writes)
  workbench-events/       the activity log's events: one typed, versioned
                          model per kind, old rows upgraded on read
  workbench-agent/        tools a model may call: a registry that checks each call,
                          a model's turn with them (on PydanticAI), the chat kept
  workbench-audit/        the audit trail's marks: @audited, the call's
                          context, request middleware, the sink (stdlib only)
  workbench-export/       writing exports out: names, a game folder that keeps
                          what was edited there, bundles (stdlib only)
  workbench-flags/        feature flags: a registry of features, the switches a
                          settings file holds, what is enabled (stdlib only)
  workbench-llm/          LLM providers and their models: a provider registry, model
                          sources (an OpenAI-style listing), what a model can do (stdlib only)
  workbench-prompts/      model prompts as files: a registry checked at load,
                          templates, override layers (stdlib only)
  export-model/           what an export says in no engine's words (a sheet, a
                          level, JSON Schemas), the Adapter an engine plugs in through
  export-godot/           the engine adapters, one lib each: Godot (SpriteFrames,
  export-unity/           level .tscn, TileSet), Unity (.png.meta), Aseprite JSON,
  export-aseprite/        Tiled (a level's .tmx), plain JSON (the level model
  export-tiled/           itself); they read the model and answer text
  export-json/            (stdlib only)
  workbench-sync/         documents only the server writes: operations and their
                          merge, a store per path, a change bus (stdlib only)
docs/                     design/ (design system), spec/ (conventions), adr/ (decisions), demos/
samples/                  fox-girl.mp4, the clip the documented runs use;
                          workflows/, real ComfyUI exports the tests load
site/                     the public project page: static HTML + CSS, no build
                          step, not published yet
```

## Dependencies

- Tools stand alone and know nothing about their consumers. `images.py` is
  copied between tools on purpose; never factor it into a shared package. The one
  exception: sprite-packer takes the export adapters (`libs/export-*`), so an
  engine's format lives in one place; no tool takes any other lib.
- `libs/sprite-workbench` consumes frame-extractor, frame-picker,
  background-remover, sprite-packer and animation-builder as libraries, and
  records its saves as workbench-events.
- `apps/asset-workbench` consumes prompt-forge, comfy-batch, contact-sheet,
  sprite-workbench, workbench-core, workbench-events, workbench-agent, workbench-audit,
  workbench-export, workbench-flags, workbench-llm, workbench-prompts, workbench-sync, export-model, export-godot, export-unity, export-tiled and export-json, all through
  uv path sources. It repeats sprite-workbench's and sprite-packer's own path sources (the
  export adapters too), since uv reads those from the root project only.
- Only asset-workbench depends on workbench-core, and only it takes `sqlmodel`
  and `alembic` (the catalog, `src/asset_workbench/catalog/`). Changing an
  entity needs a new alembic revision; a test fails when they disagree.
- An export is a module in `src/asset_workbench/exports/` (an area's own exports in
  its `features/<area>/exports/`, the catalog's game and level) that gathers what it
  holds and answers a `workbench_export.FileSet`; anything written into a
  user's game folder goes through `workbench_export.GameFolder` (it plans each
  file and keeps what was changed there), never by hand. workbench-export knows
  nothing of the app: catalog words and engine formats stay out of it. An
  engine's format is its adapter's (`libs/export-<engine>`, an `export_model.Adapter`):
  pure, model in and text out, knowing nothing of the app or the catalog, with
  golden files of its output (a game folder's ledger hashes it). What is exported
  and what is held back stays the app's. See `exports/__init__.py`.
- What the audit trail records is marked in the code with `workbench_audit`'s
  `@audited` (or `audited_calls` on a tool's client where the app hands it
  out); never mark a tool itself. The trail is kept in `audit.sqlite3`, apart
  from the catalog, with its own alembic history (`src/asset_workbench/audit/`).
  Only changing requests are logged. See `docs/spec/sections/log.md`.
- *Feature flags* (the page's settings › features) are listed once in
  `src/asset_workbench/feature_registry.py`, a `workbench_flags.Registry`;
  workbench-flags knows nothing of the app. They are not the `features/<area>/`
  folders, which hold an area's backend code. Components never ask a flag: an
  entry of a registry (a place in `lib/nav.json`, a palette command, a keymap
  scope, a server `Setting`) is tagged `feature: "<id>"`, and the registry's
  accessor answers it filtered (`lib/flags.ts` `withFeatures`, or
  `FeatureState.filter`). `tests/ui/test_flags_boundary.py` holds who may
  import the flags. See `docs/spec/sections/shell.md`.
- A document more than one writer changes (the board first) is written only by the
  server, through `workbench_sync` (`docsync.py`): the page sends operations and hears
  changes on `/sync/stream`, never puts the whole document back. See `docs/spec/sync.md`.
- `apps/workbench-mcp` (Go, the official MCP SDK) depends on no project's code: it relays the
  running app's agent tools (`/agent/tools`) and knows no board; `test.sh` copies the app's
  `agent_tools.json` into its untracked `internal/relay/tools.json`, the list it offers until the
  app answers. Its tests run through `test.sh` (against a real workbench in Docker only). See
  `docs/spec/mcp.md`.
- *Agent tools* (what a model may do on a board: workbench-mcp's tools, and the server's own
  `/agent/tools`) are described once in workbench-api: `schema/agent-tools/` lists them with
  their words (never in code), `components/schemas/agent-tools.yaml` holds their inputs and
  answers. `scripts/agent_tools.py` there writes asset-workbench's tracked `agent_tools.json`
  (a test fails while it is stale). The registry that checks a call, a model's turn with the
  tools and the chat kept of it are `workbench_agent`'s, which knows nothing of the app or of
  boards; `agent_tools.py` gives it the described list and says its refusals with the app's
  codes. An area registers its handlers (`features/core/board_tools/`), each naming the *part*
  of the workbench it acts on, and a caller is offered only the tools whose parts it carries.
  What a call is called on the page (`says` in `tools.yaml`) is the tool's too: the page
  words a row from it (`lib/agent_tools.ts`) and knows no tool by name. See
  `docs/spec/agent-tools.md`.
- *Model prompts* (what the server sends a model in its own words: system prompts,
  message parts, JSON reply contracts, the words added to an image prompt) live in
  `src/asset_workbench/model_prompts/<group>/<id>.md` as files, never inline; a
  builder takes a `Render` as it takes the completer. workbench-prompts knows nothing
  of the app; prompt-forge does not depend on it and takes the app's words as `parts=`.
  A change to what a model reads rewrites the golden file on purpose, and
  `tests/core/test_no_inline_prompts.py` keeps new literals out. See
  `docs/spec/model-prompts.md`.
- An activity event kind lives in `libs/workbench-events/.../kinds.py`. Adding
  or changing one also needs a `SHAPES` entry in the activity rail and a
  regenerated `events.yaml` in workbench-api (see that lib's README);
  a test fails until both are done. Change a kind's shape by raising its `v`
  and registering an `upgrader`, never by editing old rows.
- `site/` links into the repo; nothing in the repo links to or imports from it.
  Its media are copies under `site/assets/` (see its README for where each came
  from), since `docs/demos/` and the examples' `out/` folders are not tracked.
- `[tool.uv] native-tls = true` stays in every `pyproject.toml`. This machine
  is behind a TLS-inspecting proxy.

## Where to look

- `CONTRIBUTING.md` is the spec for how a tool is built, tested and documented,
  and the authority when this file is vaguer. Read a project's own README before
  changing it.
- `docs/spec/`: `cli-conventions.md` (CLI contract), `preact-conventions.md` and
  `preact-structure.md` (frontend), `ui-components.md` and `component-catalog.md`
  (which shared component a control must be), `catalog.md` (the catalog),
  `errors.md` and `i18n.md` (refusals and the page's languages), `model-prompts.md` (what
  the server sends a model, as files), `mcp.md` and `agent-tools.md` (the MCP server, the
  tools an agent or the board chat calls, and their architecture diagrams).
- `docs/spec/sections/`: one short spec per asset-workbench section (shell, board, prompts,
  generate, gallery, pickers, build, framesets, game, disk, pick, edit, pack, animate, compose,
  catalog, level, log): what it is,
  its state, its code map and the decisions made. Read the section's spec before changing it.
- `docs/design/` is the design system the pages share: foundations (colour,
  type, layout, icons, interaction, voice), components, patterns, drift. A
  changed token reruns `python scripts/design-tokens.py` (`tokens.json`); a test
  fails until it and `foundations/colour.md` agree with the stylesheet.

## Rules

- Work inside a project's folder, never at the root: `cd tools/sprite-packer`,
  then `uv run pytest`. To run a sibling: `uv run --project ../frame-picker pick-frames ...`.
- `task --list` (Taskfile.yml at the root, with `workbench:` and `schema:` included) names
  the commands below; a task only calls them, so either way works (`CONTRIBUTING.md`, Task).
- Test what a change touches, not everything: `python scripts/affected-tests.py --run`
  (stdlib only, from the repo root) maps the diff against `main` to the projects and
  asset-workbench areas it can break. A change that leaves the page's files alone runs only the
  `smoke` set of browser tests (`--full` runs its areas' too). By hand, asset-workbench is
  `uv run pytest -n 2 -m frames` (areas: `catalog core export frames gallery llm make refine ui`;
  `-m "make or refine"` combines; `-m "not e2e"` skips the browser). Run the whole
  suite (`--all`) once, before fast-forwarding `main`. See `apps/asset-workbench/tests/README.md`.
- Tests run in Docker, not on this machine: its antivirus catches the servers, browsers and
  files a run makes. `affected-tests.py` does that by itself when Docker answers (the tree is
  streamed into `docker/tests/Dockerfile`'s image) and then runs only the `windows` tests here;
  `--host` runs all here. A test that holds only on Windows carries `@pytest.mark.windows`.
  One file or test goes there too, not through `uv run pytest`:
  `python scripts/docker_tests.py apps/asset-workbench tests/e2e/frames/test_edit_resize.py -x`
  (or `task test:docker PROJECT=... -- ...`); the arguments after the project are pytest's.
- Python is `uvx ruff@0.17.3 format` and `check` clean, by the root `ruff.toml`
  (`tests/test_style.py` in every project fails otherwise). Run both before committing; turn
  a rule off in `ruff.toml` with a reason, or `# noqa: CODE -- reason` for one line. A branch
  from before the reformat runs `ruff format` on its own changes before it rebases onto `main`.
- A change to a section's behaviour updates its `docs/spec/sections/` file in the same commit,
  and, when a user would notice it, its short user page in `site/docs-src/`, then runs
  `python site/build-docs.py` (`affected-tests.py` fails while site/docs/ is stale; see
  `site/README.md`).
- asset-workbench's Python is base plus areas (`catalog core frames gallery make refine`), listed
  in `tests/core/test_boundaries.py`: base never imports an area, an area imports another only
  along an `ALLOWED` edge with its reason, a route never imports another route, and nobody
  imports a `_name`. An area is its folder, `src/asset_workbench/features/<area>/` (routes under
  `routes/`), and a new module of it goes there. What two areas share moves into base.
- Shared CLI flags keep their spelling: `-o/--output`, `--dry-run`, `--force`,
  `-q/--quiet`, `--recursive`, `--sort`.
- Examples must be real: run the command and paste what it printed. Change a
  flag and rerun `examples/run.ps1`/`run.sh`; do not edit the quoted output.
- Never hand-roll a dropdown, number field, switch or other control that has a
  shared component.
- The page is moving to TypeScript: a new module is `.ts`, or `.tsx` with JSX (props as a
  `type NameProps`, `function Name({ ... }: NameProps): JSX.Element`), and a module you
  change much is converted (`docs/spec/preact-conventions.md`, Types and Converting a
  module). esbuild compiles each one alone into the untracked `ui/compiled/` (`ui/pagebuild.py`;
  the server does it on start, `task workbench:page:watch` on every save); imports keep
  naming `.js`. `.ts`/`.tsx` are checked strictly; the `.js` left keep their `// @ts-check` JSDoc.
- A typed page module keeps its shape (`preact-conventions.md`, Shape): a component renders and a
  `use…` hook holds its state, a component or hook stays near 50 lines and a plain function near
  30 (`tests/ui/test_shape.py` fails past 80), and names say what a value is (`isX`/`hasX`/`canX`,
  `onX` props, `handleX` inside; no `v`, `s`, `tmp`).
- A failure is the one error shape, `{code, message, params, errors}`; the server
  never translates. Say no with a code through `Invalid`, `Missing`, `Gone`, `Exists` or
  `Conflict` and register it in `CODES` and `ErrorCode` (`docs/spec/errors.md`), and
  give it a sentence in `lib/locales/cs/errors.js`.
- The page's words go through `t()`/`tn()`/`tx()` with the English as a literal, and a
  shown error through `errorText(e)`; a new or changed sentence gets its Czech in
  `lib/locales/cs/` in the same commit (`docs/spec/i18n.md`).
- A change to asset-workbench's routes, bodies or answers changes
  `schemas/workbench-api/schema/` in the same commit. `openapi.yaml`,
  `docs/api.html` and asset-workbench's `types/api.d.ts` are generated and untracked
  (`bundle-schema.sh`, `generate-docs.sh`, `generate-types.sh`), never hand-edited.
- Output folders (`frames/`, `picked/`, `cutouts/`, `anims/`, `sheets/`,
  `prompts/`, `renders/`, `palettes/`) are gitignored at the repo root and at a project's
  top level (`tools/x/frames/`), where the tools write them; deeper folders of
  the same name (`features/frames/`, `tests/e2e/frames/`) are tracked. `out/` and
  `build/` are ignored everywhere: never name a tracked folder after them, and a
  new file under `ui/static/stages/build/` needs `git add -f`. Check `git status`
  is free of generated files before committing.

## Design

When asked to design something (a view, a panel, a flow, options to choose
between), the design is a Claude Design artifact: call the Artifact tool with
`action: "quickstart"` and `intent: "design"` first, then publish the design as
an artifact the user can open and pick from. Do not substitute a description in
chat, a local HTML file or a `.pen` file. Design first, the user picks, then
implement.

Every canvas always uses our design system, the "Smidja Studio" Design
System artifact (`https://claude.ai/artifact/QAfyb5a8BhExZJw7agD4cS`, install
it on the canvas), and draws with the page's real stylesheet and markup:
`ui/static/style.css`, `build.css` scoped under `.build-scope` for the build
steps, and the classes the components render (`.btn`, `.fchip`, `.fseg`,
`.dd-list.ctx-menu`, `.layer-row`, ...). Never a look-alike stylesheet or
invented classes. When the artifact lacks something the page has (a component,
a token, a pattern), add it to the artifact later rather than drawing around it.

A design is drawn from the components the system already has
(`docs/spec/component-catalog.md`, `docs/design/components.md`). When a board
needs a part the system lacks (a new control, a new state of an existing one,
a new board item kind), the canvas names it in a *design system · new parts*
note beside the board, so a pick is also a pick of what the system grows by.
Building the pick adds each such part to the design system in the same commit
as the code: its row in `docs/design/components.md` (class names prefixed by
the component), its row in `docs/spec/component-catalog.md` with the "instead
of" column filled, any new token in every theme with `tokens.json`
regenerated, and a line in `docs/design/decisions.md` when the choice is not
obvious from the rules. A part drawn once on a canvas and then hand-rolled in
one panel is drift, not a component.

## Git

Other agents share the checkout. Implement in a new worktree and branch, and
finish by fast-forwarding `main`: the user tests on main, so a branch-only fix
looks undone. Check for ignored-but-needed files before removing a worktree.
