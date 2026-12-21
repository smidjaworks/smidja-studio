"""The page's modules type-check, in two passes over one tree (see tsconfig.json):

- tsconfig.json: the `.ts` and `.tsx` modules, strict, TSX props included;
- tsconfig.js.json: the `.js` modules that start with `// @ts-check`, by their JSDoc, as before.

Each pass reads the other kind for its types, so each counts only its own kind's errors: a
`.js` module a `.tsx` one imports is not held to strict. Both read the declarations beside the
vendored files and the API types generated from schemas/workbench-api (types/api.d.ts, not
tracked). tsc only checks; esbuild compiles (ui/pagebuild.py).

Needs node (npx); skipped without it. types/api.d.ts is generated first when it is
missing or older than the schema. A `tsc` of the pinned version on the PATH (the Docker
image's) is used as it is, without npx."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path

import pytest

APP = Path(__file__).resolve().parents[2]
SCHEMA = APP.parent.parent / "schemas" / "workbench-api"
API_TYPES = APP / "types" / "api.d.ts"
TYPESCRIPT_VERSION = "7.0.2"

NPX = shutil.which("npx")
SH = shutil.which("sh")
# An error line: `path(line,col): error TSnnnn: ...`; the lines under it belong to it.
ERROR = re.compile(r"^(\S.*?)\(\d+,\d+\): error TS\d+")


def _schema_changed_since(path: Path) -> bool:
    if not path.is_file():
        return True
    built = path.stat().st_mtime
    return any(f.stat().st_mtime > built for f in (SCHEMA / "schema").rglob("*.yaml"))


def _run(args: list[str], cwd: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        args, cwd=cwd, capture_output=True, text=True, encoding="utf-8", timeout=600
    )


def _tsc() -> list[str]:
    found = shutil.which("tsc")
    if found and f"Version {TYPESCRIPT_VERSION}" in _run([found, "--version"], APP).stdout:
        return [found]
    return [NPX, "--yes", "-p", f"typescript@{TYPESCRIPT_VERSION}", "tsc"]


def errors_in(output: str, suffixes: tuple[str, ...]) -> list[str]:
    """The errors tsc printed for files ending in one of `suffixes`, each with its lines."""
    kept: list[str] = []
    keep = False
    for line in output.splitlines():
        start = ERROR.match(line)
        if start:
            keep = start.group(1).endswith(suffixes)
        elif not line.startswith(" "):
            keep = False  # a summary line, or an error with no file
            if "error TS" in line:
                kept.append(line)
            continue
        if keep:
            kept.append(line)
    return kept


@contextmanager
def _one_worker_at_a_time():
    """The run's workers take turns: two npx installing one package at once break each other's cache
    (ENOTEMPTY), and the second finds the types made. The folder is this run's own (xdist's id), so
    one left by a killed run is never waited on."""
    held = (
        Path(tempfile.gettempdir())
        / f"aw-types-{os.environ.get('PYTEST_XDIST_TESTRUNUID', os.getpid())}"
    )
    deadline = time.monotonic() + 600
    while True:
        try:
            held.mkdir()
            break
        except FileExistsError:
            assert time.monotonic() < deadline, f"{held} was held for 10 minutes"
            time.sleep(0.2)
    try:
        yield
    finally:
        held.rmdir()


@pytest.fixture(scope="module")
def tsc():
    if not (NPX and SH):
        pytest.skip("needs node (npx) and sh")
    with _one_worker_at_a_time():
        if _schema_changed_since(API_TYPES):
            made = _run([SH, "generate-types.sh"], SCHEMA)
            assert made.returncode == 0, made.stdout + made.stderr
    return _tsc()


def test_the_typescript_modules_type_check_strictly(tsc):
    checked = _run([*tsc, "-p", "tsconfig.json"], APP)
    wrong = errors_in(checked.stdout, (".ts", ".tsx", ".json"))
    assert not wrong, "\n".join(wrong)


def test_the_checked_js_modules_type_check(tsc):
    checked = _run([*tsc, "-p", "tsconfig.js.json"], APP)
    wrong = errors_in(checked.stdout, (".js", ".json"))
    assert not wrong, "\n".join(wrong)


def test_errors_are_told_apart_by_the_file_they_are_in():
    output = (
        "a/one.js(1,2): error TS7006: Parameter 'x' implicitly has an 'any' type.\n"
        "a/two.tsx(3,4): error TS2322: Type 'string' is not assignable to type 'number'.\n"
        "  Type 'string' is not assignable.\n"
        "a/three.d.ts(5,6): error TS2304: Cannot find name 'Foo'.\n"
        "error TS5083: Cannot read file 'tsconfig.json'.\n"
    )
    assert errors_in(output, (".ts", ".tsx")) == [
        "a/two.tsx(3,4): error TS2322: Type 'string' is not assignable to type 'number'.",
        "  Type 'string' is not assignable.",
        "a/three.d.ts(5,6): error TS2304: Cannot find name 'Foo'.",
        "error TS5083: Cannot read file 'tsconfig.json'.",
    ]
    assert errors_in(output, (".js",)) == [
        "a/one.js(1,2): error TS7006: Parameter 'x' implicitly has an 'any' type.",
        "error TS5083: Cannot read file 'tsconfig.json'.",
    ]


def test_an_error_in_the_config_fails_both_checks():
    # tsc stops at a bad tsconfig without checking a file: that must not read as clean.
    output = "tsconfig.json(27,5): error TS5102: Option 'baseUrl' has been removed.\n"
    assert errors_in(output, (".ts", ".tsx", ".json")) == [output.strip()]
    assert errors_in(output, (".js", ".json")) == [output.strip()]
