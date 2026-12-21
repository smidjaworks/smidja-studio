#!/usr/bin/env python3
"""Say which tests a change needs, and run them.

Reads what differs from main (commits, uncommitted and untracked files), maps each
path to the projects and asset-workbench test areas it can break, and prints one
`uv run pytest` per project (a Go project's `sh test.sh`). `--run` runs them. Standard library only: there is no
root environment, so run it with any Python 3.11+.

    python scripts/affected-tests.py            # print the plan
    python scripts/affected-tests.py --run      # run it
    python scripts/affected-tests.py --all      # every project, whole (before main)
    python scripts/affected-tests.py --run --host   # on this machine, not in Docker
    python scripts/affected-tests.py --run --full   # every browser test of the areas, too

The tests run in a Linux container (docker/tests/Dockerfile) whenever Docker answers, so
the host's antivirus never sees the servers, browsers and files they make; the working
tree is streamed in (tracked and untracked files, not what .gitignore names), nothing is
mounted. Only asset-workbench's `windows` tests (what holds only on Windows) then run here.

asset-workbench's browser tests are nine tenths of its time. A change that leaves the page's
files alone (ui/static/, the page build, tests/e2e/) runs its areas' regular tests and only the
smoke set of browser tests (`smoke`, tests/e2e/core/test_smoke.py); `--full` runs the areas'
browser tests as well, and `--all` runs everything, as before main.
With --host everything runs here as before. Without a Docker engine `--run` refuses and
says so, rather than run here unasked: a host run opens hundreds of loopback connections a
minute, which the antivirus slows and Windows can run out of sockets under (WinError 10055).
Ruff and the docs check always run here.

A path nothing maps runs its whole project; one outside every project is ignored
when it is documentation or tooling, and reported otherwise. A changed guide page
(docs/guide/) or tool example also checks that docs/guide/html/ and site/'s copy of it were
regenerated from it, and runs asset-workbench's core and ui areas, which read the built guide
(its help lines, the headings a "?" opens at). The tables below come
from the "Tests:" and code-map lines of docs/spec/sections/ and the dependency
graph in CLAUDE.md; keep them in step with both.
"""

import argparse
import os
import re
import subprocess
import sys
import time
from pathlib import Path

from docker_tests import docker_image, docker_ready, in_docker, tree_tar

ROOT = Path(__file__).resolve().parent.parent
WB = "apps/asset-workbench"
# The MCP server (Go): it relays the workbench's agent tools, and embeds their list.
MCP = "apps/workbench-mcp"
SRC = f"{WB}/src/asset_workbench/"

# asset-workbench's test areas are the folders of tests/ and tests/e2e/ (and the
# pytest markers of the same name, see tests/conftest.py).
AREAS = ("catalog", "core", "export", "frames", "gallery", "llm", "make", "refine", "ui")


# Workers for asset-workbench: each browser test holds a Chrome page, so cap the count rather
# than take every core. Two keep this machine usable; in Docker six, since the container's work
# is not what the desktop waits on. AW_TEST_WORKERS sets both.
def workers(docker):
    return os.environ.get("AW_TEST_WORKERS") or ("6" if docker else "2")


# What changes the page: its files, its build, and the browser tests themselves. Anything else
# runs only the smoke set of browser tests, unless --full.
PAGE = re.compile(
    rf"^{WB}/(src/asset_workbench/ui/(static/|pagebuild\.py)|tests/e2e/)|^libs/[^/]+/.*/ui/static/"
)

# Paths under asset-workbench/src/asset_workbench/ -> the areas they can break.
# First match wins, so a narrow rule goes above the folder it sits in. Which one area owns
# each file (for the import rules) is AREAS in tests/core/test_boundaries.py.
SOURCE_AREAS = [
    # What the server sends the models: the board writer (core), chat, motion, songs and the
    # palette (make), the story writer (catalog), likeness, looks and tags (gallery, and build's
    # likeness check in frames), the improve step and describe (refine); the golden test is core.
    (r"model_prompts/", {"core", "make", "catalog", "gallery", "refine", "frames"}),
    # A game in a Godot project (ADR 0006): where its work goes (core), its sync (export), its tab.
    (
        r"godot_project\.py|services/godot_move\.py|features/catalog/routes/godot\.py"
        r"|ui/static/shared/godot_|ui/static/panels/game_about|ui/static/stages/open\.",
        {"core", "export", "catalog"},
    ),
    # What is written out of the workbench, and what it reads from the catalog to do so.
    (
        r"exports/|features/catalog/exports/|catalog/export\.py"
        r"|ui/static/panels/level_export\.(js|tsx?)|ui/static/stages/catalog/game_export\.(js|tsx?)"
        r"|ui/static/shared/exportdialog\.(js|tsx?)",
        {"export"},
    ),
    (r"features/catalog/catalog_assign\.py", {"catalog", "export"}),
    (r"features/catalog/character_sizes\.py", {"catalog", "export", "frames"}),
    # The level editor: its tests are the catalog's, and the level export reads it.
    (
        r"features/catalog/(levels|level_layers|level_budget|routes/levels)\.py"
        r"|ui/static/panels/level_",
        {"catalog", "export"},
    ),
    # The story place: its tests are the catalog's.
    (
        r"ui/static/panels/story",
        {"catalog"},
    ),
    # The game's tags: the tags tab and describe's suggestions (gallery), the catalog's tag field.
    (
        r"catalog/(tag_words|repository/tags|db/shared)\.py"
        r"|features/gallery/(tags|tag_suggest|routes/tags)\.py"
        r"|ui/static/shared/(tags_tab|tag_vocab)\.(js|tsx?)",
        {"gallery", "catalog"},
    ),
    (r"catalog/(prompt_query|db/prompts|repository/prompts)", {"catalog", "make", "refine"}),
    (r"catalog/|ui/static/stages/catalog/", {"catalog"}),
    # The one way into tags: assets, renders, looks, prompts, sheets and the tags tab go through it.
    (
        r"services/tag_service\.py|catalog/repository/tags\.py",
        {"catalog", "gallery", "make", "frames", "refine"},
    ),
    (r"features/catalog/catalog_links\.py", {"catalog", "frames"}),
    # A library picture's character measured: the portrait's height (catalog), match size (gallery).
    (r"services/picture_size\.py", {"catalog", "gallery"}),
    # One picture handed to a ComfyUI run: describe (make, refine), suggest tags, a level's split.
    (r"services/picture_in\.py", {"make", "refine", "gallery", "catalog"}),
    # Chat edits, palettes and motion: what they tell the model is pinned by core's golden test.
    (r"features/make/(prompt_chat|palette_use|motion_service)\.py", {"core", "make"}),
    (r"llm|providers\.py|services/llm_service\.py", {"llm", "make", "refine"}),
    (
        r"gallery\.py|marks\.py|lineage\.py|catalog/(library_query|repository/library|db/library)"
        r"|services/(gallery_service|file_facts)\.py|features/make/backgrounds\.py"
        r"|ui/static/stages/(gallery|assets)\w*\.(js|tsx?)|ui/static/shared/assets_search\.(js|tsx?)"
        r"|ui/static/shared/(marks|lightbox|history|imagetile|thumb|gallery_scope)\.(js|tsx?)",
        {"gallery"},
    ),
    (
        r"features/make/(generate_stage|prompts_stage|render_queue|sweep|refine_service|render_jobs"
        r"|routes/(generate|renders|comfy|prompts|prompt_library|describe))\.py"
        r"|services/(comfy_service|media_knobs|references|prompt_library|refine_\w+|describe_service)\.py"
        r"|features/refine/"
        r"|ui/static/stages/(generate|prompt|batch_row|own_prompts|pipeline|describe_dialog|refine_panel|clip_sources)"
        r"|ui/static/panels/(prompts|batchview)"
        r"|ui/static/shared/(prompt_|pipeline_kind|sources|param_kinds|describe_pick|comfy_status)",
        {"make", "refine"},
    ),
    (
        r"studio\.py|frameset\.py|thumbs\.py|services/set_admin\.py"
        r"|ui/static/stages/build/|ui/static/panels/frame_sets\.(js|tsx?)|ui/static/shared/removeset\.(js|tsx?)",
        {"frames"},
    ),
    # What each place takes of the files handed in: import and the library's sounds (gallery),
    # a source picture (make), describe (refine), a board picture (core), a level's (catalog).
    (r"uploads\.py", {"core", "gallery", "make", "catalog", "refine"}),
    # The agent tools' registry and their list (written from workbench-api): the board tools'.
    (r"agent_tools\.(py|json)", {"core"}),
    (
        r"(server|cli|projects|projectdir|board|events|settings|preferences|keystore|activity_days|migrate)\.py"
        r"|services/(registry|settings_service|progress)\.py"
        r"|ui/static/(app\.(js|tsx?)|index\.html|style\.css|lib/|state/|vendor/|ui/)"
        r"|ui/static/panels/(activity|settings|editors|places|stepper)\.(js|tsx?)|ui/static/panels/board/",
        {"core"},
    ),
]

# An area moved to its folder, features/<area>/, needs no rule above: a path in it maps to that
# area unless a narrower rule above names it first (see tests/core/test_boundaries.py).
FEATURE = re.compile(r"features/(\w+)/")

# A route module, where the API's contract lives.
ROUTE = re.compile(r"features/\w+/routes/")


def source_areas(inner):
    """The test areas a path under src/asset_workbench/ can break: the first SOURCE_AREAS rule
    that matches, else the area whose folder holds it; None when nothing knows it."""
    for pattern, wanted in SOURCE_AREAS:
        if re.match(pattern, inner):
            return wanted
    found = FEATURE.match(inner)
    if found and found.group(1) in AREAS:
        return {found.group(1)}
    return None


# A tool is always run whole; what else it can break (libs and asset-workbench areas).
# A tool absent from here stands alone.
TOOL_DEPENDENTS = {
    "frame-extractor": ({"libs/sprite-workbench"}, {"frames"}),
    "frame-picker": ({"libs/sprite-workbench"}, {"frames"}),
    "background-remover": ({"libs/sprite-workbench"}, {"frames"}),
    # frames: edit's resize and normalise; catalog and gallery: character sizes, match size.
    "frame-sizer": ({"libs/sprite-workbench"}, {"frames", "catalog", "gallery"}),
    # frames: edit's strays tab.
    "sprite-cleaner": ({"libs/sprite-workbench"}, {"frames"}),
    "sprite-packer": ({"libs/sprite-workbench"}, {"frames", "export"}),
    "animation-builder": ({"libs/sprite-workbench"}, {"frames"}),
    # core: the model prompts mirror its resources (forge.*) and pass them as parts=.
    "prompt-forge": (set(), {"core", "make", "refine", "llm"}),
    "comfy-batch": (set(), {"make", "refine"}),
    "contact-sheet": (set(), {"gallery"}),
    # make: a palette's "from an image" and an edit's snap read colours with it; core: the
    # board tool read_palette.
    "palette-extractor": (set(), {"make", "core"}),
}
LIB_DEPENDENTS = {
    # The agent tools' registry and a chat's turn: the board tools and the board's chat run on
    # it, and workbench-mcp relays what it answers.
    "workbench-agent": ({MCP}, {"core"}),
    "workbench-core": (set(), {"core"}),
    "sprite-workbench": (set(), {"frames"}),
    # Every area that records an event, and the API schema generated from it.
    "workbench-events": (
        {"libs/sprite-workbench", "schemas/workbench-api"},
        {"core", "make", "refine", "gallery", "frames"},
    ),
    # The marks sit on the renders, the LLM and ComfyUI clients and every changing request.
    "workbench-audit": (set(), {"core", "make", "refine", "llm"}),
    "workbench-export": (set(), {"export"}),
    # The export adapters: sprite-packer writes its engine files through them, the level and
    # game exports too; the model under them reaches every adapter.
    "export-model": (
        {
            "libs/export-godot",
            "libs/export-unity",
            "libs/export-aseprite",
            "libs/export-tiled",
            "libs/export-json",
            "tools/sprite-packer",
            "libs/sprite-workbench",
        },
        {"frames", "export"},
    ),
    "export-godot": ({"tools/sprite-packer", "libs/sprite-workbench"}, {"frames", "export"}),
    "export-unity": ({"tools/sprite-packer", "libs/sprite-workbench"}, {"frames", "export"}),
    "export-aseprite": ({"tools/sprite-packer", "libs/sprite-workbench"}, {"frames", "export"}),
    # Level adapters the level export writes through.
    "export-tiled": (set(), {"export"}),
    "export-json": (set(), {"export"}),
    # Every file handed in is checked through it (uploads.py): import and the library's sounds,
    # a source picture, a board picture, describe, a level's split and picture.
    "workbench-files": (set(), {"core", "gallery", "make", "catalog", "refine"}),
    # The rail, the router and the palette are drawn from what is enabled; settings answer it.
    "workbench-flags": (set(), {"core", "ui"}),
    # The LLM providers and their models: settings, the provider list, the board chat's model.
    "workbench-llm": (set(), {"core", "llm", "ui"}),
    # The model prompts load through it; every writer and describe question reads them.
    "workbench-prompts": (set(), {"core", "make", "catalog", "gallery", "refine", "frames"}),
    # The board's store and the page's sync stream; the page's ops copy is checked against it.
    # workbench-mcp changes boards through it, against a real workbench.
    "workbench-sync": ({MCP}, {"core", "ui"}),
    # The board chat's web search (board_tools/web.py) asks through it.
    "workbench-websearch": (set(), {"core"}),
}

# Which part of asset-workbench may import which: any Python change under src/ can break
# it, whatever area it is in, and it takes a second.
BOUNDARIES = "tests/core/test_boundaries.py"

# Never worth a test run.
IGNORED = re.compile(
    r"^(docs/|samples/|site/|scripts/|\.claude/|\.gitignore|\.gitattributes|ruff\.toml|"
    r"\.git-blame-ignore-revs|"
    r"[^/]+\.(md|png|jpg|txt)$)|\.(md|png|jpg)$|/README|/examples/"
)

# Markdown that is not documentation: what a model is sent (model prompts, prompt-forge's
# resources, the prompt files workbench-prompts' tests load). A change to one is a change of code.
PROMPT_FILES = re.compile(
    r"/model_prompts/|/prompt_forge/resources/|^libs/workbench-prompts/tests/prompts/"
)

PROJECT = re.compile(r"^((?:apps|tools|libs|schemas)/[^/]+)/(.*)$")

# The guide asset-workbench serves (docs/guide/README.md): what it is built from or built into.
GUIDE_BUILT = re.compile(r"^docs/guide/(src|html)/")


def git(*args):
    out = subprocess.run(
        ["git", *args], cwd=ROOT, capture_output=True, text=True, check=True
    ).stdout
    return [line for line in out.splitlines() if line]


def changed_files(base):
    """Committed since `base`, uncommitted, and untracked, as repo-relative paths."""
    paths = set(git("diff", "--name-only", f"{base}...HEAD"))
    paths |= set(git("diff", "--name-only", "HEAD"))
    paths |= set(git("ls-files", "--others", "--exclude-standard"))
    return sorted(paths)


def _whole(runs, project):
    runs[project] = None


def _areas(runs, project, wanted):
    if project in runs and runs[project] is None:
        return
    runs.setdefault(project, set()).update(wanted)


def _dependents(runs, table, name):
    projects, wanted = table[name]
    for other in projects:
        _whole(runs, other)
    if wanted:
        _areas(runs, WB, wanted)


def _plan_lib(runs, project, name, rest):
    if rest.startswith("tests/") or rest.endswith(".py") or rest == "pyproject.toml":
        _whole(runs, project)
    # Its pages carry no unit tests of their own; the host's browser tests are the check.
    _dependents(runs, LIB_DEPENDENTS, name)
    if "/ui/static/" in rest:
        _areas(runs, WB, {"ui"})  # the host's static checks read the library's pages too


def _plan_schema(runs, project, rest):
    _whole(runs, project)
    if rest.startswith("schema/"):
        _areas(runs, WB, {"ui"})  # the page's API types are generated from it
    if rest.startswith(("schema/agent-tools/", "schema/components/schemas/agent")):
        _areas(runs, WB, {"core"})  # the board tools answer what the tools describe
        _whole(runs, MCP)  # and the relay embeds their list


def _plan_wb_tests(runs, rest):
    parts = rest.split("/")[1:]
    if parts[0] == "atlas":
        return  # the design atlas's capture, run by hand (tests/atlas/README.md)
    if parts[0] == "e2e":
        parts = parts[1:]
    if len(parts) > 1 and parts[0] in AREAS:
        _areas(runs, WB, {parts[0]})
    else:
        _whole(runs, WB)  # tests/e2e/conftest.py and loose files


def _plan_wb_source(runs, rest):
    inner = rest[len("src/asset_workbench/") :]
    wanted = source_areas(inner)
    if wanted is None:
        _whole(runs, WB)
    else:
        _areas(runs, WB, wanted)
    if inner.startswith("ui/static/"):
        _areas(runs, WB, {"ui"})
    # A route, a body or an answer changed: the schema test checks the contract.
    if ROUTE.match(inner) or inner == "catalog/models.py":
        _whole(runs, "schemas/workbench-api")
    # What workbench-mcp relays and finds the app by: its tests drive a real one.
    if re.match(
        r"(board|docsync|desktop|settings|cli|agent_tools)\.(py|json)"
        r"|features/core/(board_tools/|board_pictures\.py|routes/(agent|board)\.py)",
        inner,
    ):
        _whole(runs, MCP)


def _plan_wb(runs, rest):
    if rest in ("pyproject.toml", "uv.lock") or rest in ("tests/conftest.py",):
        _whole(runs, WB)
    elif rest == "tsconfig.json" or rest.startswith("types/"):
        _areas(runs, WB, {"ui"})  # the type check, tests/ui/test_types.py
    elif rest.startswith("tests/"):
        _plan_wb_tests(runs, rest)
    elif rest.startswith("src/asset_workbench/"):
        _plan_wb_source(runs, rest)
    else:
        _whole(runs, WB)


def _plan_project(runs, project, rest):
    name = project.split("/", 1)[1]
    if project.startswith("tools/"):
        _whole(runs, project)
        if name in TOOL_DEPENDENTS:
            _dependents(runs, TOOL_DEPENDENTS, name)
    elif project.startswith("libs/"):
        _plan_lib(runs, project, name, rest)
    elif project == "schemas/workbench-api":
        _plan_schema(runs, project, rest)
    elif project == WB:
        _plan_wb(runs, rest)
    else:
        _whole(runs, project)


def _plan_path(runs, notes, path):
    if GUIDE_BUILT.match(path):
        # The app serves the built guide: its help lines and the headings a "?" opens at.
        _areas(runs, WB, {"core", "ui"})
        return
    if IGNORED.search(path) and not PROMPT_FILES.search(path):
        return
    found = PROJECT.match(path)
    if not found:
        notes.append(f"ignored (outside every project): {path}")
        return
    project, rest = found.groups()
    if not (ROOT / project).is_dir():
        notes.append(f"ignored (its project is gone): {path}")
        return
    _plan_project(runs, project, rest)


def plan(paths):
    """Returns ({project: set of areas, or None for the whole project}, [notes])."""
    runs = {}
    notes = []
    for path in paths:
        _plan_path(runs, notes, path)
    return runs, notes


def ruff_commands(paths):
    """ruff over the changed Python (everything when ruff.toml changed), or nothing."""
    config = ROOT / "ruff.toml"
    if not config.is_file():
        return []
    if paths is None or "ruff.toml" in paths:
        targets = ["."]
    else:
        targets = [p for p in paths if p.endswith(".py") and (ROOT / p).is_file()]
    if not targets:
        return []
    pin = re.search(r'^required-version = "==(.+)"', config.read_text(encoding="utf-8"), re.M)
    ruff = ["uvx", "--native-tls", f"ruff@{pin.group(1)}"]
    # --force-exclude: a file named here still obeys ruff.toml's exclude (site/, ...).
    return [
        (["check"], [*ruff, "check", "--force-exclude", *targets]),
        (["format", "--check"], [*ruff, "format", "--check", "--force-exclude", *targets]),
    ]


def boundary_check(paths, runs):
    """The import rules, when asset-workbench's Python changed and its core area is not run."""
    wanted = runs.get(WB, set())
    if wanted is None or "core" in wanted:
        return []
    if not any(p.startswith(f"{WB}/src/") and p.endswith(".py") for p in paths):
        return []
    return [(WB, ["uv", "run", "pytest", "-q", BOUNDARIES])]


# What the guide is built from, what it is built into (html/ and the site's copy), and its build.
DOCS_SOURCES = re.compile(
    r"^(docs/guide/|site/docs/|site/assets/(docs|guide)/|site/style\.css$|tools/[^/]+/examples/"
    r"|apps/asset-workbench/branding/smidja-studio/smidja-studio-logo\.svg$)"
)


def docs_check(paths):
    """The guide (docs/guide/html/ and site/'s copy) against what it is built from, when either
    changed."""
    if paths is not None and not any(DOCS_SOURCES.match(p) for p in paths):
        return []
    return [("docs/guide", [sys.executable, "build.py", "--check"])]


def page_changed(paths):
    """Whether a path changes what the browser tests see; None (--all) counts as changed."""
    return paths is None or any(PAGE.match(path) for path in paths)


def command(project, wanted, docker=False, full=True):
    if (ROOT / project / "go.mod").is_file() and not (ROOT / project / "pyproject.toml").is_file():
        return ["sh", "test.sh"]  # a Go project: its contract generated, then go test
    cmd = ["uv", "run", "pytest", "-q"]
    if project == WB:
        # worksteal: a worker that runs dry takes queued tests from the others, so a few long
        # browser tests do not hold the run's tail.
        cmd += ["-n", workers(docker), "--dist", "worksteal", "--durations=15"]
        marks = [" or ".join(sorted(wanted))] if wanted else []
        if marks and not full:  # the areas' regular tests and the smoke set
            marks = [f"(({marks[0]}) and not e2e) or smoke"]
        elif not full:
            marks = ["not e2e or smoke"]
        if docker:  # what holds only on Windows runs on the host afterwards
            marks.append("not windows")
        if marks:
            cmd += ["-m", marks[0] if len(marks) == 1 else " and ".join(f"({m})" for m in marks)]
    return cmd


NO_DOCKER = """
[docker] no Docker engine answers, so nothing was run.
  Start Docker Desktop and run this again, or pass --host to run the tests on this machine
  (slower under an antivirus, and heavy on sockets: close what else is running first)."""


def _arguments():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--run", action="store_true", help="run the plan, not just print it")
    parser.add_argument("--all", action="store_true", help="every project, whole")
    parser.add_argument("--base", default="main", help="what to diff against (default main)")
    parser.add_argument("--host", action="store_true", help="run every test here, not in Docker")
    parser.add_argument(
        "--full", action="store_true", help="every browser test of the areas, not the smoke set"
    )
    return parser.parse_args()


def _everything():
    """The plan of --all: (runs, notes, full, style, extra)."""
    runs = {
        p.parent.as_posix(): None
        for p in (
            q.relative_to(ROOT)
            for q in [*ROOT.glob("*/*/pyproject.toml"), *ROOT.glob("*/*/go.mod")]
        )
        if p.parts[0] in ("apps", "tools", "libs", "schemas")
    }
    return runs, [], True, ruff_commands(None), docs_check(None)


def _from_changes(args):
    """The plan of what changed since the base: (runs, notes, full, style, extra)."""
    paths = changed_files(args.base)
    runs, notes = plan(paths)
    # A whole asset-workbench run (its build or conftest changed) stays whole.
    full = args.full or page_changed(paths) or runs.get(WB, set()) is None
    if WB in runs and not full:
        notes.append(
            "browser tests: the smoke set only (no page file changed; --full runs the areas')"
        )
    extra = boundary_check(paths, runs) + docs_check(paths)
    return runs, notes, full, ruff_commands(paths), extra


def _run_style(style, run):
    """Print (and with ``run`` run) each ruff command; the names of those that failed."""
    failed = []
    # The style comes first: it takes a second and says the most about a careless change.
    for what, cmd in style:
        targets = cmd[3 + len(what) :]
        what = " ".join(what)
        shown = " ".join(targets) if len(targets) < 4 else f"<{len(targets)} changed files>"
        print(f"\n[ruff] {' '.join(cmd[:3])} {what} {shown}")
        if run and subprocess.run(cmd, cwd=ROOT).returncode != 0:
            failed.append(f"ruff {what}")
    return failed


def _run_steps(steps, run):
    """Print (and with ``run`` run) each step; the labels of those that failed."""
    failed = []
    image = tree = None
    for label, project, cmd, boxed in steps:
        where = " (docker)" if boxed else ""
        shown = " ".join(repr(c) if " " in c else c for c in cmd)
        print(f"\n[{label}]{where} {shown}", flush=True)
        if not run:
            continue
        start = time.time()
        if boxed:
            if image is None:
                image, tree = docker_image(), tree_tar()
            code = subprocess.run(
                in_docker(image, project, cmd, workers(True)), input=tree
            ).returncode
        else:
            code = subprocess.run(cmd, cwd=ROOT / project).returncode
        print(f"[{label}] {'ok' if code == 0 else 'FAILED'} in {time.time() - start:.0f}s")
        if code != 0:
            failed.append(label)
    return failed


def main():
    args = _arguments()
    runs, notes, full, style, extra = _everything() if args.all else _from_changes(args)

    for note in notes:
        print(note)
    if not runs and not style and not extra:
        print("nothing to test")
        return 0

    failed = _run_style(style, args.run)
    docker = not args.host and bool(runs) and docker_ready()
    if not args.host and runs and not docker:
        if args.run:
            print(NO_DOCKER, flush=True)
            return 2
        print("\n[docker] no Docker engine answers: --run would refuse (see --host)", flush=True)
    # (label, where it runs from, the command, whether it goes into the container)
    steps = [(p, p, command(p, runs[p], docker, full), docker) for p in sorted(runs)]
    if docker and WB in runs:
        steps.append((f"{WB} windows", WB, ["uv", "run", "pytest", "-q", "-m", "windows"], False))
    steps += [(p, p, cmd, False) for p, cmd in extra]

    failed += _run_steps(steps, args.run)
    if failed:
        print("\nfailed: " + ", ".join(failed))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
