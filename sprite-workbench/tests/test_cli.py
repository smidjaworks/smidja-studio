"""The command: what it refuses before it ever serves."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

from conftest import runs_of_frames


def run_cli(*args: str, cwd: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-m", "sprite_workbench", *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
    )


def test_a_missing_folder_is_refused(tmp_path):
    result = run_cli(str(tmp_path / "nope"), cwd=tmp_path)
    assert result.returncode == 2
    assert "no such directory" in result.stderr


def test_a_port_out_of_range_is_refused(tmp_path):
    folder = tmp_path / "frames"
    folder.mkdir()
    runs_of_frames(folder, seeds=[1], per_run=1)

    result = run_cli(str(folder), "--port", "70000", cwd=tmp_path)
    assert result.returncode == 2
    assert "--port" in result.stderr


def test_a_stage_the_workbench_does_not_have_is_refused(tmp_path):
    folder = tmp_path / "frames"
    folder.mkdir()
    runs_of_frames(folder, seeds=[1], per_run=1)

    result = run_cli(str(folder), "--stage", "remove-background", cwd=tmp_path)
    assert result.returncode == 2
    assert "invalid choice" in result.stderr
