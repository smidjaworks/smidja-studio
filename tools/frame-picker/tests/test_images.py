"""Finding and ordering the frames."""

from __future__ import annotations

from pathlib import Path

import pytest
from PIL import Image

from frame_picker.images import find_images, natural_key, sort_paths


def write_png(path: Path, colour: tuple[int, int, int] = (10, 20, 30)) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (8, 8), colour).save(path)
    return path


def test_natural_key_orders_frame_9_before_frame_10():
    names = ["frame_10.png", "frame_9.png", "frame_100.png"]
    assert sorted(names, key=natural_key) == [
        "frame_9.png",
        "frame_10.png",
        "frame_100.png",
    ]


def test_find_images_skips_other_files(tmp_path):
    write_png(tmp_path / "frame_1.png")
    write_png(tmp_path / "frame_2.jpg")
    (tmp_path / "notes.txt").write_text("not a frame", encoding="utf-8")

    found = find_images(tmp_path)

    assert [p.name for p in found] == ["frame_1.png", "frame_2.jpg"]


def test_find_images_is_flat_until_asked(tmp_path):
    write_png(tmp_path / "a.png")
    write_png(tmp_path / "shot_2" / "b.png")

    assert [p.name for p in find_images(tmp_path)] == ["a.png"]
    assert [p.name for p in find_images(tmp_path, recursive=True)] == ["a.png", "b.png"]


def test_find_images_rejects_a_file(tmp_path):
    frame = write_png(tmp_path / "frame_1.png")

    with pytest.raises(NotADirectoryError):
        find_images(frame)


def test_sort_paths_rejects_an_unknown_sort():
    with pytest.raises(ValueError, match="sort must be one of"):
        sort_paths([], "sideways")
