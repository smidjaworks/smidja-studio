"""Bundle the schema before the tests read it.

The bundle is generated and not tracked, so a fresh checkout has none, and one
left over from an older ``schema/`` would test the wrong thing. It is rebuilt when
it is missing or older than any file under ``schema/``.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

PROJECT = Path(__file__).resolve().parents[1]
BUNDLE = PROJECT / "src" / "workbench_api" / "openapi.yaml"


def stale() -> bool:
    if not BUNDLE.is_file():
        return True
    built = BUNDLE.stat().st_mtime
    return any(f.stat().st_mtime > built for f in (PROJECT / "schema").rglob("*.yaml"))


@pytest.fixture(scope="session", autouse=True)
def bundled_schema():
    if not stale():
        return
    if shutil.which("npx") is None and shutil.which("docker") is None:
        pytest.exit(
            "the schema is not bundled and neither npx nor docker is here: run `sh bundle-schema.sh`",
            1,
        )
    sh = shutil.which("sh") or "sh"
    done = subprocess.run(
        [sh, "bundle-schema.sh"],
        cwd=PROJECT,
        capture_output=True,
        encoding="utf-8",
        errors="replace",
    )
    if done.returncode:
        pytest.exit(f"bundle-schema.sh failed:\n{done.stdout}{done.stderr}", 1)
