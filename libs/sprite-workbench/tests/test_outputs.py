"""Dropping an earlier save's images once the new save has written, and nothing else."""

from __future__ import annotations

from pathlib import Path

from PIL import Image

from sprite_workbench.outputs import drop_stale, images_in


def test_only_the_earlier_images_the_new_save_did_not_write_go(tmp_path: Path):
    output = tmp_path / "picked"
    (output / "nested").mkdir(parents=True)
    for name in ("frame_1.png", "frame_2.png", "nested/frame_3.png"):
        Image.new("RGB", (4, 4)).save(output / name)
    (output / "notes.txt").write_text("mine")

    earlier = images_in(output)
    assert drop_stale(earlier, ["Frame_1.PNG"]) == 1  # compared without case

    left = sorted(p.relative_to(output).as_posix() for p in output.rglob("*") if p.is_file())
    assert left == ["frame_1.png", "nested/frame_3.png", "notes.txt"]


def test_a_folder_that_is_not_there_yet_has_nothing_to_drop(tmp_path: Path):
    assert images_in(tmp_path / "missing") == []
    assert drop_stale([], ["a.png"]) == 0
