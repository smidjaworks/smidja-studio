# Tests

Two suites, kept apart on purpose.

|         | where        | what it drives                                                           | needs a browser | speed           |
| ------- | ------------ | ------------------------------------------------------------------------ | --------------- | --------------- |
| regular | `tests/`     | the library and the server over HTTP, with a fake LLM and a fake ComfyUI | no              | seconds         |
| e2e     | `tests/e2e/` | the real page in Chrome or Edge, the way a person uses it                | yes             | tens of seconds |

The page's calculations are part of the regular suite, though they are TypeScript: Node runs them
([below](#the-pages-calculations-in-node)).

They run in Docker, one run at a time, from the root of the repository
([below](#in-docker-and-the-windows-group)); what follows the project is pytest's:

```powershell
python scripts/docker_tests.py apps/asset-workbench -n 2                 # both, on two workers
python scripts/docker_tests.py apps/asset-workbench --ignore=tests/e2e   # regular only (or: -m "not e2e")
python scripts/docker_tests.py apps/asset-workbench tests/e2e            # e2e only (or: -m e2e)
python scripts/docker_tests.py apps/asset-workbench -n 2 -m frames       # one area, regular and e2e
python scripts/docker_tests.py apps/asset-workbench -n 2 -m "make or refine"
```

Anything under `tests/e2e/` is marked `e2e` automatically, and every test is marked with its
area folder (`catalog core export frames gallery llm make refine ui`), see `pytest_collection_modifyitems`
in `conftest.py`. The markers and the folders cannot drift apart, so `-m frames` is exactly
`tests/frames` plus `tests/e2e/frames`.

`-n 2` (pytest-xdist) is the speed-up that matters on this machine; `affected-tests.py` runs
two as well, with `--dist worksteal` so a worker that runs dry takes tests queued on
another and a few long browser tests do not hold the run's end. In Docker on four workers the
whole suite took 26.6 minutes before the page-load fixes below (2026-11-06) and 13.4 after. Each test has its own server on a free port
and its own home, so the workers do not share anything.
A browser test that fails under xdist and passes alone is timing under load, not a
regression: rerun it alone (`python scripts/docker_tests.py apps/asset-workbench path::test`) before chasing it, and fix the wait.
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
A container's run is held to three cores (`AW_TEST_CPUS`), and one runs at a time on the machine,
whichever checkout or agent started it: the next prints what it waits for
(`wait_for_turn` in `scripts/docker_tests.py`). `AW_TEST_WORKERS=4 AW_TEST_CPUS=7` when the machine
is otherwise idle: two workers alone keep some four cores busy, so more workers need more cores.

Most of an e2e test was page loads: one is some 800 ES modules, each asked for and compiled again
in every test's fresh browser context. So the browser tests load the page as one bundle
(`e2e/page_bundle.py`, made once per worker): the same 88 tests took 92 s and 245 s of CPU instead
of 336 s and 1006 s (2026-12-22). The `smoke` set still loads it module by module, as the app
serves it, so what only breaks that way is caught there; `AW_TEST_BUNDLE=0` has every test do so,
for a failure whose stack should name the module. Three things keep a load of the modules
themselves short. workbench-core's `LocalServer` turns Nagle off on every
connection (`TCP_NODELAY`; without it each answer's body waited out the browser's delayed ACK,
some 40 ms a file, and a load took 4 s). A compiled module links its source map rather than
carrying it (the maps were three quarters of the bytes; the browser fetches a `.js.map` only
while DevTools is open). And every page file has an ETag with `no-cache`, so a reload is
answered 304s. The static route answers from memory (re-read when a file changes) without the
thread pool, and the loopback middlewares are plain ASGI. Sharing one server between tests is
not worth it: what an app shares with every other of its process, the mounted routes, is built
once per worker (`mounted_routes` in `web/app.py`; each server built them again before, some
half a second of CPU a test). A test that only checks the command line's
usage calls `cli.main` in this process rather than starting another Python.

### Running only what a change touches

`python scripts/affected-tests.py` (from the repo root; standard library only) looks at what
differs from `main` and prints the `uv run pytest` for each project the change can break, with
the `-m` for asset-workbench. `--run` runs them; `--all` runs every project whole.
The browser tests are nine tenths of asset-workbench's time, so a change runs its areas' regular
tests and, of the browser tests, the files it edits and the `smoke` set: every place on the rail
opened on a game with work in it (`e2e/core/test_smoke.py`) and the two journeys. `--full` runs
the areas' browser tests too. A change that breaks a browser test it did not edit is otherwise
caught only by `--all`: while working on the page, run the browser files of what you change by name
(below). `--all` takes about half an hour, nearly all of it these browser tests, and is not run
before every move of `main`: whoever made the change decides, by the rule in
[AGENTS.md](../../../AGENTS.md#rules).

Two marks cut across the areas. `page` is on a regular test outside `tests/ui/` that reads the
page's files or the built guide: a changed page file runs those and `tests/ui/`, since no other
regular test can notice it (`--full` runs its places' areas too). A test that reads the page
without the mark fails `core/test_affected.py`. `guard` is on the tests that read the whole source
to hold a rule (the types, the import rules, the error codes, the inline prompts): any change of
Python, a lib's or a tool's too, runs them, whatever its area. Give a new such test the mark.

After a run that failed, `--run --failed` reruns only the tests that did (pytest's `--lf`; its
cache is kept in the checkout's Docker volume), so a flake or a fix does not cost the whole run
again. It says the failures are gone, not that the change is whole.

The table in that script maps source paths to areas, from the code maps in `docs/spec/sections/`,
and a Python module adds the areas whose features or regular tests import it (`server_importers`),
so a rule says only what the imports do not show. `core/test_affected.py` fails on a rule that
matches no file, or none that a rule above it does not take first.
A page module it does not name is followed through the page's imports to the places that use it,
whose areas run; `core/test_affected.py` fails when a module reaches none. Any other path it does
not know runs every area. Run the whole suite once, before fast-forwarding `main`.

### In Docker, and the `windows` group

With a Docker engine running, `affected-tests.py` runs each project's tests in a Linux
container instead of on this machine, whose antivirus otherwise scans (and at times holds) the
servers, the Chromium and the files a run makes. The image is `docker/tests/Dockerfile`:
Playwright's, at the release `uv.lock` pins, plus uv, node and the host's root certificates
(the TLS-inspecting scanner's root only the host knows), built the first time and again when
the Dockerfile or the roots change. Each run starts a fresh container and streams the working
tree into it (tracked and untracked files, not ignored ones), so nothing on the host is
written; uv's, Go's and npm's caches stay in the volume `smidja-tests-cache`, and the venvs, pytest's
cache and the compiled Python in one volume per
checkout, `smidja-tests-venvs-<hash of its path>`, so worktrees on different lockfiles never
re-sync each other's venvs mid-run (`docker volume rm` one to start clean). A removed worktree's
volume is left behind: `task docker:prune` (`python scripts/docker_tests.py --prune`) lists those
whose checkout is gone, and `-- --remove` removes them. The browser there is Playwright's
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
`windows` group runs on the host after it when the change is one it can notice: the app runs
whole, or `services/updates.py`, `platforms/` or a file with such a test changed
(`WINDOWS_SOURCES`). workbench-fs has a Windows half as well, which the container never runs: on
Windows, a change that runs its tests runs `tests/test_system.py` on the host after them.
`--host` runs everything on the host (`uv run pytest` in the project's folder).
Without a Docker engine both scripts run nothing and say so (start Docker, or
pass `--host`): a host run nobody asked for opens hundreds of loopback connections a minute,
enough for Windows to run out of sockets (WinError 10055) under whatever else is running.

### The design atlas

`tests/atlas/` is no area and no test of the app: it captures the page as frozen markup for the
"Smidja Studio as is" canvas, skipped unless `AW_ATLAS_OUT` is set and never run by
`affected-tests.py` ([its README](atlas/README.md)).

## Where a test file goes

Both suites are grouped by feature area, and `tests/e2e/` repeats the same area folders:

| folder     | what lives there                                                                                                       |
| ---------- | ---------------------------------------------------------------------------------------------------------------------- |
| `core/`    | the server and its routes, projects and their folders, the CLI, events, preferences, the shell and routing on the page |
| `make/`    | prompts, generate, review, progress and ComfyUI, pipeline kinds (image, video, audio), the prompt library              |
| `refine/`  | the refine loop, describe-from-image, likeness and looks, more like this                                               |
| `gallery/` | the gallery, marks, thumbnails, lineage and history, the contact sheet                                                 |
| `export/`  | what is written out: the zip and folder bundle, the game export, the Godot sync                                        |
| `frames/`  | frame sets and the build stages: pick, edit, pack and animate                                                          |
| `catalog/` | the catalog (what a game needs) and its page                                                                           |
| `llm/`     | providers, API keys and settings                                                                                       |
| `ui/`      | the page's own code: scoped CSS, the import map, layer rules, nav, types, copies, design system (regular only)         |

Some features reach across areas; their tests go here:

| feature     | where                                                                                                                                                                    |
| ----------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| recipes     | `make/`: the engine (`test_recipes_engine.py`), plans, runs and the place; the line any long job is on in `core/test_job_line.py`                                        |
| the board   | `core/`: the board, its sync and kinds (`test_board*.py`), the chat (`test_board_chat.py`, `test_chat_model.py`); its export in `export/`                                |
| agent tools | `core/`: the board's tools (`test_board_tools.py`), the recipe tools (`test_recipe_tools.py`), sessions and the web search                                               |
| tags        | `gallery/`: `TagService` and the tags tab (`test_tag_service.py`, `test_tags.py`); the schema and rules in `catalog/`; who may write them in `core/test_tag_boundary.py` |

Each folder is a package (it has an `__init__.py`), so two areas can both have a `test_x.py`. Import
another test file by its package path (`from make.test_source_images import _img2img`), never by
bare name. Reach the app's source or the sample files with `SRC` and `SAMPLES` from `conftest.py`
rather than counting `.parents`, so moving a file never breaks a path. Do not name an area `build`:
pytest skips folders called that.

## What may import what

`core/test_boundaries.py` reads the source with `ast` and holds the backend's import rules. Every
module is base (the models, the stores, the clients, the web plumbing) or in one area (`catalog
core frames gallery make refine`, the test areas, owning a file rather than testing it). An area
is its folder, `features/<area>/` (its services, its routes under `routes/`): a new module goes
in the folder and the test knows it. Base
never imports an area, except the few `ROOTS` that wire them together (`web/app`, `web/deps`,
`server`, `studio`, `__init__`); an area imports another only along an `ALLOWED` edge, which says
why and may not close a cycle; a route never imports another route; a `_name` stays in its module.
`uv run python tests/core/test_boundaries.py` prints how many modules each side has and the
imports between them. `affected-tests.py` runs it for any change of Python (the `guard` mark).

### A new area

Every area is its folder. A new one is a folder `features/<area>/` with an `__init__.py` that says
what it holds (its routes under `routes/`, with their own `__init__.py`), its name in `AREA_NAMES`,
its test folder and marker, and its `ALLOWED` edges with their reasons. A path counted from
`__file__` is anchored on a package (`ui`), never on a count of `.parents`.

## Which one a new test belongs in

- Checks a rule, a route's answer, a file written, a state machine: **regular**. Start the app
  with the `workbench` fixture and call it with `get_json` / `post_json`. If a bug only shows once
  the page is involved (a click, a layout, what is on screen), it is an e2e test.
- Needs a click, a rendered element, a console error or a theme: **e2e**. These are slower and
  can be timing sensitive, so keep each to one behaviour, wait on what the page shows
  (`expect(...)`) and never on a `sleep`. The `page` fixture fails the test if the page logged an
  error; a test that provokes one on purpose carries `@pytest.mark.allow_problems`.

- Checks what a page module works out from plain values (a frame's layers, a sort, a jump's
  height, what a save sends): **a unit test in Node**, below. What the page then shows of it stays
  an e2e test.

## The page's calculations, in Node

`tests/ui/unit/*.test.ts` import the page's modules and check them with Node's own test runner: no
browser, no server, no npm package. `ui/test_page_units.py` bundles them with the pinned esbuild, the
way the browser tests' page is bundled (`bundle_flags` in `e2e/page_bundle.py`), and runs `node --test`
once: a few seconds for all of them. A failure prints the test's name, its message and its line in the
`.ts`. Without node it is skipped, as the type check is. They need no Docker and open no connection, so
they may run on this machine at any time: `task workbench:unit`, or `task workbench:unit FILE=ink_model`
for the files whose name holds that.

- A rule about numbers, lists, text or an order of steps goes here, with its edge cases.
- Anything a browser does stays an e2e test: a click, focus, what is drawn, layout, real storage, a
  request, timing. `unit/globals.ts` holds the few browser globals the modules read as they load;
  a test that wants more than those belongs in `tests/e2e/`.
- A browser test is removed only when all it checked was a calculation and a unit test covers each
  of its cases.
- The strict type check reads them too (`unit/node.d.ts` declares what they use of Node).

## e2e files

- `core/test_page_smoke.py`: one behaviour per test (select renders, build a set, the pipeline
  dialog, the generate page's latest run, retry, jobs that overlap).
- `core/test_shell.py`: what is around the steps: the games page and the game's menu in the title
  bar, the library with nothing open, the settings dialog (saving, the connection test, the API
  key) and the theme; two games in two windows in `core/test_two_windows.py`.
- `make/test_writer.py`: the writer model through the page: rewriting one prompt, refilling culled
  ones, and a writer that cannot be reached (in the prompts step and in a refine round).
- `core/test_controls.py`: the shared dropdown where it is hard on it: a long list (it stays in the
  window, scrolls and can be searched), a list inside a dialog that scrolls, and closing it.
- `core/test_journey.py`: whole paths. The build half, from a folder of images to a packed sheet,
  and the make half, from the games page to renders kept and a frame set on pick.

Helpers the e2e files share (`rendered`, `open_refine`, `import_set`, `hold_comfy`, ...) are in
`tests/e2e/conftest.py`, imported as `from e2e.conftest import ...`.

All use the shared fixtures in `tests/conftest.py`: `workbench` (the running app with fakes),
`bare_workbench` (the same with no project open, so the page starts on the games page; check
`problems_beyond_no_project(page)` there, since the page learns it has no project from a 409),
`page` (Playwright's page plus `page.problems`: console errors, uncaught exceptions and failed
requests). The browser is the Chrome or Edge already installed (`CHROME` picks one); the e2e
tests skip when there is none.
