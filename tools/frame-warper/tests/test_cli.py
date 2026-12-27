"""warp-frames: a folder of flat drawings laid in a room."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from conftest import quarters, run_cli
from PIL import Image


@pytest.fixture
def drawings(tmp_path: Path) -> Path:
    folder = tmp_path / "rugs"
    folder.mkdir()
    quarters().save(folder / "red.png")
    quarters(120, 80).save(folder / "blue.webp", lossless=True)
    return folder


def test_a_folder_is_laid_on_the_floor(drawings, tmp_path):
    result = run_cli(drawings, "--floor", "1.5x1", "--tile", "120x60", cwd=tmp_path)

    assert result.returncode == 0, result.stderr
    assert "2 pictures laid on the floor over 1.5x1 tiles: 150x75" in result.stderr
    out = tmp_path / "warped" / "rugs"
    assert {Image.open(path).size for path in out.glob("*.png")} == {(150, 75)}
    manifest = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["source"] == {"dir": "../../rugs", "count": 2}
    assert manifest["warp"]["way"] == "floor" and len(manifest["warp"]["moves"][0]) == 9
    assert manifest["files"][1] == {
        "source": "red.png",
        "file": "red.png",
        "corners": [[60, 0], [150, 45], [90, 75], [0, 30]],
        "from": [80, 80],
        "to": [150, 75],
    }


def test_on_a_wall_each_drawing_keeps_its_own_shape(drawings, tmp_path):
    out = tmp_path / "out"
    said = run_cli(drawings, "--wall", "left", "--wide", 1, "--tile", "120x60", "-o", out).stderr
    assert "2 pictures hung on the left wall, 1 tiles wide: 2 sizes" in said
    assert Image.open(out / "red.png").size == (60, 103)
    assert Image.open(out / "blue.png").size == (60, 79)


def test_four_corners_and_the_way_back(drawings, tmp_path):
    out, flat = tmp_path / "out", tmp_path / "flat"
    corners = ("--corners=-10,20", "--corners", "90,0", "100,90", "0,80")
    done = run_cli(drawings, *corners, "-o", out)
    assert done.returncode == 0, done.stderr
    assert "pulled to four corners, from -10,0 on: 110x90" in done.stderr
    back = ("--from", "0,20", "100,0", "110,90", "10,80", "--to", "80x80")
    done = run_cli(out, *back, "-o", flat)
    assert "made flat: 80x80" in done.stderr
    assert Image.open(flat / "red.png").getpixel((20, 20)) == quarters().getpixel((20, 20))


def test_a_dry_run_writes_nothing_and_marks_are_left_behind(drawings, tmp_path):
    (drawings / "anchors.json").write_text("{}", encoding="utf-8")
    args = (drawings, "--floor", "1x1", "--tile", "64x32", "-o", tmp_path / "out")
    result = run_cli(*args, "--dry-run")
    assert "anchors.json was left behind" in result.stderr
    assert "dry run: nothing written" in result.stderr and not (tmp_path / "out").exists()


def test_a_folder_with_files_in_it_is_written_only_when_forced(drawings, tmp_path):
    args = (drawings, "--floor", "1x1", "--tile", "64x32", "-o", tmp_path / "out")
    assert run_cli(*args).returncode == 0
    again = run_cli(*args)
    assert again.returncode == 2 and "is not empty; pass --force" in again.stderr
    quiet = run_cli(*args, "--force", "-q")
    assert (quiet.returncode, quiet.stderr) == (0, "")


def test_force_replaces_the_pictures_of_the_run_before_and_nothing_else(drawings, tmp_path):
    out = tmp_path / "out"
    args = (drawings, "--floor", "1x1", "--tile", "64x32", "-o", out)
    assert run_cli(*args).returncode == 0
    (out / "mine.png").write_bytes(b"mine")
    outside = tmp_path / "outside.png"
    outside.write_bytes(b"outside")
    manifest = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
    manifest["files"].append({"file": "../outside.png"})
    (out / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    (drawings / "blue.webp").unlink()

    dry = run_cli(*args, "--force", "--dry-run")
    assert dry.returncode == 0
    assert "1 file of the last run would be taken out of" in dry.stderr
    assert (out / "blue.png").exists()
    forced = run_cli(*args, "--force")
    assert forced.returncode == 0
    assert "1 file of the last run taken out of" in forced.stderr
    assert "1 other picture is in" in forced.stderr

    assert sorted(p.name for p in out.iterdir()) == ["manifest.json", "mine.png", "red.png"]
    assert outside.exists()


def test_nothing_forces_the_pictures_read_to_be_replaced(drawings, tmp_path):
    before = {p.name: p.read_bytes() for p in drawings.iterdir()}
    for more in ((), ("--force",), ("--force", "--dry-run")):
        result = run_cli(drawings, "--floor", "1x1", "--tile", "64x32", "-o", drawings, *more)
        assert result.returncode == 2
        assert "cannot be written into the folder they are read from" in result.stderr
    assert {p.name: p.read_bytes() for p in drawings.iterdir()} == before


def test_another_tools_manifest_is_never_written_over(drawings, tmp_path):
    out = tmp_path / "exp"
    out.mkdir()
    (out / "manifest.json").write_text('{"images": [{"file": "r.png", "seed": 7}]}')
    result = run_cli(drawings, "--floor", "1x1", "--tile", "64x32", "-o", out, "--force")
    assert result.returncode == 2 and "is not one this command wrote" in result.stderr
    assert [p.name for p in out.iterdir()] == ["manifest.json"]
    assert "seed" in (out / "manifest.json").read_text()


@pytest.mark.parametrize(
    "args, said",
    [
        (("--floor", "3"), "--floor takes a size like 120x60, not '3'"),
        (("--floor", "3x3"), "say how large one tile of the floor is"),
        (("--wall", "left", "--tile", "120x60"), "say how many tiles wide it hangs"),
        (("--corners", "0,0", "9,0", "9,9"), "--corners takes four corners, not 3"),
        (("--corners", "0,0", "9,0", "9,9", "0;9"), "--corners takes corners like 0,20"),
        (("--corners", "0,0", "9,9", "9,0", "0,9"), "the corners go round clockwise"),
        (("--to", "9x9"), "say which four corners of the picture are made flat"),
        (("--floor", "99x99", "--tile", "120x60"), "a side is 1 to 4096 pixels"),
        ((), "one of the arguments --floor --wall --corners --to is required"),
        (("--floor", "1x1", "--to", "9x9"), "not allowed with argument"),
    ],
)
def test_what_it_cannot_do_is_refused_and_nothing_is_written(drawings, tmp_path, args, said):
    result = run_cli(drawings, *args, "-o", tmp_path / "out")
    assert result.returncode == 2 and said in result.stderr
    assert not (tmp_path / "out").exists()


def test_a_folder_that_is_not_there_or_has_no_pictures(tmp_path):
    missing = run_cli(tmp_path / "none", "--floor", "1x1", "--tile", "64x32")
    assert missing.returncode == 2 and "no such folder" in missing.stderr
    empty = run_cli(tmp_path, "--floor", "1x1", "--tile", "64x32")
    assert empty.returncode == 2 and "no images found" in empty.stderr
