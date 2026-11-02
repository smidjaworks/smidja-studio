#!/usr/bin/env python3
"""Say which tests a change needs, and run them.

Reads what differs from main (commits, uncommitted and untracked files), maps each
path to the projects and asset-workbench test areas it can break, and prints one
`uv run pytest` per project. `--run` runs them. Standard library only: there is no
root environment, so run it with any Python 3.11+.

    python scripts/affected-tests.py            # print the plan
    python scripts/affected-tests.py --run      # run it
    python scripts/affected-tests.py --all      # every project, whole (before main)
    python scripts/affected-tests.py --run --host   # on this machine, not in Docker

The tests run in a Linux container (docker/tests/Dockerfile) whenever Docker answers, so
the host's antivirus never sees the servers, browsers and files they make; the working
tree is streamed in (tracked and untracked files, not what .gitignore names), nothing is
mounted. Only asset-workbench's `windows` tests (what holds only on Windows) then run here.
Without Docker, or with --host, everything runs here as before. Ruff and the docs check
always run here.

A path nothing maps runs its whole project; one outside every project is ignored
when it is documentation or tooling, and reported otherwise. A changed site/docs-src/
page or tool example also checks that site/docs/ was regenerated from it. The tables below come
from the "Tests:" and code-map lines of docs/spec/sections/ and the dependency
graph in CLAUDE.md; keep them in step with both.
"""

import argparse
import hashlib
import io
import os
import re
import shlex
import shutil
import ssl
import subprocess
import sys
import tarfile
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WB = "apps/asset-workbench"
SRC = f"{WB}/src/asset_workbench/"

# asset-workbench's test areas are the folders of tests/ and tests/e2e/ (and the
# pytest markers of the same name, see tests/conftest.py).
AREAS = ("catalog", "core", "export", "frames", "gallery", "llm", "make", "refine", "ui")

# Workers for asset-workbench: each browser test holds a Chrome page, so cap the
# count rather than take every core: two keep the machine usable. AW_TEST_WORKERS=4 runs faster.
WORKERS = os.environ.get("AW_TEST_WORKERS", "2")

# Paths under asset-workbench/src/asset_workbench/ -> the areas they can break.
# First match wins, so a narrow rule goes above the folder it sits in. Which one area owns
# each file (for the import rules) is AREAS in tests/core/test_boundaries.py.
SOURCE_AREAS = [
    # What is written out of the workbench, and what it reads from the catalog to do so.
    (
        r"exports/|catalog/export\.py|services/(exporter|game_export|level_export)\.py"
        r"|ui/static/panels/level_export\.js|ui/static/stages/catalog/game_export\.js"
        r"|ui/static/shared/exportdialog\.js",
        {"export"},
    ),
    (r"services/catalog_assign\.py", {"catalog", "export"}),
    (r"services/character_sizes\.py", {"catalog", "export", "frames"}),
    # The level editor: its tests are the catalog's, and the level export reads it.
    (
        r"services/(levels|level_layers|level_budget)\.py|web/routes/levels\.py"
        r"|ui/static/panels/level_",
        {"catalog", "export"},
    ),
    # The story place: its tests are the catalog's.
    (
        r"services/(story\w*|dialog_script)\.py|web/routes/story\.py|ui/static/panels/story",
        {"catalog"},
    ),
    # The game's tags: the tags tab and describe's suggestions (gallery), the catalog's tag field.
    (
        r"catalog/(tag_words|repository/tags|db/shared)\.py|services/tag\w*\.py"
        r"|web/routes/tags\.py|ui/static/shared/(tags_tab|tag_vocab)\.js",
        {"gallery", "catalog"},
    ),
    (r"catalog/(prompt_query|db/prompts|repository/prompts)", {"catalog", "make", "refine"}),
    (r"catalog/|web/routes/catalog\.py|ui/static/stages/catalog/", {"catalog"}),
    (r"services/catalog_links\.py", {"catalog", "frames"}),
    (r"llm|providers\.py|services/llm_service\.py", {"llm", "make", "refine"}),
    (
        r"gallery\.py|marks\.py|lineage\.py|catalog/(library_query|repository/library|db/library)"
        r"|services/(assets|gallery_service|looks|likeness_service|backgrounds|lineage_service"
        r"|file_facts)\.py"
        r"|web/routes/(assets|gallery|looks|lineage)\.py"
        r"|ui/static/stages/(gallery|assets)\w*\.js|ui/static/shared/assets_search\.js"
        r"|ui/static/shared/(marks|lightbox|history|imagetile|thumb|gallery_scope)\.js",
        {"gallery"},
    ),
    (
        r"generate_stage\.py|prompts_stage\.py"
        r"|services/(render_queue|sweep|comfy_service|media_knobs|references|prompt_library"
        r"|refine_\w+|describe_service)\.py"
        r"|web/render_jobs\.py|web/refine_steps\.py"
        r"|web/routes/(generate|renders|comfy|prompts|prompt_library|refine|describe)\.py"
        r"|ui/static/stages/(generate|prompt|batch_row|own_prompts|pipeline|describe_dialog|refine_panel|clip_sources)"
        r"|ui/static/panels/(prompts|batchview)"
        r"|ui/static/shared/(prompt_|pipeline_kind|sources|param_kinds|describe_pick|comfy_status)",
        {"make", "refine"},
    ),
    (
        r"studio\.py|frameset\.py|thumbs\.py|services/set_admin\.py"
        r"|web/routes/(build|build_ui|framesets)\.py"
        r"|ui/static/stages/build/|ui/static/panels/frame_sets\.js|ui/static/shared/removeset\.js",
        {"frames"},
    ),
    (
        r"(server|cli|projects|projectdir|board|events|settings|preferences|keystore|activity_days|migrate|summary)\.py"
        r"|services/(registry|settings_service|progress|fsbrowse|editors)\.py"
        r"|web/routes/(projects|board|state|events|progress|settings|preferences|editors|browse|quit|static)\.py"
        r"|ui/static/(app\.js|index\.html|style\.css|lib/|state/|vendor/|ui/)"
        r"|ui/static/panels/(activity|settings|editors|places|stepper)\.js|ui/static/panels/board/",
        {"core"},
    ),
]

# A tool is always run whole; what else it can break (libs and asset-workbench areas).
# A tool absent from here stands alone.
TOOL_DEPENDENTS = {
    "frame-extractor": ({"libs/sprite-workbench"}, {"frames"}),
    "frame-picker": ({"libs/sprite-workbench"}, {"frames"}),
    "background-remover": ({"libs/sprite-workbench"}, {"frames"}),
    "sprite-packer": ({"libs/sprite-workbench"}, {"frames", "export"}),
    "animation-builder": ({"libs/sprite-workbench"}, {"frames"}),
    "prompt-forge": (set(), {"make", "refine", "llm"}),
    "comfy-batch": (set(), {"make", "refine"}),
    "contact-sheet": (set(), {"gallery"}),
}
LIB_DEPENDENTS = {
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
}

# Which part of asset-workbench may import which: any Python change under src/ can break
# it, whatever area it is in, and it takes a second.
BOUNDARIES = "tests/core/test_boundaries.py"

# Never worth a test run.
IGNORED = re.compile(
    r"^(docs/|samples/|scripts/|\.claude/|\.gitignore|\.gitattributes|ruff\.toml|"
    r"\.git-blame-ignore-revs|"
    r"[^/]+\.(md|png|jpg|txt)$)|\.(md|png|jpg)$|/(README|CHANGELOG)|/examples/"
)

PROJECT = re.compile(r"^((?:apps|tools|libs|schemas)/[^/]+)/(.*)$")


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


def plan(paths):
    """Returns ({project: set of areas, or None for the whole project}, [notes])."""
    runs = {}
    notes = []

    def whole(project):
        runs[project] = None

    def areas(project, wanted):
        if project in runs and runs[project] is None:
            return
        runs.setdefault(project, set()).update(wanted)

    def dependents(table, name):
        projects, wanted = table[name]
        for other in projects:
            whole(other)
        if wanted:
            areas(WB, wanted)

    for path in paths:
        if IGNORED.search(path):
            continue
        found = PROJECT.match(path)
        if not found:
            notes.append(f"ignored (outside every project): {path}")
            continue
        project, rest = found.groups()
        name = project.split("/", 1)[1]

        if project.startswith("tools/"):
            whole(project)
            if name in TOOL_DEPENDENTS:
                dependents(TOOL_DEPENDENTS, name)
        elif project.startswith("libs/"):
            if rest.startswith("tests/") or rest.endswith(".py") or rest == "pyproject.toml":
                whole(project)
            # Its pages carry no unit tests of their own; the host's browser tests are the check.
            dependents(LIB_DEPENDENTS, name)
            if "/ui/static/" in rest:
                areas(WB, {"ui"})  # the host's static checks read the library's pages too
        elif project == "schemas/workbench-api":
            whole(project)
            if rest.startswith("schema/"):
                areas(WB, {"ui"})  # the page's API types are generated from it
        elif project == WB:
            if rest in ("pyproject.toml", "uv.lock") or rest in ("tests/conftest.py",):
                whole(project)
            elif rest == "tsconfig.json" or rest.startswith("types/"):
                areas(project, {"ui"})  # the type check, tests/ui/test_types.py
            elif rest.startswith("tests/"):
                parts = rest.split("/")[1:]
                if parts[0] == "e2e":
                    parts = parts[1:]
                if len(parts) > 1 and parts[0] in AREAS:
                    areas(project, {parts[0]})
                else:
                    whole(project)  # tests/e2e/conftest.py and loose files
            elif rest.startswith("src/asset_workbench/"):
                inner = rest[len("src/asset_workbench/") :]
                for pattern, wanted in SOURCE_AREAS:
                    if re.match(pattern, inner):
                        areas(project, wanted)
                        break
                else:
                    whole(project)
                if inner.startswith("ui/static/"):
                    areas(project, {"ui"})
                # A route, a body or an answer changed: the schema test checks the contract.
                if inner.startswith("web/routes/") or inner == "catalog/models.py":
                    whole("schemas/workbench-api")
            else:
                whole(project)
        else:
            whole(project)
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
    return [
        (["check"], [*ruff, "check", *targets]),
        (["format", "--check"], [*ruff, "format", "--check", *targets]),
    ]


def boundary_check(paths, runs):
    """The import rules, when asset-workbench's Python changed and its core area is not run."""
    wanted = runs.get(WB, set())
    if wanted is None or "core" in wanted:
        return []
    if not any(p.startswith(f"{WB}/src/") and p.endswith(".py") for p in paths):
        return []
    return [(WB, ["uv", "run", "pytest", "-q", BOUNDARIES])]


DOCS_SOURCES = re.compile(
    r"^(site/docs-src/|site/assets/guide/|tools/[^/]+/examples/|site/build-docs\.py$)"
)


def docs_check(paths):
    """The user docs (site/docs/) against what they are built from, when that changed."""
    if paths is not None and not any(DOCS_SOURCES.match(p) for p in paths):
        return []
    return [("site", [sys.executable, "build-docs.py", "--check"])]


def command(project, wanted, docker=False):
    cmd = ["uv", "run", "pytest", "-q"]
    if project == WB:
        cmd += ["-n", WORKERS]
        marks = [" or ".join(sorted(wanted))] if wanted else []
        if docker:  # what holds only on Windows runs on the host afterwards
            marks.append("not windows")
        if marks:
            cmd += ["-m", marks[0] if len(marks) == 1 else " and ".join(f"({m})" for m in marks)]
    return cmd


# The Docker test runner. Its venvs and uv's cache live in volumes, so a run after the first
# only syncs what changed; each project's venv sits at its own path under /venvs.
DOCKERFILE = ROOT / "docker" / "tests" / "Dockerfile"
VOLUMES = ("smidja-tests-venvs:/venvs", "smidja-tests-cache:/cache")


def docker_ready():
    """Whether a Docker engine answers (the CLI alone is not enough)."""
    if not shutil.which("docker"):
        return False
    probe = subprocess.run(
        ["docker", "info", "--format", "{{.OSType}}"], capture_output=True, text=True
    )
    return probe.returncode == 0 and probe.stdout.strip() == "linux"


def host_roots():
    """The host's trusted root certificates as PEM: on Windows the system store (a
    TLS-inspecting scanner's root lives there only), elsewhere the default bundle."""
    if sys.platform == "win32":
        ders = {der for der, enc, _ in ssl.enum_certificates("ROOT") if enc == "x509_asn"}
        return "".join(ssl.DER_cert_to_PEM_cert(der) for der in sorted(ders))
    cafile = ssl.get_default_verify_paths().cafile
    return Path(cafile).read_text(encoding="ascii") if cafile and Path(cafile).is_file() else ""


def docker_image():
    """The runner's tag, built first when this Dockerfile and these roots have none yet."""
    roots = host_roots()
    recipe = DOCKERFILE.read_bytes()
    tag = "smidja-tests:" + hashlib.sha256(recipe + roots.encode()).hexdigest()[:12]
    if subprocess.run(["docker", "image", "inspect", tag], capture_output=True).returncode == 0:
        return tag
    print(
        f"\n[docker] building {tag} (once per change of {DOCKERFILE.relative_to(ROOT).as_posix()})"
    )
    with tempfile.TemporaryDirectory() as context:
        shutil.copy(DOCKERFILE, Path(context) / "Dockerfile")
        Path(context, "host-roots.pem").write_text(roots, encoding="ascii", newline="\n")
        if subprocess.run(["docker", "build", "-q", "-t", tag, context]).returncode != 0:
            raise SystemExit("[docker] the test image did not build")
    return tag


def tree_tar():
    """The working tree as a tar: tracked and untracked files, not what .gitignore names."""
    listed = ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"]
    names = subprocess.run(listed, cwd=ROOT, capture_output=True, check=True).stdout
    names = names.decode("utf-8").split("\0")
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w") as tar:
        for name in names:
            path = ROOT / name
            if name and path.is_file():  # a deleted but tracked file is not there
                tar.add(path, arcname=name, recursive=False)
    return buffer.getvalue()


def in_docker(image, project, cmd):
    """`cmd` in a fresh runner with the tree unpacked under /repo, run from `project`."""
    script = f"tar -xf - -C /repo && cd /repo/{project} && exec {shlex.join(cmd)}"
    return [
        "docker", "run", "--rm", "-i", "--ipc=host",
        *(arg for volume in VOLUMES for arg in ("-v", volume)),
        "-e", f"UV_PROJECT_ENVIRONMENT=/venvs/{project}",
        "-e", f"AW_TEST_WORKERS={WORKERS}",
        image, "sh", "-c", script,
    ]  # fmt: skip


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--run", action="store_true", help="run the plan, not just print it")
    parser.add_argument("--all", action="store_true", help="every project, whole")
    parser.add_argument("--base", default="main", help="what to diff against (default main)")
    parser.add_argument("--host", action="store_true", help="run every test here, not in Docker")
    args = parser.parse_args()

    if args.all:
        runs = {
            p.parent.as_posix(): None
            for p in (q.relative_to(ROOT) for q in ROOT.glob("*/*/pyproject.toml"))
            if p.parts[0] in ("apps", "tools", "libs", "schemas")
        }
        notes = []
        style = ruff_commands(None)
        extra = docs_check(None)
    else:
        paths = changed_files(args.base)
        runs, notes = plan(paths)
        style = ruff_commands(paths)
        extra = boundary_check(paths, runs) + docs_check(paths)

    for note in notes:
        print(note)
    if not runs and not style and not extra:
        print("nothing to test")
        return 0

    failed = []
    # The style comes first: it takes a second and says the most about a careless change.
    for what, cmd in style:
        targets = cmd[3 + len(what) :]
        what = " ".join(what)
        shown = " ".join(targets) if len(targets) < 4 else f"<{len(targets)} changed files>"
        print(f"\n[ruff] {' '.join(cmd[:3])} {what} {shown}")
        if args.run and subprocess.run(cmd, cwd=ROOT).returncode != 0:
            failed.append(f"ruff {what}")
    docker = not args.host and bool(runs) and docker_ready()
    if not args.host and runs and not docker:
        print("\n[docker] no Docker engine answers: the tests run on this machine")
    # (label, where it runs from, the command, whether it goes into the container)
    steps = [(p, p, command(p, runs[p], docker), docker) for p in sorted(runs)]
    if docker and WB in runs:
        steps.append((f"{WB} windows", WB, ["uv", "run", "pytest", "-q", "-m", "windows"], False))
    steps += [(p, p, cmd, False) for p, cmd in extra]

    image = tree = None
    for label, project, cmd, boxed in steps:
        where = " (docker)" if boxed else ""
        print(f"\n[{label}]{where} {' '.join(repr(c) if ' ' in c else c for c in cmd)}")
        if not args.run:
            continue
        start = time.time()
        if boxed:
            if image is None:
                image, tree = docker_image(), tree_tar()
            code = subprocess.run(in_docker(image, project, cmd), input=tree).returncode
        else:
            code = subprocess.run(cmd, cwd=ROOT / project).returncode
        print(f"[{label}] {'ok' if code == 0 else 'FAILED'} in {time.time() - start:.0f}s")
        if code != 0:
            failed.append(label)
    if failed:
        print("\nfailed: " + ", ".join(failed))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
