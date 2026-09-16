"""The workbench: which folder each stage reads, and where it writes."""

from __future__ import annotations

from pathlib import Path

import pytest

from sprite_workbench.chain import Workbench

from conftest import runs_of_frames, scene


@pytest.fixture()
def frames(tmp_path: Path) -> Path:
    folder = tmp_path / "capture"
    folder.mkdir()
    runs_of_frames(folder, seeds=[1, 2, 3], per_run=3)
    return folder


def test_the_stages_read_the_folder_until_picks_exist(frames, tmp_path):
    workbench = Workbench(frames, output_root=tmp_path / "out")

    assert workbench.pick.folder == frames
    assert workbench.process.folder == frames
    assert workbench.pack.folder == frames
    assert workbench.animate.folder == frames

    state = workbench.state()
    assert state["stages"]["pick"]["count"] == 9
    assert state["stages"]["process"]["count"] == 9
    assert state["stages"]["pack"]["count"] == 9
    assert state["stages"]["animate"]["count"] == 9


def test_outputs_land_under_the_root_with_the_chain_names(frames, tmp_path):
    root = tmp_path / "out"
    workbench = Workbench(frames, output_root=root)

    assert workbench.pick.output == root / "picked" / "capture"
    assert workbench.process.output == root / "cutouts" / "capture"
    assert workbench.sheet_output() == root / "sheets" / "capture.png"
    assert workbench.anim_output("gif") == root / "anims" / "capture.gif"
    assert workbench.anim_output("apng") == root / "anims" / "capture.png"


def test_picks_left_by_an_earlier_run_count(frames, tmp_path):
    root = tmp_path / "out"
    picked = root / "picked" / "capture"
    picked.mkdir(parents=True)
    scene(9, size=16).save(picked / "frame_000000.png")

    workbench = Workbench(frames, output_root=root)

    assert workbench.process.folder == picked
    assert workbench.pack.folder == picked
    assert workbench.animate.folder == picked
    assert workbench.pack.count == 1
    # ... but the pick stage still opens on the source folder.
    assert workbench.pick.folder == frames


def test_cutouts_left_by_an_earlier_run_count_ahead_of_the_picks(frames, tmp_path):
    root = tmp_path / "out"
    picked = root / "picked" / "capture"
    picked.mkdir(parents=True)
    for index in range(2):
        scene(9 + index, size=16).save(picked / f"frame_{index:06d}.png")
    cutouts = root / "cutouts" / "capture"
    cutouts.mkdir(parents=True)
    scene(20, size=16).save(cutouts / "frame_000000.png")

    workbench = Workbench(frames, output_root=root)

    assert workbench.process.folder == picked
    assert workbench.pack.folder == cutouts
    assert workbench.animate.folder == cutouts
    assert workbench.pack.count == 1


def test_saving_picks_re_aims_the_later_stages(frames, tmp_path):
    workbench = Workbench(frames, output_root=tmp_path / "out")
    workbench.pick.save([0, 3, 6])

    workbench.note_saved_picks()

    assert workbench.process.folder == workbench.pick.output
    assert workbench.process.count == 3
    assert workbench.pack.folder == workbench.pick.output
    assert workbench.pack.count == 3
    assert workbench.animate.folder == workbench.pick.output
    assert workbench.state()["stages"]["pack"]["input"] == str(workbench.pick.output)


def test_saving_cutouts_re_aims_both_endings(frames, tmp_path):
    workbench = Workbench(frames, output_root=tmp_path / "out")
    workbench.pick.save([0, 3])
    workbench.note_saved_picks()
    workbench.process.save({})

    workbench.note_saved_process()

    assert workbench.pack.folder == workbench.process.output
    assert workbench.pack.count == 2
    assert workbench.animate.folder == workbench.process.output
    assert workbench.sheet_output() == tmp_path / "out" / "sheets" / "capture.png"
    assert workbench.state()["stages"]["animate"]["input"] == str(workbench.process.output)


def test_the_force_flag_reaches_every_stage(frames, tmp_path):
    workbench = Workbench(frames, output_root=tmp_path / "out", force=True)

    assert workbench.pick.force
    assert workbench.process.force
    assert workbench.pack.force
    assert workbench.animate.force


def test_an_empty_folder_is_not_an_error_just_an_empty_page(tmp_path):
    empty = tmp_path / "empty"
    empty.mkdir()

    state = Workbench(empty, output_root=tmp_path / "out").state()

    assert state["stages"]["pick"]["count"] == 0
    assert state["stages"]["animate"]["count"] == 0
