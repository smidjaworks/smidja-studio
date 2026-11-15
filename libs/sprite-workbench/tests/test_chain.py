"""The workbench: which folder each stage reads, and where it writes."""

from __future__ import annotations

from pathlib import Path

import pytest
from conftest import scene

from sprite_workbench.chain import Workbench


@pytest.fixture()
def frames(make_frames) -> Path:
    return make_frames([1, 2, 3], name="capture")


def test_the_stages_read_the_folder_until_picks_exist(frames, tmp_path):
    workbench = Workbench(frames, output_root=tmp_path / "out")

    assert workbench.pick.folder == frames
    assert workbench.edit.folder == frames
    assert workbench.pack.folder == frames
    # Animations are made on a saved sheet, and there is none yet.
    assert workbench.animate is None

    state = workbench.state()
    assert state["stages"]["pick"]["count"] == 9
    assert state["stages"]["edit"]["count"] == 9
    assert state["stages"]["pack"]["count"] == 9
    assert state["stages"]["animate"] == {
        "input": None,
        "sheet": None,
        "count": 0,
        "animations": [],
        "revision": "none",
    }
    assert state["stages"]["compose"]["count"] == 9


def test_outputs_land_under_the_root_with_the_chain_names(frames, tmp_path):
    root = tmp_path / "out"
    workbench = Workbench(frames, output_root=root)

    assert workbench.pick.output == root / "picked" / "capture"
    assert workbench.edit.output == root / "cutouts" / "capture"
    assert workbench.sheet_output() == root / "sheets" / "capture.png"
    assert workbench.anim_output("gif", "run") == root / "anims" / "capture.run.gif"
    assert workbench.anim_output("apng", "idle") == root / "anims" / "capture.idle.png"


def test_picks_left_by_an_earlier_run_count(frames, tmp_path):
    root = tmp_path / "out"
    picked = root / "picked" / "capture"
    picked.mkdir(parents=True)
    scene(9, size=16).save(picked / "frame_000000.png")

    workbench = Workbench(frames, output_root=root)

    assert workbench.edit.folder == picked
    assert workbench.pack.folder == picked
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
    for index in range(2):
        scene(20 + index, size=16).save(cutouts / f"frame_{index:06d}.png")

    workbench = Workbench(frames, output_root=root)

    assert workbench.edit.folder == picked
    assert workbench.pack.folder == cutouts
    assert workbench.pack.count == 2
    assert workbench.cutouts == "current"


def test_saving_picks_re_aims_the_later_stages(frames, tmp_path):
    workbench = Workbench(frames, output_root=tmp_path / "out")
    workbench.pick.save([0, 3, 6])

    workbench.note_saved_picks()

    assert workbench.edit.folder == workbench.pick.output
    assert workbench.edit.count == 3
    assert workbench.pack.folder == workbench.pick.output
    assert workbench.pack.count == 3
    assert workbench.state()["stages"]["pack"]["input"] == str(workbench.pick.output)
    assert workbench.state()["stages"]["compose"]["input"] == str(workbench.pick.output)


def test_saving_cutouts_re_aims_pack_and_compose(frames, tmp_path):
    workbench = Workbench(frames, output_root=tmp_path / "out")
    workbench.pick.save([0, 3])
    workbench.note_saved_picks()
    workbench.edit.save({0: {"key": {}}})

    workbench.note_saved_edit()

    assert workbench.pack.folder == workbench.edit.output
    assert workbench.pack.count == 2
    assert workbench.sheet_output() == tmp_path / "out" / "sheets" / "capture.png"
    assert workbench.state()["stages"]["compose"]["input"] == str(workbench.edit.output)


def test_animate_plays_the_saved_sheet_and_follows_a_new_one(frames, tmp_path):
    workbench = Workbench(frames, output_root=tmp_path / "out")
    workbench.pack.save({"columns": 3}, workbench.sheet_output())
    workbench.note_saved_sheet()

    assert workbench.animate.sheet == workbench.sheet_output()
    assert workbench.animate.count == 9
    revision = workbench.stage_revision("animate")
    # Storing an animation writes the atlas, not the sheet: the page is not made again for it.
    workbench.animate.store("idle", {"frames": [0, 1, 2]})
    assert workbench.stage_revision("animate") == revision
    assert [a["name"] for a in workbench.state()["stages"]["animate"]["animations"]] == ["idle"]

    workbench.pick.save([0, 1])
    workbench.note_saved_picks()
    workbench.pack.save({}, workbench.sheet_output(), force=True)
    workbench.note_saved_sheet()
    assert workbench.animate.count == 2
    assert workbench.stage_revision("animate") != revision


def test_the_sheets_animations_keep_the_order_given_parts_together(frames, tmp_path):
    workbench = Workbench(frames, output_root=tmp_path / "out")
    workbench.pack.save({"columns": 3}, workbench.sheet_output())
    workbench.note_saved_sheet()
    stage = workbench.animate
    stage.store("idle", {"frames": [0, 1, 2]})
    stage.store("jump", {"frames": [3, 4, 5, 6], "runs": [{"start": 1, "end": 2, "times": 0}]})
    stage.store_flip("idle_left", "idle")

    names = [a["name"] for a in stage.order(["idle_left", "jump", "idle"])]

    assert names == ["idle_left", "jump_start", "jump_loop", "jump_end", "idle"]
    with pytest.raises(ValueError, match="each of the sheet's animations once"):
        stage.order(["idle", "jump_start", "jump_loop", "jump_end", "idle_left"])
    with pytest.raises(ValueError):
        stage.order(["idle", "idle", "jump"])


def test_animate_cuts_a_sheet_written_since_again(frames, tmp_path):
    # The sheet's picture is written again without the workbench being told (another writer, or
    # the chain re-aimed): the animations must play the frames on disk, not the ones cut before.
    workbench = Workbench(frames, output_root=tmp_path / "out")
    workbench.pack.save({"columns": 3}, workbench.sheet_output())
    workbench.note_saved_sheet()
    old_first, _ = workbench.sheet_stage().frame_bytes(0)
    revision = workbench.stage_revision("animate")

    workbench.pick.save([6, 7])
    workbench.note_saved_picks()
    workbench.pack.save({}, workbench.sheet_output(), force=True)

    assert workbench.animate.count == 2
    assert workbench.sheet_stage().frame_bytes(0)[0] != old_first
    assert workbench.stage_revision("animate") != revision


def test_animate_is_none_once_the_sheet_is_gone(frames, tmp_path):
    workbench = Workbench(frames, output_root=tmp_path / "out")
    workbench.pack.save({"columns": 3}, workbench.sheet_output())
    workbench.note_saved_sheet()

    workbench.sheet_output().unlink()

    assert workbench.animate is None
    assert workbench.stage_revision("animate") == "none"


def test_the_force_flag_reaches_every_stage(frames, tmp_path):
    workbench = Workbench(frames, output_root=tmp_path / "out", force=True)

    assert workbench.pick.force
    assert workbench.edit.force
    assert workbench.pack.force


def test_an_empty_folder_is_not_an_error_just_an_empty_page(tmp_path):
    empty = tmp_path / "empty"
    empty.mkdir()

    state = Workbench(empty, output_root=tmp_path / "out").state()

    assert state["stages"]["pick"]["count"] == 0
    assert state["stages"]["animate"]["count"] == 0


def test_a_new_save_over_the_same_folder_moves_the_stages_revision_on(frames, tmp_path):
    workbench = Workbench(frames, output_root=tmp_path / "out")
    workbench.pick.save([0, 1])
    workbench.note_saved_picks()
    before = workbench.state()["stages"]

    workbench.pick.save([2], force=True)
    workbench.note_saved_picks()
    after = workbench.state()["stages"]

    assert after["edit"]["input"] == before["edit"]["input"]
    assert after["edit"]["revision"] != before["edit"]["revision"]
    assert after["compose"]["revision"] != before["compose"]["revision"]
    assert after["pick"]["revision"] == before["pick"]["revision"]


def _packed(workbench: Workbench) -> tuple[Path, list[str]]:
    return workbench.pack.folder, [path.name for path in workbench.pack.paths]


def test_picks_saved_again_pack_the_same_frames_after_a_restart(frames, tmp_path):
    """Cutouts of earlier picks were packed again once the workbench was built anew."""
    root = tmp_path / "out"
    workbench = Workbench(frames, output_root=root)
    workbench.pick.save([0, 3])
    workbench.note_saved_picks()
    workbench.edit.save({})
    workbench.note_saved_edit()
    assert workbench.state()["stages"]["edit"]["cutouts"] == "current"

    workbench.pick.save([0, 6, 7], force=True)
    workbench.note_saved_picks()

    assert workbench.pack.folder == workbench.pick.output
    assert workbench.pack.count == 3
    assert workbench.state()["stages"]["edit"]["cutouts"] == "behind"
    restarted = Workbench(frames, output_root=root)
    assert _packed(restarted) == _packed(workbench)
    assert restarted.state()["stages"]["edit"]["cutouts"] == "behind"


def test_cutting_out_again_brings_the_cutouts_back_and_keeps_the_hand_work(frames, tmp_path):
    root = tmp_path / "out"
    workbench = Workbench(frames, output_root=root)
    workbench.pick.save([0, 3])
    workbench.note_saved_picks()
    workbench.edit.keep_work({0: {"key": {}}, 1: {"key": {}}})
    workbench.edit.save({})
    kept = sorted(path.name for path in (workbench.edit.output / ".edit").glob("frame_*.json"))
    assert len(kept) == 2

    workbench.pick.save([0, 6], force=True)
    workbench.note_saved_picks()
    # Work on the frame no longer picked stays on disk, named as set aside; the other's is laid on.
    found = workbench.edit.work()
    assert list(found["frames"]) == [0] and len(found["set_aside"]) == 1
    assert found["behind"] is True

    workbench.edit.save({}, force=True)
    workbench.note_saved_edit()

    assert workbench.pack.folder == workbench.edit.output
    assert [path.stem for path in workbench.pack.paths] == [p.stem for p in workbench.edit.paths]
    assert workbench.state()["stages"]["edit"]["cutouts"] == "current"
    assert _packed(Workbench(frames, output_root=root)) == _packed(workbench)
    still = sorted(path.name for path in (workbench.edit.output / ".edit").glob("frame_*.json"))
    assert still == kept

    # The earlier picks picked again: their work fits again.
    workbench.pick.save([0, 3], force=True)
    workbench.note_saved_picks()
    assert sorted(workbench.edit.work()["frames"]) == [0, 1]


def test_the_same_picks_saved_again_leave_the_cutouts_current(frames, tmp_path):
    root = tmp_path / "out"
    workbench = Workbench(frames, output_root=root)
    workbench.pick.save([0, 3])
    workbench.note_saved_picks()
    workbench.edit.save({})
    workbench.note_saved_edit()

    workbench.pick.save([0, 3], force=True)
    workbench.note_saved_picks()

    assert workbench.pack.folder == workbench.edit.output
    assert _packed(Workbench(frames, output_root=root)) == _packed(workbench)


def test_kept_work_without_cutouts_does_not_aim_pack_at_an_empty_folder(frames, tmp_path):
    root = tmp_path / "out"
    workbench = Workbench(frames, output_root=root)
    workbench.edit.keep_work({0: {"key": {}}})

    restarted = Workbench(frames, output_root=root)

    assert restarted.pack.folder == frames
    assert restarted.pack.count == 9
    assert restarted.state()["stages"]["edit"]["cutouts"] == "none"


def test_cutouts_of_other_frames_than_the_picks_are_behind(frames, tmp_path):
    """Cutouts left by an earlier version keep no note of their frames: their names say."""
    root = tmp_path / "out"
    picked = root / "picked" / "capture"
    picked.mkdir(parents=True)
    for index in range(2):
        scene(9 + index, size=16).save(picked / f"frame_{index:06d}.png")
    cutouts = root / "cutouts" / "capture"
    cutouts.mkdir(parents=True)
    scene(20, size=16).save(cutouts / "frame_000000.png")

    workbench = Workbench(frames, output_root=root)

    assert workbench.pack.folder == picked
    assert workbench.state()["stages"]["edit"]["cutouts"] == "behind"
