# workbench-api

asset-workbench's HTTP API as an OpenAPI 3.1 schema: every operation its page
calls, with their parameters, request bodies, answers and failures, described as
the server answers today. It is a schema package, not a tool: no command, and
nothing in it runs the app. Use it to read the API without reading the routes, to
generate a client, or to check that a change to the server still answers the same.

The schema covers all of asset-workbench's routes, including sprite-workbench's
pick, edit, pack, compose and animate stages, which asset-workbench mounts under `/build`.
It leaves out the page's own files (`/`, the modules, `/build-ui/*`) and FastAPI's
generated `/docs`.

## Setup

```powershell
cd schemas/workbench-api
uv sync
sh bundle-schema.sh     # src/workbench_api/openapi.yaml, which is generated and not tracked
sh generate-docs.sh     # docs/api.html, the same
sh generate-types.sh    # apps/asset-workbench/types/api.d.ts, the page's API types, the same
```

Python 3.11 and [uv](https://docs.astral.sh/uv/). The package has no runtime
dependencies. Bundling and the HTML docs need Node (`npx`) or Docker, which run
[Redocly CLI](https://redocly.com/docs/cli/) at a pinned version.

## Usage

Read `docs/api.html` in a browser (after `generate-docs.sh`), or use the bundled schema:

```python
from workbench_api import get_schema_content, get_schema_path

path = get_schema_path()  # .../workbench_api/openapi.yaml
text = get_schema_content()  # the same file, as text
```

## How it was made, and how it stays right

FastAPI can produce a document from the routes, but it only knows the request
side. Every answer is typed as a free-form `dict`, and every failure is listed as
the 422 the app never sends: it answers 400, 404, 409 or 502 with
`{"code", "message", "params", "errors"}`. So this schema is written by hand, split under `schema/` the
way novel-lumen-api (in the novel-proofreading repository) is.
The answers were worked out from the route code and checked against 2,482 real
answers recorded while asset-workbench's own test suite ran.

Three tests keep it honest against the app it describes (`tests/test_schema.py`).
Each runs asset-workbench in its own environment through `tests/probe_app.py`, so
this project never depends on it:

- **The routes.** The schema has exactly the paths and methods the app serves.
- **The requests.** Each operation takes the path and query parameters the app
  reads, and each request body has the fields its pydantic model declares and
  requires at least what that model requires.
- **The answers.** A real server, started on a free port with its files in a
  temporary folder, plays a session of some 360 calls that need neither ComfyUI
  nor an LLM. Every answer's status and content type must be described, and every
  JSON body must validate against the schema.

When a route changes, the first two fail and say which; fix the YAML under
`schema/`, then bundle again.

## Layout

```
schema/
  service.yaml                 the entry point: info, the conventions, tags, the paths (the bundle
                               names every component by its own key, which is what the page's
                               `Schema<"X">` uses: keep component names unique across files)
  paths/                       one file per path, '/' written '@' (build@pick@save.yaml)
  components/
    schemas/                   one file per area: projects, prompts, renders, build, stages, ...
    parameters/parameters.yaml the shared ones: X-Progress-Id, X-Overwrite, w, the path ids
    responses/errors.yaml      the failures, all the one Error shape
    responses/files.yaml       the shared file answers: a frame, a JPEG thumbnail, a frame no browser shows
  agent-tools/                 the agent tools: tools.yaml (which, in order), <name>.md (their words),
                               relay.yaml (the two workbench-mcp has of its own)
scripts/agent_tools.py         writes asset-workbench's agent_tools.json from them (--check: stale?)
redocly.yaml                   the lint rules
src/workbench_api/
  __init__.py                  get_schema_path, get_schema_content
  openapi.yaml                 the bundle (generated, not tracked)
docs/api.html                  the Redoc page (generated, not tracked)
```

## What the schema says about the API as a whole

The `info.description` in `service.yaml` carries these; in short:

- Most routes answer for one game, named by the path prefix `/games/{id}/<route>`
  (ADR 0009), said once rather than on every path. Without the prefix they refuse with
  409 `game.unnamed`; the build stages also need an open frame set (`frameset.none_open`).
- Every failure is `{"code", "message", "params", "errors"}`: a stable code, the
  English message, the values it is built from, and the problems behind it. 403 (not a loopback `Host`, or a
  state change from another origin) and 500 can come from any route and are not
  repeated per operation, nor is the 400 of a query or path value that does not fit
  its type or bounds, nor the 304 of a cached picture sent back with its `ETag`.
- A long request (e.g. writing prompts, rendering, describing, decoding a video)
  answers when it is done. `X-Progress-Id` lets the page poll
  `GET /progress/{id}` meanwhile, and `POST /progress/{id}/cancel` stop it.
- A build save that would replace earlier output is a 409 unless it is sent with
  `X-Overwrite: 1`.

## Changing the schema

Edit the files under `schema/`, never `openapi.yaml` or `docs/api.html`. Then:

```bash
sh bundle-schema.sh     # lint, bundle, copy into the package
sh generate-docs.sh     # docs/api.html from the bundle
uv run pytest           # bundles again first when schema/ is newer
```

## Tests

```powershell
uv run pytest
```

The package tests need nothing. The three app tests need `../../apps/asset-workbench`
(or `ASSET_WORKBENCH_PROJECT` pointing at it) and uv, and are skipped without
them. They take about half a minute, most of it starting asset-workbench's
environment.
