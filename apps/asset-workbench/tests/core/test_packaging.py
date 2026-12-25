"""The package the setup installs holds every tracked source file: hatchling leaves out what
.gitignore names (``build/``, ``frames/``, ...) unless pyproject lists it as an artifact."""

from __future__ import annotations

import fnmatch
import subprocess
import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


def _git(*args: str) -> list[str]:
    try:
        found = subprocess.run(
            ["git", *args], cwd=ROOT, capture_output=True, text=True, check=False
        )
    except FileNotFoundError:
        pytest.skip("git is not on PATH")
    return found.stdout.split("\n")


@pytest.mark.guard
@pytest.mark.page
def test_every_tracked_source_file_the_gitignore_names_is_shipped_as_an_artifact():
    tracked = [name for name in _git("ls-files", "src") if name]
    if not tracked:
        pytest.skip("not a git checkout")
    ignored = [name for name in _git("check-ignore", "--no-index", *tracked) if name]
    artifacts = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["tool"][
        "hatch"
    ]["build"]["targets"]["wheel"]["artifacts"]
    left_out = [
        name
        for name in ignored
        if not any(fnmatch.fnmatch(name.replace("\\", "/"), pattern) for pattern in artifacts)
    ]
    assert left_out == []
