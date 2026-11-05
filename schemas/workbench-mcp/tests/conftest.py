"""Bundle the tools and the slice, and write tools.json, before the tests read them.

The bundles are generated and not tracked, so they are made afresh for a run, into build/ (the
same place generate.sh puts them), and tools.json into a folder of the run's own.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

PROJECT = Path(__file__).resolve().parents[1]
REDOCLY_VERSION = "2.54.3"


def redocly(*args: str) -> None:
    npx = shutil.which("npx")
    if npx is None:
        pytest.exit("npx is needed to bundle the schema (Redocly CLI)", 1)
    done = subprocess.run(
        [npx, "--yes", f"@redocly/cli@{REDOCLY_VERSION}", *args],
        cwd=PROJECT,
        capture_output=True,
        encoding="utf-8",
        errors="replace",
        env={**os.environ, "NO_UPDATE_NOTIFIER": "1"},
    )
    if done.returncode:
        pytest.exit(f"redocly {' '.join(args)} failed:\n{done.stdout}{done.stderr}", 1)


@pytest.fixture(scope="session")
def generated(tmp_path_factory):
    """tools.json as generate.py writes it, from fresh bundles."""
    (PROJECT / "build").mkdir(exist_ok=True)
    redocly("bundle", "tools", "--output", "build/tools.yaml", "--ext", "yaml")
    redocly("bundle", "slice", "--output", "build/slice.yaml", "--ext", "yaml")
    out = tmp_path_factory.mktemp("contract")
    subprocess.run([sys.executable, "generate.py", str(out)], cwd=PROJECT, check=True)
    return json.loads((out / "tools.json").read_text(encoding="utf-8"))
