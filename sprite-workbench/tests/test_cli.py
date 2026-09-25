"""The command: what it refuses before it ever serves, and which of its
flags the settings stand in for."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
import urllib.error
from pathlib import Path

import pytest

from conftest import VIDEO_FRAMES, runs_of_frames
from test_server import get, post


def run_cli(*args: str, cwd: Path, env: dict | None = None) -> subprocess.CompletedProcess:
    # The workbench home moves into the test's own world, so a run can
    # never read -- let alone migrate -- the user's real settings.
    if env is None:
        env = dict(os.environ)
    env.setdefault("SPRITE_WORKBENCH_HOME", str(cwd / "wb-home"))
    return subprocess.run(
        [sys.executable, "-m", "sprite_workbench", *args],
        cwd=cwd,
        env=env,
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
        env={**os.environ, "SPRITE_WORKBENCH_HOME": str(tmp_path / "wb-home")},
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
        env={**os.environ, "SPRITE_WORKBENCH_HOME": str(tmp_path / "wb-home")},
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


# ---- the settings a flag stands in for ---------------------------------------


def serve_until_ready(args: list[str], cwd: Path, env: dict | None = None):
    """Start the command, wait for its serving line, and hand back the URL
    and process. The caller quits and reaps it."""
    process = subprocess.Popen(
        [sys.executable, "-m", "sprite_workbench", *args],
        cwd=cwd,
        env=env,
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
    return process, url


def write_settings(home: Path, settings: dict) -> None:
    home.mkdir(parents=True, exist_ok=True)
    (home / "settings.json").write_text(json.dumps(settings), encoding="utf-8")


def reap(process, url: str) -> None:
    post(url.split("?")[0] + "/quit", {})
    try:
        process.wait(timeout=30)
    finally:
        if process.poll() is None:
            process.kill()


def test_the_default_output_root_setting_decides_where_writing_lands(tmp_path):
    home = tmp_path / "wb"
    write_settings(home, {"default_output_root": "elsewhere"})
    folder = tmp_path / "frames"
    folder.mkdir()
    runs_of_frames(folder, seeds=[1], per_run=1)
    env = {**os.environ, "SPRITE_WORKBENCH_HOME": str(home)}

    process, url = serve_until_ready(
        [str(folder), "--no-browser", "--port", "0"], cwd=tmp_path, env=env
    )
    try:
        base = url.split("?")[0]
        status, payload = post(base + "/pick/save", {"indices": [0]})
        assert status == 200
    finally:
        reap(process, url)

    assert process.returncode == 0
    assert (tmp_path / "elsewhere" / "picked" / folder.name).is_dir()


def test_a_given_o_beats_the_default_output_root_setting(tmp_path):
    home = tmp_path / "wb"
    write_settings(home, {"default_output_root": "elsewhere"})
    folder = tmp_path / "frames"
    folder.mkdir()
    runs_of_frames(folder, seeds=[1], per_run=1)
    env = {**os.environ, "SPRITE_WORKBENCH_HOME": str(home)}
    chosen = tmp_path / "chosen"

    process, url = serve_until_ready(
        [str(folder), "-o", str(chosen), "--no-browser", "--port", "0"],
        cwd=tmp_path,
        env=env,
    )
    try:
        base = url.split("?")[0]
        status, _ = post(base + "/pick/save", {"indices": [0]})
        assert status == 200
    finally:
        reap(process, url)

    assert process.returncode == 0
    assert (chosen / "picked" / folder.name).is_dir()
    assert not (tmp_path / "elsewhere").exists()


def test_a_missing_settings_file_falls_back_to_the_built_in_default(tmp_path):
    env = {**os.environ, "SPRITE_WORKBENCH_HOME": str(tmp_path / "wb")}
    folder = tmp_path / "frames"
    folder.mkdir()
    runs_of_frames(folder, seeds=[1], per_run=1)

    process, url = serve_until_ready(
        [str(folder), "--no-browser", "--port", "0"], cwd=tmp_path, env=env
    )
    try:
        base = url.split("?")[0]
        status, _ = post(base + "/pick/save", {"indices": [0]})
        assert status == 200
    finally:
        reap(process, url)

    assert process.returncode == 0
    assert (tmp_path / "out" / "picked" / folder.name).is_dir()
