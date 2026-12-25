"""The page's calculations, checked by Node's own test runner (`node --test`) without a browser.

Each `unit/*.test.ts` is bundled with the page modules it imports by the esbuild that compiles the
page, once a run, after `unit/globals.ts` (the few browser globals those modules read as they load).
What needs the real page (a click, focus, drawing, layout, a request) is a browser test, tests/e2e/.

Needs node (npx, or the pinned esbuild on the PATH); skipped without it.

    task workbench:unit
    task workbench:unit FILE=ink_model      # the files whose name holds it (AW_UNIT)
"""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest
from e2e.page_bundle import bundle_flags

from asset_workbench.ui.pagebuild import esbuild_command

UNIT = Path(__file__).resolve().parent / "unit"
NODE = shutil.which("node")


def _run(args: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        args, cwd=cwd, capture_output=True, text=True, encoding="utf-8", timeout=120
    )


def _bundled(esbuild: list[str], tests: list[Path], out: Path) -> list[str]:
    """Each test file and what it imports as one module Node can run, beside its source map."""
    made = _run(
        [
            *esbuild,
            *(path.name for path in tests),
            *bundle_flags(),
            f"--inject:{UNIT / 'globals.ts'}",
            "--external:node:*",
            "--out-extension:.js=.mjs",
            f"--outdir={out}",
            f"--outbase={UNIT}",
        ],
        UNIT,
    )
    assert made.returncode == 0, f"the unit tests did not bundle:\n{made.stderr}"
    return [str(out / f"{path.stem}.mjs") for path in tests]


def _failures(output: str) -> str:
    """What failed, each with its name, message and place: the end of the spec reporter's output."""
    return output[max(output.find("failing tests:"), 0) :]


def test_the_pages_calculations_hold(tmp_path: Path):
    esbuild = esbuild_command() if NODE else None
    if not (NODE and esbuild):
        pytest.skip("needs node (npx)")
    wanted = os.environ.get("AW_UNIT", "")
    tests = sorted(path for path in UNIT.glob("*.test.ts") if wanted in path.name)
    assert tests, f"no unit test is called {wanted or '*.test.ts'}"
    modules = _bundled(esbuild, tests, tmp_path)
    run = _run([NODE, "--enable-source-maps", "--test", "--test-reporter=spec", *modules], tmp_path)
    if run.returncode:
        pytest.fail(_failures(run.stdout) + run.stderr, pytrace=False)
