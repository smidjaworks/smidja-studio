"""sequence-frames: a folder's frames copied in the order they play."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
from conftest import run_cli

from frame_sequencer import sequence_folder


@pytest.fixture
def frames(tmp_path: Path) -> Path:
    """Twelve frames named without leading zeros, so only a natural sort counts them right. The
    tool never opens one, so what is in them only has to differ."""
    folder = tmp_path / "walk"
    folder.mkdir()
    for index in range(12):
        (folder / f"frame_{index}.png").write_bytes(f"frame {index}".encode())
    (folder / "notes.txt").write_text("not a frame")
    return folder


def read(folder: Path) -> list[str]:
    return [p.read_text() for p in sorted(folder.glob("*.png"))]


def test_the_frames_come_in_the_order_written_one_of_them_twice(frames, tmp_path):
    out = tmp_path / "hurt"
    result = run_cli(frames, "--frames", "8,10,2,10", "-o", out)

    assert result.returncode == 0, result.stderr
    assert "4 frames of 12, 3 different ones: 8, 10, 2, 10" in result.stderr
    assert read(out) == ["frame 8", "frame 10", "frame 2", "frame 10"]
    assert sorted(p.name for p in out.glob("*.png")) == [
        "000_frame_8.png",
        "001_frame_10.png",
        "002_frame_2.png",
        "003_frame_10.png",
    ]
    manifest = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["source"] == {"folder": "../walk", "frames_found": 12}
    assert manifest["order"] == [8, 10, 2, 10]
    assert manifest["frames"][3] == {
        "place": 3,
        "index": 10,
        "source": "frame_10.png",
        "file": "003_frame_10.png",
    }


def test_a_range_backwards_plays_backwards(frames, tmp_path):
    result = run_cli(frames, "--frames", "11-3/4", cwd=tmp_path)

    assert result.returncode == 0, result.stderr
    assert read(tmp_path / "sequenced" / "walk") == ["frame 11", "frame 7", "frame 3"]


def test_the_folder_read_is_left_as_it_was(frames, tmp_path):
    before = {p.name: p.read_bytes() for p in frames.iterdir()}
    assert run_cli(frames, "--frames", "3,1", "-o", tmp_path / "out").returncode == 0
    assert {p.name: p.read_bytes() for p in frames.iterdir()} == before


def test_a_shorter_run_over_a_longer_one_leaves_none_of_its_frames(frames, tmp_path):
    out = tmp_path / "out"
    assert run_cli(frames, "--frames", "0-5", "-o", out).returncode == 0
    (out / "mine.png").write_text("kept by hand")

    again = run_cli(frames, "--frames", "7,8", "-o", out)
    assert again.returncode == 2 and "--force" in again.stderr
    dry = run_cli(frames, "--frames", "7,8", "-o", out, "--force", "--dry-run")
    assert "6 files of the last run would be taken out of" in dry.stderr
    forced = run_cli(frames, "--frames", "7,8", "-o", out, "--force")
    assert forced.returncode == 0
    assert "6 files of the last run taken out of" in forced.stderr
    assert "1 other picture is in" in forced.stderr
    assert read(out) == ["frame 7", "frame 8", "kept by hand"]


def test_only_plain_names_of_its_own_manifest_are_cleared(frames, tmp_path):
    out = tmp_path / "out"
    out.mkdir()
    outside = tmp_path / "outside.png"
    outside.write_text("not ours")
    rows = [{"file": "../outside.png"}, {"file": 3}, "odd", {"file": "gone.png"}]
    (out / "manifest.json").write_text(json.dumps({"order": [0], "frames": rows}))
    assert run_cli(frames, "--frames", "0", "-o", out, "--force").returncode == 0
    assert outside.exists()

    # Another tool's manifest has no order: neither it nor its files are this tool's to touch.
    (out / "picked.png").write_text("picked")
    told = json.dumps({"frames": [{"file": "picked.png"}]})
    (out / "manifest.json").write_text(told)
    other = run_cli(frames, "--frames", "1", "-o", out, "--force")
    assert other.returncode == 2 and "is not one this command wrote" in other.stderr
    assert (out / "manifest.json").read_text() == told
    assert (out / "picked.png").exists() and not (out / "000_frame_1.png").exists()


def test_a_run_that_fails_has_deleted_nothing(frames, tmp_path, monkeypatch):
    out = tmp_path / "out"
    sequence_folder(frames, out, [0, 1, 2])
    copy = shutil.copy2

    def full(source, target):
        if Path(target).name.startswith("001_"):
            raise OSError("no space left")
        return copy(source, target)

    monkeypatch.setattr(shutil, "copy2", full)
    with pytest.raises(OSError, match="no space left"):
        sequence_folder(frames, out, [7, 8])

    assert {"000_frame_0.png", "001_frame_1.png", "002_frame_2.png"} <= {
        p.name for p in out.iterdir()
    }


def test_a_dry_run_writes_nothing_and_quiet_says_nothing(frames, tmp_path):
    out = tmp_path / "out"
    dry = run_cli(frames, "--frames", "0-2", "-o", out, "--dry-run")
    assert dry.returncode == 0 and "dry run: nothing written" in dry.stderr
    assert not out.exists()

    quiet = run_cli(frames, "--frames", "0-2", "-o", out, "-q")
    assert (quiet.returncode, quiet.stdout, quiet.stderr) == (0, "", "")


def test_marks_left_behind_are_said(frames, tmp_path):
    (frames / "anchors.json").write_text("{}")
    result = run_cli(frames, "--frames", "0", "-o", tmp_path / "out")
    assert "anchors.json was left behind" in result.stderr


@pytest.mark.parametrize(
    "order, complaint",
    [
        ("12", "no frame 12: there are 12, counted from 0"),
        ("3-", "'3-' is not a frame or a range of them"),
        ("", "name the frames"),
    ],
)
def test_an_order_it_cannot_play_is_refused_and_writes_nothing(frames, tmp_path, order, complaint):
    out = tmp_path / "out"
    result = run_cli(frames, f"--frames={order}", "-o", out)
    assert result.returncode == 2
    assert complaint in result.stderr
    assert not out.exists()


def test_a_folder_that_is_not_there_is_empty_or_is_the_output_is_refused(frames, tmp_path):
    missing = run_cli(tmp_path / "none", "--frames", "0")
    assert missing.returncode == 2 and "no such folder" in missing.stderr
    (tmp_path / "empty").mkdir()
    empty = run_cli(tmp_path / "empty", "--frames", "0", "-o", tmp_path / "out")
    assert empty.returncode == 2 and "no images found" in empty.stderr
    for more in ((), ("--force",)):
        same = run_cli(frames, "--frames", "0", "-o", frames, *more)
        assert same.returncode == 2 and "cannot be written into the folder" in same.stderr
