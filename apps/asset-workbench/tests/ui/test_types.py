"""The page's modules type-check: tsc reads the ones that start with `// @ts-check`
(tsconfig.json), their JSDoc, the declarations beside the vendored files and the API
types generated from schemas/workbench-api (types/api.d.ts, not tracked). Nothing is
built or emitted; the page is served as it is.

Needs node (npx); skipped without it. types/api.d.ts is generated first when it is
missing or older than the schema."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

APP = Path(__file__).resolve().parents[2]
SCHEMA = APP.parent.parent / "schemas" / "workbench-api"
API_TYPES = APP / "types" / "api.d.ts"
TYPESCRIPT_VERSION = "5.6.3"

NPX = shutil.which("npx")
SH = shutil.which("sh")


def _schema_changed_since(path: Path) -> bool:
    if not path.is_file():
        return True
    built = path.stat().st_mtime
    return any(f.stat().st_mtime > built for f in (SCHEMA / "schema").rglob("*.yaml"))


def _run(args: list[str], cwd: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        args, cwd=cwd, capture_output=True, text=True, encoding="utf-8", timeout=600
    )


@pytest.mark.skipif(not (NPX and SH), reason="needs node (npx) and sh")
def test_the_checked_modules_type_check():
    if _schema_changed_since(API_TYPES):
        made = _run([SH, "generate-types.sh"], SCHEMA)
        assert made.returncode == 0, made.stdout + made.stderr
    checked = _run(
        [NPX, "--yes", "-p", f"typescript@{TYPESCRIPT_VERSION}", "tsc", "-p", "tsconfig.json"], APP
    )
    assert checked.returncode == 0, checked.stdout + checked.stderr
