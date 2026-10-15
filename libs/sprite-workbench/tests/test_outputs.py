"""Clearing an earlier save's images and manifest, and nothing else."""

from __future__ import annotations

from pathlib import Path

from PIL import Image

from sprite_workbench.outputs import clear_images


def test_the_images_and_the_manifest_go_and_everything_else_stays(tmp_path: Path):
    output = tmp_path / "picked"
    (output / "nested").mkdir(parents=True)
    for name in ("frame_1.png", "frame_2.jpg", "nested/frame_3.png"):
        Image.new("RGB", (4, 4)).save(output / name)
    (output / "manifest.json").write_text("{}")
    (output / "notes.txt").write_text("mine")

    assert clear_images(output) == 2

    left = sorted(p.relative_to(output).as_posix() for p in output.rglob("*") if p.is_file())
    assert left == ["nested/frame_3.png", "notes.txt"]


def test_a_folder_that_is_not_there_yet_is_nothing_to_clear(tmp_path: Path):
    assert clear_images(tmp_path / "missing") == 0
