"""The page as one bundle, for the browser tests.

A page load is some eight hundred modules, each a request the test's server answers and the browser
compiles again (every test has a fresh browser context): most of a browser test's time and CPU.
Bundled, the same page is a handful of files. The app itself serves the modules one by one, so the
smoke set (e2e/core/test_smoke.py) keeps loading them that way, and AW_TEST_BUNDLE=0 makes every
browser test do so.
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

from asset_workbench.ui.pagebuild import FLAGS, STATIC, esbuild_command

TESTS = Path(__file__).resolve().parent
HOST = "stages/build/build_host.tsx"
CHUNKS = "chunks"


def step_pages() -> list[str]:
    """The modules build_host.tsx loads by a URL it works out (its PAGES), which esbuild cannot
    see: relative to stages/build/, without the suffix."""
    table = re.search(r"const PAGES\b.*?\n\};", (STATIC / HOST).read_text("utf-8"), re.S)
    pages = re.findall(r'\["\./(.+?)\.js",', table.group(0)) if table else []
    assert pages, f"no step pages found in {HOST}"
    return pages


def named_by_tests() -> list[str]:
    """The page's modules a browser test names by URL (``import("/lib/looks.js")`` in the page),
    without the suffix. Each is a file of the bundle too: left out, the test would load the module
    a second time, with none of the page's own state in it."""
    named = re.compile(
        r"""["'`]/((?:app|lib|ui|state|shared|panels|stages|vendor)/[\w./]+)\.js["'`]"""
    )
    found = {
        module
        for path in TESTS.rglob("*.py")
        for module in named.findall(path.read_text(encoding="utf-8"))
    }
    return sorted(module for module in found if _is_source(module))


def _is_source(module: str) -> bool:
    return any((STATIC / (module + suffix)).is_file() for suffix in (".tsx", ".ts", ".js"))


def _source(module: str) -> str:
    return next(
        f"{module}{suffix}"
        for suffix in (".tsx", ".ts", ".js")
        if (STATIC / (module + suffix)).is_file()
    )


def bundle_flags() -> list[str]:
    """How esbuild bundles the page's modules, for the browser tests here and the unit tests in
    Node (tests/ui/test_page_units.py): the app's own flags, and what index.html's import map says."""
    return [
        "--bundle",
        f"--alias:preact={STATIC / 'vendor/preact.module.js'}",
        f"--alias:preact/jsx-runtime={STATIC / 'vendor/jsx-runtime.module.js'}",
        *FLAGS,
    ]


def bundle(out: Path) -> Path | None:
    """Bundle the page into ``out``: app.js, a file per step page and per module a test names, what
    they share in chunks so that each module is still there once. None when esbuild is not here."""
    command = esbuild_command()
    if command is None:
        return None
    pages = {f"stages/build/{page}" for page in step_pages()}
    entries = ["app", *sorted(pages.union(named_by_tests()))]
    done = subprocess.run(
        [
            *command,
            *(_source(module) for module in entries),
            *bundle_flags(),
            "--splitting",
            f"--outdir={out}",
            f"--outbase={STATIC}",
            f"--chunk-names={CHUNKS}/[name]-[hash]",
        ],
        cwd=STATIC,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    assert done.returncode == 0, f"the page did not bundle:\n{done.stderr}"
    # build_host's `./pick.js` is now asked for beside whichever file it was bundled into.
    for page in step_pages():
        for beside in (out, out / CHUNKS):
            stand_in = beside / f"{page}.js"
            stand_in.parent.mkdir(parents=True, exist_ok=True)
            stand_in.write_text(f'export * from "/stages/build/{page}.js";\n', encoding="utf-8")
    return out
