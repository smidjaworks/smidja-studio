"""size-frames: a survey that writes nothing, a normalise and a resize that write a folder."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from conftest import figure, run_cli
from PIL import Image

from frame_sizer import measure, resize_settings, size_folder

HEIGHTS = [64, 62, 66, 44, 63, 74]


@pytest.fixture
def frames(tmp_path: Path) -> Path:
    folder = tmp_path / "run"
    folder.mkdir()
    for index, height in enumerate(HEIGHTS):
        figure(height).save(folder / f"run_{index}.png")
    return folder


def heights(folder: Path) -> list[int]:
    return [measure(Image.open(folder / f"run_{i}.png")).height for i in range(len(HEIGHTS))]


def test_a_survey_lists_each_frames_height_and_writes_nothing(frames, tmp_path):
    result = run_cli(frames, cwd=tmp_path)

    assert result.returncode == 0, result.stderr
    lines = result.stdout.splitlines()
    assert lines[0].split() == ["frame", "height", "drift"]
    assert lines[4].split() == ["run_3.png", "44", "-31.2%", "off"]
    assert "2 of 6 frames off (4, 6)" in result.stderr
    assert "--normalise" in result.stderr
    assert not (tmp_path / "sized").exists()


def test_a_quiet_survey_keeps_its_table_and_drops_the_summary(frames, tmp_path):
    result = run_cli(frames, "-q", cwd=tmp_path)

    assert result.returncode == 0, result.stderr
    assert result.stdout.splitlines()[4].split() == ["run_3.png", "44", "-31.2%", "off"]
    assert result.stderr == ""


def test_normalise_brings_the_off_frames_to_the_median_on_one_feet_line(frames, tmp_path):
    out = tmp_path / "even"
    result = run_cli(frames, "--normalise", "-o", out)

    assert result.returncode == 0, result.stderr
    assert "2 of 6 frames rescaled to 64px tall" in result.stderr
    after = heights(out)
    assert after[3] == pytest.approx(64, abs=1) and after[5] == pytest.approx(64, abs=1)
    assert after[0] == 64
    assert {measure(Image.open(p)).foot for p in out.glob("run_*.png")} == {89}
    manifest = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["source"] == {"dir": "../run", "count": 6}
    assert manifest["files"][3]["scale"] == pytest.approx(64 / 44)
    assert manifest["files"][0]["scale"] is None


def test_keep_and_a_reference_frame_count_from_one(frames, tmp_path):
    out = tmp_path / "kept"
    result = run_cli(frames, "--normalise", "--reference", 1, "--keep", "4", "-o", out)

    assert result.returncode == 0, result.stderr
    after = heights(out)
    assert after[3] == 44  # kept: a crouch is short on purpose
    assert after[5] == pytest.approx(64, abs=1)


def test_to_a_size_resizes_the_whole_set(frames, tmp_path):
    out = tmp_path / "small"
    result = run_cli(
        frames, "--to", "32x48", "--anchor", "feet", "--resample", "nearest", "-o", out
    )

    assert result.returncode == 0, result.stderr
    assert "6 frames resized to 32x48" in result.stderr
    assert {Image.open(p).size for p in out.glob("*.png")} == {(32, 48)}


def test_a_dry_run_and_a_folder_already_written_write_nothing_more(frames, tmp_path):
    out = tmp_path / "dry"
    assert run_cli(frames, "--normalise", "-o", out, "--dry-run").returncode == 0
    assert not out.exists()

    assert run_cli(frames, "--normalise", "-o", out).returncode == 0
    again = run_cli(frames, "--normalise", "-o", out)
    assert again.returncode == 2 and "--force" in again.stderr
    assert run_cli(frames, "--normalise", "-o", out, "--force").returncode == 0


def test_force_replaces_the_frames_of_the_run_before_and_nothing_else(frames, tmp_path):
    out = tmp_path / "small"
    asked = (frames, "--to", "32", "-o", out)
    assert run_cli(*asked).returncode == 0
    (out / "mine.png").write_bytes(b"mine")
    for index in range(2, 6):
        (frames / f"run_{index}.png").unlink()

    dry = run_cli(*asked, "--force", "--dry-run")
    assert dry.returncode == 0
    assert "4 files of the last run would be taken out of" in dry.stderr
    assert len(list(out.glob("run_*.png"))) == 6
    forced = run_cli(*asked, "--force")
    assert forced.returncode == 0
    assert "4 files of the last run taken out of" in forced.stderr
    assert "1 other picture is in" in forced.stderr

    assert sorted(p.name for p in out.iterdir()) == [
        "manifest.json",
        "mine.png",
        "run_0.png",
        "run_1.png",
    ]


def test_force_deletes_only_frames_its_own_manifest_lists_in_the_folder(frames, tmp_path):
    out = tmp_path / "small"
    out.mkdir()
    outside = tmp_path / "outside.png"
    outside.write_bytes(b"outside")
    asked = (frames, "--to", "32", "-o", out, "--force")

    listed = [{"file": "../outside.png"}, {"file": outside.as_posix()}, {"file": 3}, "odd"]
    (out / "manifest.json").write_text(json.dumps({"uncut": [], "files": listed}))
    assert run_cli(*asked).returncode == 0
    assert outside.exists()


def test_nothing_forces_the_frames_read_to_be_replaced(frames, tmp_path):
    before = {p.name: p.read_bytes() for p in frames.iterdir()}
    for more in ((), ("--force",), ("--force", "--dry-run")):
        result = run_cli(frames, "--to", "32", "-o", frames, *more)
        assert result.returncode == 2
        assert "cannot be written into the folder they are read from" in result.stderr
    assert {p.name: p.read_bytes() for p in frames.iterdir()} == before


def test_another_tools_manifest_is_never_written_over(frames, tmp_path):
    out = tmp_path / "exp"
    out.mkdir()
    (out / "manifest.json").write_text('{"images": [{"file": "r.png", "seed": 7}]}')
    result = run_cli(frames, "--to", "32", "-o", out, "--force")
    assert result.returncode == 2 and "is not one this command wrote" in result.stderr
    assert [p.name for p in out.iterdir()] == ["manifest.json"]
    assert "seed" in (out / "manifest.json").read_text()


def test_a_forced_run_that_fails_has_deleted_nothing(frames, tmp_path, monkeypatch):
    out = tmp_path / "small"
    small = resize_settings({"width": 32, "height": 32})
    size_folder(frames, out, resize=small)
    for index in range(6):
        (frames / f"run_{index}.png").rename(frames / f"walk_{index}.png")
    save = Image.Image.save

    def full(image, path, *args, **kwargs):
        if Path(path).name == "walk_3.png":
            raise OSError("no space left")
        save(image, path, *args, **kwargs)

    monkeypatch.setattr(Image.Image, "save", full)
    with pytest.raises(OSError, match="no space left"):
        size_folder(frames, out, resize=small, replace=True)

    assert len(list(out.glob("run_*.png"))) == 6


@pytest.mark.parametrize(
    "args, complaint",
    [
        (["--normalise", "--to", "32"], "not allowed with"),
        (["--keep", "2"], "--keep needs --normalise or --to"),
        (["--normalise", "--fit", "pad"], "--fit and --no-trim are for --to"),
        (["--to", "32", "--grow"], "--grow is for --normalise"),
        (["--to", "big"], "--to takes a size like 64x64"),
        (["--to", "64x"], "--to takes a size like 64x64"),
        (["--anchor", "feet"], "--anchor needs --normalise or --to"),
        (["--resample", "smooth"], "--resample needs --normalise or --to"),
        (["--grow"], "--grow needs --normalise or --to"),
        (["--no-trim"], "--no-trim needs --normalise or --to"),
        (["--normalise", "--keep", "0"], "--keep counts frames from 1"),
        (["--normalise", "--anchor", "side"], "anchor must be one of"),
        (["--to", "32", "--fit", "squash"], "invalid choice"),
        (["--normalise", "--flag", "0"], "flag must be between 1 and 100"),
    ],
)
def test_bad_usage_is_refused_before_anything_is_read(frames, tmp_path, args, complaint):
    result = run_cli(frames, *args, "-o", tmp_path / "x")
    assert result.returncode == 2
    assert complaint in result.stderr


def test_frames_that_share_a_name_are_refused_naming_them(frames, tmp_path):
    figure(50).save(frames / "run_0.webp")
    result = run_cli(frames, "--normalise", "-o", tmp_path / "out")

    assert result.returncode == 2
    assert "share a name" in result.stderr
    assert "run_0.png" in result.stderr and "run_0.webp" in result.stderr
    assert not (tmp_path / "out").exists()


def test_a_missing_folder_is_refused(tmp_path):
    result = run_cli(tmp_path / "nope")
    assert result.returncode == 2
    assert "no such folder" in result.stderr


def test_uncut_frames_and_anchors_left_behind_are_said(frames, tmp_path):
    Image.new("RGBA", (96, 96), (30, 120, 40, 255)).save(frames / "run_9.png")
    (frames / "anchors.json").write_text('{"frames": {}}', encoding="utf-8")
    result = run_cli(frames, "--normalise", "-o", tmp_path / "out")

    assert result.returncode == 0, result.stderr
    assert "1 frame(s) have no transparency" in result.stderr
    assert "anchors.json was left behind" in result.stderr
    assert not (tmp_path / "out" / "anchors.json").exists()


def test_crop_character_cuts_every_frame_to_the_union_of_the_characters(frames, tmp_path):
    out = tmp_path / "cut"
    result = run_cli(frames, "--crop", "character", "--room", "0", "-o", out)

    assert result.returncode == 0, result.stderr
    # The tallest figure is 74 px, standing on row 90; every figure is 20 wide at x 38.
    assert "6 of 6 frames cropped to 20x74 at 38,16" in result.stderr
    assert {Image.open(p).size for p in out.glob("run_*.png")} == {(20, 74)}
    manifest = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["crop"]["box"] == [38, 16, 20, 74]
    assert manifest["crop"]["moves"][0] == [1.0, 1.0, -38.0, -16.0]


def test_crop_a_given_box_scaled_back_to_the_frames_size(frames, tmp_path):
    out = tmp_path / "fit"
    result = run_cli(frames, "--crop", "28,16,40,80", "--after", "fit", "-o", out)

    assert result.returncode == 0, result.stderr
    assert "cropped to 40x80 at 28,16, scaled back to 96x96" in result.stderr
    assert {Image.open(p).size for p in out.glob("run_*.png")} == {(96, 96)}


@pytest.mark.parametrize(
    ("args", "complaint"),
    [
        (["--crop", "1,2,3"], "--crop takes a box like 20,4,88,120"),
        (["--crop", "0,0,0,5"], "the box must be at least 1×1"),
        (["--crop", "90,0,20,20"], "is outside the 96×96 frame"),
        (["--crop", "1,2,3,4", "--room", "2"], "--room is for a box --crop finds"),
        (["--crop", "character", "--fit", "pad"], "--fit is not for --crop"),
        (["--after", "fit"], "--after is for --crop"),
        (["--crop", "character", "--after", "squash"], "invalid choice"),
    ],
)
def test_bad_crops_are_refused(frames, tmp_path, args, complaint):
    result = run_cli(frames, *args, "-o", tmp_path / "x")
    assert result.returncode == 2
    assert complaint in result.stderr
