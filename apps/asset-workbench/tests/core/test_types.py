"""This project's Python type-checks as its pyproject.toml's [tool.basedpyright] says.

The same file sits in every project's tests on purpose. basedpyright runs through uvx at the
pin below, against the interpreter running these tests, so no project depends on it and what
it reads is the project's own environment (a .venv here, /venvs in Docker). A project that is
not clean yet keeps a baseline (.basedpyright/baseline.json), which only ever shrinks.
Bumping the pin: change it here, in every project's copy, and in CONTRIBUTING.md.
"""

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.guard

PIN = "1.40.2"
HERE = Path(__file__).resolve()
PROJECT = next(p for p in HERE.parents if (p / "pyproject.toml").is_file())


def test_the_code_is_as_the_type_checker_wants_it():
    if shutil.which("uvx") is None:
        pytest.skip("needs uvx")
    done = subprocess.run(
        ["uvx", "--system-certs", f"basedpyright@{PIN}", "--pythonpath", sys.executable],
        cwd=PROJECT,
        capture_output=True,
        text=True,
    )
    assert done.returncode == 0, f"uvx basedpyright@{PIN}\n{done.stdout[-6000:]}{done.stderr}"
