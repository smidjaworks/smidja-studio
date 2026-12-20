"""Dropping an earlier save's images once the new save has written, and nothing else."""

from __future__ import annotations

from pathlib import Path

import pytest
from PIL import Image

from sprite_workbench import outputs
from sprite_workbench.outputs import drop_stale, images_in


def test_only_the_earlier_images_the_new_save_did_not_write_go(tmp_path: Path):
    output = tmp_path / "picked"
    (output / "nested").mkdir(parents=True)
    for name in ("frame_1.png", "frame_2.png", "nested/frame_3.png"):
        Image.new("RGB", (4, 4)).save(output / name)
    (output / "notes.txt").write_text("mine")

    earlier = images_in(output)
    assert drop_stale(earlier, ["frame_1.png"]) == 1

    left = sorted(p.relative_to(output).as_posix() for p in output.rglob("*") if p.is_file())
    assert left == ["frame_1.png", "nested/frame_3.png", "notes.txt"]


def _saved(output: Path, *names: str) -> list[Path]:
    output.mkdir(parents=True, exist_ok=True)
    for name in names:
        Image.new("RGB", (4, 4)).save(output / name)
    return images_in(output)


def test_where_case_is_told_apart_a_name_in_another_case_is_another_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setattr(outputs, "ignores_case", lambda folder: False)
    earlier = _saved(tmp_path / "picked", "frame_1.png", "frame_2.png")

    assert drop_stale(earlier, ["Frame_1.png", "frame_2.png"]) == 1

    assert not (tmp_path / "picked" / "frame_1.png").exists()


def test_where_case_is_not_told_apart_a_name_in_another_case_is_the_file_written(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    # Windows keeps a file's old name when it is written over as Frame_1.png.
    monkeypatch.setattr(outputs, "ignores_case", lambda folder: True)
    earlier = _saved(tmp_path / "picked", "frame_1.png", "frame_2.png")

    assert drop_stale(earlier, ["Frame_1.png"]) == 1

    assert (tmp_path / "picked" / "frame_1.png").is_file()


def test_the_folder_is_asked_whether_it_tells_case_apart(tmp_path: Path):
    folder = tmp_path / "Picked"
    folder.mkdir()
    twin = tmp_path / "pICKED"
    assert outputs.ignores_case(folder) == twin.exists()


def test_a_folder_that_is_not_there_yet_has_nothing_to_drop(tmp_path: Path):
    assert images_in(tmp_path / "missing") == []
    assert drop_stale([], ["a.png"]) == 0
