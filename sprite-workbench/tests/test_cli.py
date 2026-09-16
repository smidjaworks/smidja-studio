"""The command: what it refuses before it ever serves."""

from __future__ import annotations

import json
import subprocess
import sys
import time
import urllib.error
from pathlib import Path

import pytest

from conftest import VIDEO_FRAMES, runs_of_frames
from test_server import get, post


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


def test_a_missing_video_is_refused_like_a_missing_folder(tmp_path):
    result = run_cli(str(tmp_path / "nope.mp4"), cwd=tmp_path)
    assert result.returncode == 2
    assert "no such file" in result.stderr


def test_trim_flags_without_a_video_are_refused(tmp_path):
    folder = tmp_path / "frames"
    folder.mkdir()
    runs_of_frames(folder, seeds=[1], per_run=1)

    result = run_cli(str(folder), "--max-frames", "3", cwd=tmp_path)
    assert result.returncode == 2
    assert "--start/--end/--max-frames" in result.stderr


def test_a_video_input_is_extracted_before_the_chain_opens(video, tmp_path):
    extract_dir = tmp_path / "frames-out"
    process = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "sprite_workbench",
            str(video),
            "-o",
            str(extract_dir),
            "--no-browser",
            "--port",
            "0",
        ],
        cwd=tmp_path,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )

    url = None
    deadline = time.monotonic() + 60
    while time.monotonic() < deadline:
        line = process.stderr.readline()
        if "http://" in line:
            url = line.split("at ")[1].split()[0]
            break
        if not line:
            break
    assert url is not None

    try:
        _, _, body = get(url.split("?")[0] + "/state.json")
        state = json.loads(body)
        assert state["stages"]["pick"]["count"] == VIDEO_FRAMES
    finally:
        post(url.split("?")[0] + "/quit", {})
        try:
            process.wait(timeout=30)
        finally:
            if process.poll() is None:
                process.kill()

    assert process.returncode == 0
    assert len(list(extract_dir.glob("*.png"))) == VIDEO_FRAMES


def test_omitting_the_folder_still_serves_with_nothing_open(tmp_path):
    process = subprocess.Popen(
        [sys.executable, "-m", "sprite_workbench", "--no-browser", "--port", "0"],
        cwd=tmp_path,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )

    url = None
    deadline = time.monotonic() + 60
    while time.monotonic() < deadline:
        line = process.stderr.readline()
        if "http://" in line:
            url = line.split("at ")[1].split()[0]
            break
        if not line:
            break
    assert url is not None

    try:
        base = url.split("?")[0]
        with pytest.raises(urllib.error.HTTPError) as exc:
            get(base + "/state.json")
        assert exc.value.code == 409
    finally:
        post(url.split("?")[0] + "/quit", {})
        try:
            process.wait(timeout=30)
        finally:
            if process.poll() is None:
                process.kill()

    assert process.returncode == 0
