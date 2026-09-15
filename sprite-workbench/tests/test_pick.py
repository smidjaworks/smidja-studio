"""The pick stage: frame-picker's session, aimed at a workbench output."""

from __future__ import annotations

from pathlib import Path

import pytest

from sprite_workbench.pick import PickStage

from conftest import runs_of_frames


@pytest.fixture()
def frames(tmp_path: Path) -> Path:
    """Two distinct shots, three near-identical frames each."""
    folder = tmp_path / "frames"
    folder.mkdir()
    runs_of_frames(folder, seeds=[1, 2], per_run=3)
    return folder


def test_the_stage_measures_the_whole_folder(frames, tmp_path):
    stage = PickStage(frames, output=tmp_path / "picked")
    assert stage.count == 6
    assert stage.session.payload()["count"] == 6


def test_save_writes_what_pick_frames_ui_would(frames, tmp_path):
    stage = PickStage(frames, output=tmp_path / "picked")

    manifest = stage.save([0, 5])

    assert manifest["frames_picked"] == 2
    assert manifest["settings"]["mode"] == "manual"
    assert sorted(p.name for p in (tmp_path / "picked").iterdir()) == [
        "frame_000000.png",
        "frame_000005.png",
        "manifest.json",
    ]


def test_a_second_save_is_refused_until_the_stage_is_forced(frames, tmp_path):
    stage = PickStage(frames, output=tmp_path / "picked")
    stage.save([0])

    with pytest.raises(FileExistsError):
        stage.save([1])

    PickStage(frames, output=tmp_path / "picked", force=True).save([1])
    written = sorted(p.name for p in (tmp_path / "picked").glob("frame_*"))
    assert written == ["frame_000000.png", "frame_000001.png"]
