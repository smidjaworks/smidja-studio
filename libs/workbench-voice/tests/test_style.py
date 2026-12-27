"""This project's Python is linted and formatted as the repo's ruff.toml says.

The same file sits in every project's tests on purpose. The ruff version is the one
ruff.toml pins, run through uvx, so no project depends on ruff.
"""

import shutil
import subprocess
import tomllib
from pathlib import Path

import pytest

HERE = Path(__file__).resolve()
PROJECT = next(p for p in HERE.parents if (p / "pyproject.toml").is_file())
CONFIG = next((p / "ruff.toml" for p in PROJECT.parents if (p / "ruff.toml").is_file()), None)


@pytest.mark.parametrize("args", [["check"], ["format", "--check"]], ids=["lint", "format"])
def test_the_code_is_as_ruff_wants_it(args):
    if CONFIG is None or shutil.which("uvx") is None:
        pytest.skip("needs uvx and the repo's ruff.toml")
    pin = tomllib.loads(CONFIG.read_text(encoding="utf-8"))["required-version"].lstrip("=")
    done = subprocess.run(
        ["uvx", "--system-certs", f"ruff@{pin}", *args, "."],
        cwd=PROJECT,
        capture_output=True,
        text=True,
    )
    assert done.returncode == 0, f"uvx ruff@{pin} {' '.join(args)} .\n{done.stdout}{done.stderr}"
