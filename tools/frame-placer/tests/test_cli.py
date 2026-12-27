"""place-frames: a folder cut to a box of one size, each frame at its own place."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from conftest import figure, run_cli
from PIL import Image

TOPS = [70, 40, 5, 60]


@pytest.fixture
def frames(tmp_path: Path) -> Path:
    folder = tmp_path / "jump"
    folder.mkdir()
    for index, top in enumerate(TOPS):
        figure(top).save(folder / f"jump_{index}.png")
    return folder


def boxes(folder: Path) -> list:
    return [Image.open(p).getbbox() for p in sorted(folder.glob("*.png"))]


def test_a_place_per_frame_holds_a_jump_still(frames, tmp_path):
    result = run_cli(frames, "--size", "40x30", "--at", "0,65", "0,35", "0,0", "0,55", cwd=tmp_path)

    assert result.returncode == 0, result.stderr
    assert "4 frames cut to 40x30 at 4 places" in result.stderr
    out = tmp_path / "placed" / "jump"
    assert boxes(out) == [(15, 5, 25, 25)] * 4
    manifest = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["source"] == {"dir": "../../jump", "count": 4}
    assert manifest["files"][1] == {
        "source": "jump_1.png",
        "file": "jump_1.png",
        "at": [0, 35],
        "from": [40, 100],
        "to": [40, 30],
    }


def test_a_flag_per_place_is_the_same_as_one_flag_for_them_all(frames, tmp_path):
    out = tmp_path / "out"
    places = ["--at=0,65", "--at=0,35", "--at=-2,0", "--at=0,55"]
    result = run_cli(frames, "--size", "40x30", *places, "-o", out)

    assert result.returncode == 0, result.stderr
    assert "1 box(es) reach past their frame" in result.stderr
    assert boxes(out)[2] == (17, 5, 27, 25)


def test_one_place_is_for_all(frames, tmp_path):
    out = tmp_path / "out"
    result = run_cli(frames, "--size=20x100", "--at=10,0", "-o", out)
    assert result.returncode == 0, result.stderr
    assert "4 frames cut to 20x100 at 10,0" in result.stderr
    assert boxes(out) == [(5, top, 15, top + 20) for top in TOPS]


def test_a_dry_run_and_a_folder_already_written_write_nothing_more(frames, tmp_path):
    out = tmp_path / "out"
    asked = (frames, "--size", "40x100", "--at", "0,0", "-o", out)
    dry = run_cli(*asked, "--dry-run")
    assert dry.returncode == 0 and "dry run: nothing written" in dry.stderr
    assert not out.exists()

    assert run_cli(*asked, "-q").stderr == ""
    again = run_cli(*asked)
    assert again.returncode == 2 and "--force" in again.stderr
    assert run_cli(*asked, "--force").returncode == 0


def test_force_replaces_the_frames_of_the_run_before_and_nothing_else(frames, tmp_path):
    out = tmp_path / "out"
    asked = (frames, "--size", "40x100", "--at", "0,0", "-o", out)
    assert run_cli(*asked).returncode == 0
    (out / "mine.png").write_bytes(b"mine")
    outside = tmp_path / "outside.png"
    outside.write_bytes(b"outside")
    manifest = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
    manifest["files"].append({"file": "../outside.png"})
    (out / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    (frames / "jump_2.png").unlink()
    (frames / "jump_3.png").unlink()

    dry = run_cli(*asked, "--force", "--dry-run")
    assert dry.returncode == 0
    assert "2 files of the last run would be taken out of" in dry.stderr
    assert len(list(out.glob("jump_*.png"))) == 4
    forced = run_cli(*asked, "--force")
    assert forced.returncode == 0
    assert "2 files of the last run taken out of" in forced.stderr
    assert "1 other picture is in" in forced.stderr

    assert sorted(p.name for p in out.iterdir()) == [
        "jump_0.png",
        "jump_1.png",
        "manifest.json",
        "mine.png",
    ]
    assert outside.exists()


def test_nothing_forces_the_frames_read_to_be_replaced(frames, tmp_path):
    before = {p.name: p.read_bytes() for p in frames.iterdir()}
    for more in ((), ("--force",), ("--force", "--dry-run")):
        result = run_cli(frames, "--size", "40x100", "--at", "0,0", "-o", frames, *more)
        assert result.returncode == 2
        assert "cannot be written into the folder they are read from" in result.stderr
    assert {p.name: p.read_bytes() for p in frames.iterdir()} == before


def test_another_tools_manifest_is_never_written_over(frames, tmp_path):
    out = tmp_path / "exp"
    out.mkdir()
    (out / "manifest.json").write_text('{"images": [{"file": "r.png", "seed": 7}]}')
    result = run_cli(frames, "--size", "40x100", "--at", "0,0", "-o", out, "--force")
    assert result.returncode == 2 and "is not one this command wrote" in result.stderr
    assert [p.name for p in out.iterdir()] == ["manifest.json"]
    assert "seed" in (out / "manifest.json").read_text()


def test_marks_left_behind_are_said(frames, tmp_path):
    (frames / "anchors.json").write_text("{}")
    result = run_cli(frames, "--size", "40x30", "--at", "0,0", "-o", tmp_path / "out")
    assert "anchors.json was left behind" in result.stderr


@pytest.mark.parametrize(
    "size, at, complaint",
    [
        ("40", ["0,0"], "--size takes a size like 544x575"),
        ("40x30", ["7"], "--at takes places like 0,383"),
        ("40x30", ["0,0", "0,1"], "2 places for 4 frames"),
        ("40x30", ["0,100"], "misses frame 0"),
        ("0x30", ["0,0"], "1 to 16384 pixels a side"),
    ],
)
def test_what_it_cannot_place_is_refused_and_writes_nothing(frames, tmp_path, size, at, complaint):
    out = tmp_path / "out"
    result = run_cli(frames, "--size", size, "--at", *at, "-o", out)
    assert result.returncode == 2
    assert complaint in result.stderr
    assert not out.exists()


def test_a_missing_folder_an_empty_one_and_shared_names_are_refused(frames, tmp_path):
    asked = ("--size", "4x4", "--at", "0,0", "-o", tmp_path / "out")
    missing = run_cli(tmp_path / "none", *asked)
    assert missing.returncode == 2 and "no such folder" in missing.stderr
    (tmp_path / "empty").mkdir()
    empty = run_cli(tmp_path / "empty", *asked)
    assert empty.returncode == 2 and "no images found" in empty.stderr
    figure(3).save(frames / "jump_1.webp")
    shared = run_cli(frames, *asked)
    assert shared.returncode == 2 and "jump_1.png, jump_1.webp" in shared.stderr
