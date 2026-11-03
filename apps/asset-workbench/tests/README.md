# Tests

Two suites, kept apart on purpose.

|         | where        | what it drives                                                           | needs a browser | speed           |
| ------- | ------------ | ------------------------------------------------------------------------ | --------------- | --------------- |
| regular | `tests/`     | the library and the server over HTTP, with a fake LLM and a fake ComfyUI | no              | seconds         |
| e2e     | `tests/e2e/` | the real page in Chrome or Edge, the way a person uses it                | yes             | tens of seconds |

```powershell
uv run pytest -n 2                 # both, on two workers
uv run pytest --ignore=tests/e2e   # regular only (or: -m "not e2e")
uv run pytest tests/e2e            # e2e only (or: -m e2e)
uv run pytest -n 2 -m frames       # one area, regular and e2e
uv run pytest -n 2 -m "make or refine"
```

Anything under `tests/e2e/` is marked `e2e` automatically, and every test is marked with its
area folder (`catalog core export frames gallery llm make refine ui`), see `pytest_collection_modifyitems`
in `conftest.py`. The markers and the folders cannot drift apart, so `-m frames` is exactly
`tests/frames` plus `tests/e2e/frames`.

`-n 2` (pytest-xdist) is the speed-up that matters: serial, the regular tests take about 3.5
minutes and the e2e tests about 9; on two workers the regular ones take about 100 seconds, on
`-n 4` about 60, at the cost of a busier machine. Each test has its own server on a free port
and its own home, so the workers do not share anything.
A browser test that fails under xdist and passes alone is timing under load, not a
regression: rerun it alone (`uv run pytest path::test`) before chasing it, and fix the wait.
A `ConnectionResetError` (or a read that hangs) on an answer over 64 KB is this machine's
antivirus filtering HTTP on loopback when the server closes right after writing; `conftest.py`
installs a urllib opener that leaves the closing to the client, as a browser does
(`_ClientClosesConnection`). Keep test requests on `urlopen` or the helpers, not a bare socket.

What keeps a test cheap, in `conftest.py`: a new catalog or audit file starts as a copy of one
migrated once per worker (`_copy_migrated_files`), and the server stops the moment it is asked
(workbench-core's `LocalServer`; uvicorn alone waited about 0.2 s per test). The run goes at
below-normal priority, Chrome included, so it takes the cores the desktop leaves:
`AW_TEST_PRIORITY=normal` turns that off. Priority does not lower the load, though: numpy's
OpenBLAS (and OpenMP) open a thread per logical CPU in every worker, which took a 20-thread
machine to 100%. So `conftest.py` sets `OMP_NUM_THREADS`, `OPENBLAS_NUM_THREADS` and the like
to 1 before numpy loads (`AW_TEST_THREADS` raises it; a variable already set wins).
`AW_TEST_WORKERS=4` sets `affected-tests.py`'s worker count when the machine is otherwise idle.

Most of an e2e test is page loads: one is some 175 requests (150 ES modules), about a second.
The static route answers from memory (re-read when a file changes) without the thread pool, and
the loopback middlewares are plain ASGI, so the app's own share is small; what is left is
asyncio's few milliseconds a request on Windows. Sharing one server between tests is not worth
it: starting and stopping one now costs about 50 ms. A test that only checks the command line's
usage calls `cli.main` in this process rather than starting another Python.

### Running only what a change touches

`python scripts/affected-tests.py` (from the repo root; standard library only) looks at what
differs from `main` and prints the `uv run pytest` for each project the change can break, with
the `-m` for asset-workbench. `--run` runs them; `--all` runs every project whole. The table in
that script maps source paths to areas, from the code maps in `docs/spec/sections/`; a path it
does not know runs the whole project. Run the whole suite once, before fast-forwarding `main`.

### In Docker, and the `windows` group

With a Docker engine running, `affected-tests.py` runs each project's tests in a Linux
container instead of on this machine, whose antivirus otherwise scans (and at times holds) the
servers, the Chromium and the files a run makes. The image is `docker/tests/Dockerfile`:
Playwright's, at the release `uv.lock` pins, plus uv, node and the host's root certificates
(the TLS-inspecting scanner's root only the host knows), built the first time and again when
the Dockerfile or the roots change. Each run starts a fresh container and streams the working
tree into it (tracked and untracked files, not ignored ones), so nothing on the host is
written; the venvs and uv's cache stay in the volumes `smidja-tests-venvs` and
`smidja-tests-cache` (`docker volume rm` them to start clean). The browser there is Playwright's
own Chromium, linked as `chromium` on the PATH, where `find_browser` looks. Its fonts are not
Windows', and its timing differs: a test that reads the page right after the server answers
(before the page has drawn the answer) fails there first, so wait for what the page shows.

One file, one test or one area goes the same way: `python scripts/docker_tests.py
apps/asset-workbench tests/e2e/frames/test_edit_resize.py -x` (from the repo root; the arguments
after the project are pytest's, `--host` first runs them here), or `task test:docker
PROJECT=apps/asset-workbench -- -m frames`. `affected-tests.py` runs its plan through the same
helpers in `scripts/docker_tests.py`.

A test that holds only on Windows (a `.exe`, the setup's processes) is marked
`@pytest.mark.windows`. In the container the run is `-m "... and not windows"`, and the
`windows` group runs on the host after it. `--host` runs everything on the host, as before;
without Docker that happens anyway, with a line saying so.

## Where a test file goes

Both suites are grouped by feature area, and `tests/e2e/` repeats the same area folders:

| folder     | what lives there                                                                                                       |
| ---------- | ---------------------------------------------------------------------------------------------------------------------- |
| `core/`    | the server and its routes, projects and their folders, the CLI, events, preferences, the shell and routing on the page |
| `make/`    | prompts, generate, review, progress and ComfyUI, pipeline kinds (image, video, audio), the prompt library              |
| `refine/`  | the refine loop, describe-from-image, likeness and looks, more like this                                               |
| `gallery/` | the gallery, marks, thumbnails, lineage and history, the contact sheet                                                 |
| `export/`  | what is written out: the zip and folder bundle, the game export, the Godot level export                                |
| `frames/`  | frame sets and the build stages: pick, edit, pack and animate                                                          |
| `catalog/` | the catalog (what a game needs) and its page                                                                           |
| `llm/`     | providers, API keys and settings                                                                                       |
| `ui/`      | the page's own code: scoped CSS, the import map, layer rules, nav, types, copies, design system (regular only)         |

Each folder is a package (it has an `__init__.py`), so two areas can both have a `test_x.py`. Import
another test file by its package path (`from make.test_source_images import _img2img`), never by
bare name. Reach the app's source or the sample files with `SRC` and `SAMPLES` from `conftest.py`
rather than counting `.parents`, so moving a file never breaks a path. Do not name an area `build`:
pytest skips folders called that.

## What may import what

`core/test_boundaries.py` reads the source with `ast` and holds the backend's import rules. Every
module is base (the models, the stores, the clients, the web plumbing) or in one area (`catalog
core frames gallery make refine`, the test areas, owning a file rather than testing it). An area
that has moved is its folder, `features/<area>/` (its services, its routes under `routes/`): a
new module goes in the folder and the test knows it. An area not moved yet is a list of paths
in `AREAS`, and a new module of it goes in that list. Base
never imports an area, except the few `ROOTS` that wire them together (`web/app`, `web/deps`,
`server`, `studio`, `__init__`); an area imports another only along an `ALLOWED` edge, which says
why and may not close a cycle; a route never imports another route; a `_name` stays in its module.
`uv run python tests/core/test_boundaries.py` prints how many modules each side has and the
imports between them. `affected-tests.py` runs it for any change to the source.

### Moving an area to its folder

One area per commit, with no behaviour change and no shim left at the old path:

1. `git mv` each of the area's modules (its list in `AREAS`) to
   `src/asset_workbench/features/<area>/`: a route to `features/<area>/routes/`, the rest beside
   it. Give `features/<area>/` and its `routes/` an `__init__.py`. A folder named like an
   output folder (`frames/`) is ignored by the root `.gitignore`: un-ignore it in
   asset-workbench's own `.gitignore`, as `features/frames/` is, and check that `git status`
   shows every moved file.
2. Fix the relative imports in the moved files (base is now `...` from a service and `....` from
   a route), then every importer: `web/app.py` (import the routers from the new place, keep
   their order in `ROUTERS`, which is the order of the API schema), `web/deps.py`, other areas,
   and the tests. A path counted from `__file__` gains a level.
3. Delete the area's list from `AREAS`. Take its moved paths out of `SOURCE_AREAS` in
   `scripts/affected-tests.py` unless a narrower rule there must still name them (a path in
   `features/<area>/` maps to that area by itself).
4. Split any moved function over about sixty lines into small, named ones, and take the moved
   files off `ruff.toml`'s complexity baseline once they pass.
5. Update the code maps in `docs/spec/sections/`. Check that the API did not change: the
   operation ids come from the function names and paths, not the modules, so
   `schemas/workbench-api`'s tests pass unchanged. Then run the whole suite (`--all`).

## Which one a new test belongs in

- Checks a rule, a route's answer, a file written, a state machine: **regular**. Start the app
  with the `workbench` fixture and call it with `get_json` / `post_json`. If a bug only shows once
  the page is involved (a click, a layout, what is on screen), it is an e2e test.
- Needs a click, a rendered element, a console error or a theme: **e2e**. These are slower and
  can be timing sensitive, so keep each to one behaviour, wait on what the page shows
  (`expect(...)`) and never on a `sleep`. The `page` fixture fails the test if the page logged an
  error; a test that provokes one on purpose carries `@pytest.mark.allow_problems`.

## e2e files

- `core/test_page_smoke.py`: one behaviour per test (select renders, build a set, the pipeline
  dialog, the generate page's latest run, retry, jobs that overlap).
- `core/test_shell.py`: what is around the steps: the landing page and project tabs, the library
  with nothing open, the settings dialog (saving, the connection test, the API key) and the theme.
- `make/test_writer.py`: the writer model through the page: rewriting one prompt, refilling culled
  ones, and a writer that cannot be reached (in the prompts step and in a refine round).
- `core/test_controls.py`: the shared dropdown where it is hard on it: a long list (it stays in the
  window, scrolls and can be searched), a list inside a dialog that scrolls, and closing it.
- `core/test_journey.py`: whole paths. The build half, from a folder of images to a packed sheet,
  and the make half, from the landing page to renders kept and a frame set on pick.

Helpers the e2e files share (`rendered`, `open_refine`, `import_set`, `hold_comfy`, ...) are in
`tests/e2e/conftest.py`, imported as `from e2e.conftest import ...`.

All use the shared fixtures in `tests/conftest.py`: `workbench` (the running app with fakes),
`bare_workbench` (the same with no project open, so the page starts on the landing page; check
`problems_beyond_no_project(page)` there, since the page learns it has no project from a 409),
`page` (Playwright's page plus `page.problems`: console errors, uncaught exceptions and failed
requests). The browser is the Chrome or Edge already installed (`CHROME` picks one); the e2e
tests skip when there is none.
