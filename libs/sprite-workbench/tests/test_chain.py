"""The workbench: which folder each stage reads, and where it writes."""

from __future__ import annotations

import os
import shutil
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier

import pytest
from conftest import scene
from PIL import Image

from sprite_workbench import SaveFlow
from sprite_workbench import work as kept_work
from sprite_workbench.chain import Workbench
from sprite_workbench.refusals import Missing
from sprite_workbench.versions import Versions


@pytest.fixture()
def frames(make_frames) -> Path:
    return make_frames([1, 2, 3], name="capture")


def test_the_stages_read_the_set_until_it_has_a_second_version(frames, tmp_path):
    workbench = Workbench(frames, output_root=tmp_path / "out")

    assert workbench.pick.folder == frames
    assert workbench.edit.folder == frames
    assert workbench.pack.folder == frames
    # Animations are made on a saved sheet, and there is none yet.
    assert workbench.animate is None

    state = workbench.state()
    assert state["versions"]["current"] == 1
    assert [v["n"] for v in state["versions"]["versions"]] == [1]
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

    assert workbench.pick.output == root / "versions" / "capture" / ".pick"
    assert workbench.edit.output == root / "cutouts" / "capture"
    assert workbench.sheet_output() == root / "sheets" / "capture.png"
    assert workbench.anim_output("gif", "run") == root / "anims" / "capture.run.gif"
    assert workbench.anim_output("apng", "idle") == root / "anims" / "capture.idle.png"


def test_a_sheet_of_its_own_name_is_packed_under_that_name(frames, tmp_path):
    root = tmp_path / "out"
    workbench = Workbench(frames, output_root=root, sheet="hero")

    assert workbench.sheet_output() == root / "sheets" / "hero.png"
    assert workbench.anim_output("gif", "run") == root / "anims" / "hero.run.gif"
    assert workbench.state()["sheet"] == "hero"


def test_a_workbench_moves_to_another_sheet_and_back(frames, tmp_path):
    root = tmp_path / "out"
    workbench = Workbench(frames, output_root=root)
    workbench.pack.save({"columns": 3}, workbench.sheet_output())

    workbench.use_sheet("hero")

    assert workbench.sheet_output() == root / "sheets" / "hero.png"
    assert workbench.animate is None
    workbench.use_sheet(None)
    assert workbench.animate is not None and workbench.animate.count == 9


def test_picks_left_by_an_earlier_run_are_the_second_version(frames, tmp_path):
    root = tmp_path / "out"
    picked = root / "picked" / "capture"
    picked.mkdir(parents=True)
    scene(9, size=16).save(picked / "frame_000000.png")

    workbench = Workbench(frames, output_root=root)

    assert workbench.versions.current == 2
    assert workbench.edit.folder == root / "versions" / "capture" / "2"
    assert workbench.pack.folder == root / "versions" / "capture" / "2"
    assert workbench.pack.count == 1
    assert workbench.versions.get(2).what == "picked 1"


def test_current_cutouts_left_by_an_earlier_run_are_the_third_version(frames, tmp_path):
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

    versions = root / "versions" / "capture"
    assert workbench.versions.current == 3
    assert workbench.edit.folder == versions / "2"
    assert workbench.pack.folder == versions / "3"
    assert workbench.pack.count == 2
    assert workbench.versions.get(3).base == 2


def test_cutouts_of_other_frames_than_the_picks_are_not_a_version(frames, tmp_path):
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

    assert workbench.versions.current == 2
    assert workbench.pack.count == 2


def test_saved_picks_are_the_next_version_every_stage_reads(frames, tmp_path):
    workbench = Workbench(frames, output_root=tmp_path / "out")
    workbench.pick.save([0, 3, 6])

    version = workbench.note_saved_picks(3)

    folder = tmp_path / "out" / "versions" / "capture" / "2"
    assert version.n == 2 and version.by == "pick" and version.what == "picked 3 of 9"
    assert workbench.edit.folder == folder
    assert workbench.edit.count == 3
    assert workbench.pack.folder == folder
    # Pick goes on choosing from every frame the pick was made from, not only the ones kept.
    assert workbench.pick.folder == frames
    assert workbench.state()["stages"]["pack"]["input"] == str(folder)
    assert workbench.state()["stages"]["compose"]["input"] == str(folder)
    # The set's own frames are untouched: they are the first version.
    assert len(list(frames.glob("*.png"))) == 9


def test_an_edit_save_is_the_next_version_and_edit_keeps_its_frames(frames, tmp_path):
    workbench = Workbench(frames, output_root=tmp_path / "out")
    workbench.pick.save([0, 3])
    workbench.note_saved_picks()
    summary = workbench.edit.save({0: {"key": {}}})

    version = workbench.note_saved_edit(summary)

    versions = tmp_path / "out" / "versions" / "capture"
    assert version.n == 3 and version.by == "edit" and version.base == 2
    assert version.what == "cut out"
    assert workbench.pack.folder == versions / "3"
    assert workbench.pack.count == 2
    # Edit lays its work on the frames it started from, not on its own cutouts.
    assert workbench.edit.folder == versions / "2"
    assert workbench.sheet_output() == tmp_path / "out" / "sheets" / "capture.png"


def test_a_version_keeps_its_frames_when_edit_saves_again(frames, tmp_path):
    workbench = Workbench(frames, output_root=tmp_path / "out")
    first = workbench.note_saved_edit(workbench.edit.save({0: {"key": {}}}))
    kept = (workbench.versions.folder_of(first.n) / "frame_000000.png").read_bytes()

    workbench.note_saved_edit(workbench.edit.save({}, force=True))

    assert (workbench.versions.folder_of(first.n) / "frame_000000.png").read_bytes() == kept


def test_going_back_switches_the_current_and_keeps_the_ones_after(frames, tmp_path):
    workbench = Workbench(frames, output_root=tmp_path / "out")
    workbench.pick.save([0, 3])
    workbench.note_saved_picks()
    workbench.note_saved_edit(workbench.edit.save({}))
    versions = tmp_path / "out" / "versions" / "capture"

    workbench.make_current(2)

    assert workbench.versions.current == 2
    assert workbench.pack.folder == versions / "2" and workbench.pack.count == 2
    assert [v.n for v in workbench.versions.all()] == [3, 2, 1]
    # Back to a pick: edit works on it.
    assert workbench.versions.edit_base == 2 and workbench.edit.folder == versions / "2"

    workbench.make_current(3)
    # Back to an edit: edit works on what that edit was made on.
    assert workbench.versions.current == 3 and workbench.versions.edit_base == 2
    assert [v.n for v in workbench.versions.all()] == [3, 2, 1]


def test_switching_back_and_forth_makes_no_version_and_a_save_is_the_newest_plus_one(
    frames, tmp_path
):
    workbench = Workbench(frames, output_root=tmp_path / "out")
    workbench.pick.save([0, 3])
    workbench.note_saved_picks()
    workbench.note_saved_edit(workbench.edit.save({}))
    versions = tmp_path / "out" / "versions" / "capture"

    for n in (3, 2, 3, 2):
        workbench.make_current(n)

    assert [v.n for v in workbench.versions.all()] == [3, 2, 1]
    assert sorted(p.name for p in versions.iterdir() if p.is_dir()) == ["2", "3"]
    made = workbench.note_saved_edit(workbench.edit.save({0: {"key": {}}}, force=True))
    assert made.n == 4 and made.by == "edit" and made.base == 2
    assert workbench.versions.current == 4
    assert [v.n for v in workbench.versions.all()] == [4, 3, 2, 1]


def _files(folder: Path) -> dict[str, bytes]:
    return {path.name: path.read_bytes() for path in sorted(folder.iterdir()) if path.is_file()}


def _pixels(folder: Path) -> dict[str, bytes]:
    return {path.name: Image.open(path).tobytes() for path in sorted(folder.glob("*.png"))}


KEY = {"source": {"op": "remove-background", "knobs": {"method": "pixel"}}, "layers": []}


def test_every_edit_save_is_a_new_copy_and_an_older_one_is_edited_as_it_was_saved(frames, tmp_path):
    # Reported 2026-11-23: v2, v3, v4 saved from edit, and the older ones turned into the newest.
    # Each is a copy of its own on disk, and switched back to, edit holds what that one was made
    # of: its hand work, not the newest save's, so saving it again is that version again.
    workbench = Workbench(frames, output_root=tmp_path / "out")
    made = [workbench.note_saved_edit(workbench.edit.save({0: KEY}))]
    made.append(workbench.note_saved_edit(workbench.edit.save({1: KEY}, force=True)))
    made.append(workbench.note_saved_edit(workbench.edit.save({2: KEY}, force=True)))
    folders = [workbench.versions.folder_of(v.n) for v in made]
    as_saved = [_files(folder) for folder in folders]
    assert [v.n for v in made] == [2, 3, 4]
    assert len({str(_pixels(folder)) for folder in folders}) == 3

    for version, folder in zip(made, folders, strict=True):
        workbench.make_current(version.n)
        assert sorted(workbench.edit.work()["frames"]) == list(range(version.n - 1))
        again = workbench.note_saved_edit(workbench.edit.save(None, force=True))
        assert _pixels(workbench.versions.folder_of(again.n)) == _pixels(folder)

    # Nothing written since changed a version made before it.
    assert [_files(folder) for folder in folders] == as_saved


def test_a_switch_sets_unsaved_hand_work_aside_and_a_version_without_its_work_is_edited_itself(
    frames, tmp_path
):
    workbench = Workbench(frames, output_root=tmp_path / "out")
    workbench.note_saved_edit(workbench.edit.save({0: KEY}))
    workbench.note_saved_edit(workbench.edit.save({1: KEY}, force=True))
    workbench.edit.keep_work({2: KEY})
    # An edit save from before its work was kept with it (2026-11-23).
    shutil.rmtree(workbench.versions.folder_of(2) / ".edit")

    workbench.make_current(2)

    unsaved = list((workbench.cutouts_folder() / ".unsaved").iterdir())
    assert len(unsaved) == 1 and (unsaved[0] / "frame_000002.json").is_file()
    # Its own cutouts, worked on as they are, with no work laid on them twice.
    assert workbench.versions.edit_base == 2
    assert workbench.edit.folder == workbench.versions.folder_of(2)
    assert workbench.edit.work()["frames"] == {}
    assert not list(workbench.cutouts_folder().glob("*.png"))


def test_saved_work_no_version_keeps_is_set_aside_on_the_first_switch(frames, tmp_path):
    # Edit saves from before 2026-11-23 kept no work: the newest one's is only in edit's folder.
    workbench = Workbench(frames, output_root=tmp_path / "out")
    workbench.note_saved_edit(workbench.edit.save({0: KEY}))
    workbench.note_saved_edit(workbench.edit.save({1: KEY}, force=True))
    for n in (2, 3):
        shutil.rmtree(workbench.versions.folder_of(n) / ".edit")

    workbench.make_current(1)

    unsaved = list((workbench.cutouts_folder() / ".unsaved").iterdir())
    assert sorted(p.name for p in unsaved[0].glob("frame_*.json")) == [
        "frame_000000.json",
        "frame_000001.json",
    ]
    assert workbench.edit.work()["frames"] == {}


SIZE = {"width": 16, "height": 16, "fit": "stretch"}


def test_a_derive_is_the_next_version_edit_works_on_with_its_mark(frames, tmp_path):
    # Sets and characters canvas 2026-11-22, A1: a take of the same set is a version of it.
    from sprite_workbench import operations

    workbench = Workbench(frames, output_root=tmp_path / "out")
    workbench.pick.save([0, 3])
    workbench.note_saved_picks()
    workbench.edit.keep_work({0: KEY})
    images, info = operations.run(workbench.edit, "resize", None, SIZE)
    what, mark = operations.version_words("resize", SIZE, info)

    named = zip((p.name for p in workbench.edit.paths), images, strict=True)
    version = workbench.note_derived(named, what=what, mark=mark)

    assert (version.n, version.by, version.base, version.mark) == (3, "derive", 2, "16")
    assert version.what == "resized · 16x16"
    assert workbench.pack.folder == workbench.versions.folder_of(3)
    assert workbench.pack.count == 2
    # Edit works on the new version, with no hand work of its own; the work it had is set aside.
    assert workbench.edit.folder == workbench.versions.folder_of(3)
    assert workbench.edit.work()["frames"] == {}
    assert list((workbench.cutouts_folder() / ".unsaved").iterdir())
    assert not list(workbench.versions.root.glob(".derive*"))
    rows = workbench.versions.as_dict()["versions"]
    assert [(v["n"], v["mark"]) for v in rows] == [(3, "16"), (2, "pick"), (1, "import")]


def test_a_fold_copies_another_set_in_as_the_next_version(frames, make_frames, tmp_path):
    workbench = Workbench(frames, output_root=tmp_path / "out")
    other = make_frames([4, 5], name="capture-nobg")

    version, numbers = workbench.note_folded(
        Versions(other, tmp_path / "out"), what="background removed · smooth", mark="nobg"
    )

    assert numbers == {1: 2}
    assert (version.n, version.by, version.mark, version.detail) == (
        2,
        "fold",
        "nobg",
        "was capture-nobg",
    )
    assert workbench.pack.count == 6
    assert len(list(other.glob("*.png"))) == 6  # copied, not moved


def test_a_fold_brings_every_version_its_current_last_each_edited_as_before(
    frames, make_frames, tmp_path
):
    workbench = Workbench(frames, output_root=tmp_path / "out")
    mine = {0: {"key": {"method": "smooth"}}}
    kept_work.keep(workbench.cutouts_folder(), workbench.edit.paths, mine)
    other = Workbench(make_frames([4, 5], name="capture-nobg"), output_root=tmp_path / "out")
    other.note_saved_edit(other.edit.save({1: KEY}))
    other.pick.save([0, 2])
    other.note_saved_picks()
    other.make_current(2)

    version, numbers = workbench.note_folded(other.versions, what="resized · 16x16", mark="16")

    # The current one is the newest here, whatever was made after it there.
    assert numbers == {1: 2, 3: 3, 2: 4}
    rows = {v.n: (v.by, v.base, v.mark, v.detail) for v in workbench.versions.all()}
    assert rows == {
        4: ("edit", 2, None, "was capture-nobg v2"),
        3: ("pick", 4, None, "was capture-nobg v3"),
        2: ("fold", 1, "16", "was capture-nobg"),
        1: ("import", None, None, None),
    }
    assert version.at == other.versions.get(2).at
    # Edit has the hand work the current was saved with, on what it was made on; the set's own
    # that no version keeps is set aside.
    assert (workbench.versions.current, workbench.versions.edit_base) == (4, 2)
    assert list(workbench.edit.work()["frames"]) == [1]
    assert workbench.versions.unsaved_work() == 0
    assert len(list((workbench.cutouts_folder() / ".unsaved").iterdir())) == 1


def test_a_fold_that_fails_leaves_the_set_as_it_was(frames, make_frames, tmp_path, monkeypatch):
    workbench = Workbench(frames, output_root=tmp_path / "out")
    other = four_versions(make_frames([4, 5], name="capture-nobg"), tmp_path / "out")
    shutil.rmtree(other.folder)

    with pytest.raises(FileNotFoundError):
        workbench.note_folded(other, what="resized · 16x16", mark="16")

    assert [v.n for v in workbench.versions.all()] == [1]
    assert not [f for f in workbench.versions.root.glob("*") if f.name.isdigit()]


def test_an_edit_save_that_removed_the_background_is_marked_nobg(frames, tmp_path):
    workbench = Workbench(frames, output_root=tmp_path / "out")
    keyed = workbench.note_saved_edit(
        workbench.edit.save({0: KEY}), what="background removed · pixel", mark="nobg"
    )
    plain = workbench.note_saved_edit(workbench.edit.save({1: KEY}, force=True))

    rows = {v["n"]: v["mark"] for v in workbench.versions.as_dict()["versions"]}
    assert rows == {keyed.n: "nobg", plain.n: "edit", 1: "import"}
    # A row from before marks were kept says one from what made it.
    from sprite_workbench.versions import mark_of

    assert mark_of("edit", "background removed · smooth") == "nobg"
    assert mark_of("revert", "back to v2") == "back"


def test_a_pick_after_going_back_is_made_from_what_the_current_was_picked_from(frames, tmp_path):
    workbench = Workbench(frames, output_root=tmp_path / "out")
    workbench.pick.save([0, 3])
    workbench.note_saved_picks()
    workbench.pick.save([0])
    workbench.note_saved_picks()

    workbench.make_current(2)
    assert workbench.pick.folder == frames

    workbench.pick.save([1, 2, 4])
    made = workbench.note_saved_picks()
    assert made.n == 4 and made.base == 1 and made.count == 3
    assert workbench.versions.edit_base == 4


def test_an_edit_whose_base_is_forgotten_is_worked_on_itself(frames, tmp_path):
    workbench = Workbench(frames, output_root=tmp_path / "out")
    workbench.pick.save([0, 3])
    workbench.note_saved_picks()
    workbench.note_saved_edit(workbench.edit.save({}))
    workbench.make_current(1)
    workbench.forget_version(2)

    workbench.make_current(3)

    assert workbench.versions.edit_base == 3


def test_make_current_answers_the_versions_with_its_row_and_refuses_an_unknown(frames, tmp_path):
    workbench = Workbench(frames, output_root=tmp_path / "out")
    workbench.pick.save([0, 3])
    workbench.note_saved_picks()

    answer = workbench.make_current(1)

    assert answer["current"] == 1 and answer["edit_base"] == 1
    assert answer["made"]["n"] == 1 and answer["made"]["by"] == "import"
    assert [v["n"] for v in answer["versions"]] == [2, 1]
    assert workbench.pack.count == workbench.versions.get(1).count
    with pytest.raises(Missing) as refused:
        workbench.make_current(9)
    assert refused.value.code == "versions.no_version"


def test_a_version_can_be_forgotten_but_not_the_current_or_the_first(frames, tmp_path):
    workbench = Workbench(frames, output_root=tmp_path / "out")
    workbench.pick.save([0, 3])
    workbench.note_saved_picks()
    workbench.pick.save([0])
    workbench.note_saved_picks()

    with pytest.raises(ValueError):
        workbench.forget_version(1)
    with pytest.raises(ValueError):
        workbench.forget_version(3)
    workbench.make_current(1)
    # Switching moves what is protected: v3 was the current, v1 is now.
    with pytest.raises(ValueError):
        workbench.forget_version(1)
    workbench.forget_version(3)
    workbench.forget_version(2)

    assert [v.n for v in workbench.versions.all()] == [1]
    assert not (tmp_path / "out" / "versions" / "capture" / "2").exists()
    # A number once made is not made again, the newest forgotten or not.
    workbench.pick.save([0])
    assert workbench.note_saved_picks().n == 4


def test_versions_are_read_back_after_a_restart(frames, tmp_path):
    root = tmp_path / "out"
    workbench = Workbench(frames, output_root=root)
    workbench.pick.save([0, 3])
    workbench.note_saved_picks()
    workbench.note_saved_edit(workbench.edit.save({}))

    restarted = Workbench(frames, output_root=root)

    assert restarted.versions.current == 3
    assert restarted.pack.folder == workbench.pack.folder
    assert restarted.edit.folder == workbench.edit.folder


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

    assert workbench.edit.force
    assert workbench.pack.force


def test_an_empty_folder_is_not_an_error_just_an_empty_page(tmp_path):
    empty = tmp_path / "empty"
    empty.mkdir()

    state = Workbench(empty, output_root=tmp_path / "out").state()

    assert state["stages"]["pick"]["count"] == 0
    assert state["stages"]["animate"]["count"] == 0


def test_a_new_version_moves_the_stages_revision_on(frames, tmp_path):
    workbench = Workbench(frames, output_root=tmp_path / "out")
    workbench.pick.save([0, 1])
    workbench.note_saved_picks()
    before = workbench.state()["stages"]

    workbench.pick.save([1], force=True)
    workbench.note_saved_picks()
    after = workbench.state()["stages"]

    assert after["edit"]["revision"] != before["edit"]["revision"]
    assert after["compose"]["revision"] != before["compose"]["revision"]
    # Pick still chooses from the same frames, those both picks were made from.
    assert after["pick"]["revision"] == before["pick"]["revision"]

    workbench.note_saved_edit(workbench.edit.save({}))
    edited = workbench.state()["stages"]
    assert edited["pick"]["revision"] != after["pick"]["revision"]


def test_the_pick_stage_reports_what_it_chooses_from(frames, tmp_path):
    workbench = Workbench(frames, output_root=tmp_path / "out")
    workbench.pick.save([0, 3])
    workbench.note_saved_picks()

    pick = workbench.state()["stages"]["pick"]

    assert pick["input"] == str(frames)
    assert pick["count"] == 9 == workbench.pick.count
    # Which version those frames are, so whoever names one of them says whose it is.
    stages = workbench.state()["stages"]
    assert (pick["version"], stages["edit"]["version"], stages["pack"]["version"]) == (1, 2, 2)


def test_the_base_of_the_current_pick_cannot_be_forgotten(frames, tmp_path):
    workbench = Workbench(frames, output_root=tmp_path / "out")
    workbench.note_saved_edit(workbench.edit.save({}))  # v2, an edit of the set's own frames
    workbench.pick.save([0, 3])
    workbench.note_saved_picks()  # v3, picked from v2

    assert workbench.versions.get(3).base == 2
    assert 2 in workbench.versions.protected()
    with pytest.raises(ValueError):
        workbench.forget_version(2)


def test_a_pick_whose_base_is_gone_opens_on_the_pick_itself(frames, tmp_path):
    import shutil

    root = tmp_path / "out"
    workbench = Workbench(frames, output_root=root)
    workbench.note_saved_edit(workbench.edit.save({}))
    workbench.pick.save([0, 3])
    workbench.note_saved_picks()
    shutil.rmtree(root / "versions" / "capture" / "2")

    reopened = Workbench(frames, output_root=root)

    assert reopened.versions.pick_source() == 3
    assert reopened.pick.count == 2


def test_picks_left_by_an_earlier_run_are_picked_again_from_every_frame(frames, tmp_path):
    root = tmp_path / "out"
    picked = root / "picked" / "capture"
    picked.mkdir(parents=True)
    scene(9, size=16).save(picked / "frame_000000.png")

    workbench = Workbench(frames, output_root=root)

    assert workbench.versions.get(2).base == 1
    assert workbench.pick.folder == frames and workbench.pick.count == 9


def test_stored_reads_the_versions_without_writing_anything(frames, tmp_path):
    from sprite_workbench.versions import protected, stored

    root = tmp_path / "out"
    picked = root / "picked" / "capture"
    picked.mkdir(parents=True)
    scene(9, size=16).save(picked / "frame_000000.png")

    # A set from before versions is not read in by looking at it.
    assert stored(root, "capture") is None
    assert not (root / "versions").exists()

    workbench = Workbench(frames, output_root=root)
    workbench.note_saved_edit(workbench.edit.save({}))
    held = stored(root, "capture")

    assert held is not None
    assert held["current"] == 3 and held["edit_base"] == 2
    assert [v["n"] for v in held["versions"]] == [3, 2, 1]
    assert protected(held) == {1, 2, 3}


def test_picking_again_chooses_from_what_the_pick_was_made_from(frames, tmp_path):
    workbench = Workbench(frames, output_root=tmp_path / "out")
    workbench.pick.save([0, 3, 6])
    workbench.note_saved_picks(3)

    workbench.pick.save([1, 2])
    again = workbench.note_saved_picks(2)

    assert again.n == 3 and again.base == 1 and again.what == "picked 2 of 9"
    assert workbench.pick.folder == frames and workbench.pick.count == 9
    assert workbench.pack.count == 2


def test_a_set_opened_as_dot_has_one_name_its_folders(frames, tmp_path, monkeypatch):
    monkeypatch.chdir(frames)
    workbench = Workbench(Path("."), output_root=tmp_path / "out")

    assert workbench.name == "capture"
    assert workbench.pack.name == workbench.name
    assert workbench.versions.root.name == workbench.name


def _four_picks(workbench: Workbench) -> None:
    """v2..v5 picked in turn, each a pick of the one before's base (the set's own frames)."""
    for chosen in ([0, 3], [0], [1, 2], [4]):
        workbench.pick.save(chosen)
        workbench.note_saved_picks()


def test_some_versions_are_forgotten_at_once_all_or_none(frames, tmp_path):
    from sprite_workbench.refusals import Conflict, Invalid

    workbench = Workbench(frames, output_root=tmp_path / "out")
    _four_picks(workbench)
    workbench.version_holds = lambda: {3: {"why": "sheet", "name": "walk"}}

    with pytest.raises(Conflict) as held:
        workbench.forget_versions([2, 3])
    assert held.value.code == "versions.in_use" and held.value.params["by"] == "walk"
    with pytest.raises(Invalid) as kept:
        workbench.forget_versions([2, 5])
    assert kept.value.code == "versions.keep_this_one"
    with pytest.raises(Missing):
        workbench.forget_versions([2, 9])
    # Refused, nothing went.
    assert [v.n for v in workbench.versions.all()] == [5, 4, 3, 2, 1]

    workbench.forget_versions([2, 4])

    assert [v.n for v in workbench.versions.all()] == [5, 3, 1]
    assert not (tmp_path / "out" / "versions" / "capture" / "4").exists()
    workbench.pick.save([0])
    assert workbench.note_saved_picks().n == 6


def test_space_says_what_each_version_takes_and_why_it_stays(frames, tmp_path):
    from sprite_workbench.versions import older, stored

    workbench = Workbench(frames, output_root=tmp_path / "out")
    _four_picks(workbench)
    workbench.version_holds = lambda: {3: {"why": "link", "name": "Fox › walk"}}

    held = workbench.version_space()

    rows = {row["n"]: row for row in held["versions"]}
    assert [row["n"] for row in held["versions"]] == [5, 4, 3, 2, 1]
    assert rows[1]["bytes"] == 0 and rows[1]["kept"] == {"why": "first"}
    assert rows[5]["kept"] == {"why": "current"}
    assert rows[3]["kept"] == {"why": "link", "name": "Fox › walk"}
    assert rows[4]["kept"] is None and rows[4]["bytes"] > 0
    assert held["removable"] == rows[4]["bytes"] + rows[2]["bytes"]
    # A clear-out keeping the newest one that can go leaves v4, clears v2.
    versions = stored(tmp_path / "out", "capture")
    assert versions is not None
    assert older(versions, {3: {"why": "link"}}) == [4, 2]
    assert older(versions, {3: {"why": "link"}}, keep=1) == [2]
    assert older(versions, {3: {"why": "link"}}, keep=5) == []


def test_the_current_says_so_before_the_other_reasons(frames, tmp_path):
    from sprite_workbench.versions import kept_why, stored

    workbench = Workbench(frames, output_root=tmp_path / "out")
    workbench.pick.save([0, 3])
    workbench.note_saved_picks()
    workbench.make_current(1)

    versions = stored(tmp_path / "out", "capture")
    assert versions is not None
    assert kept_why(versions) == {1: {"why": "current"}}


def four_versions(frames: Path, root: Path) -> Versions:
    versions = Versions(frames, root)
    for n in (2, 3, 4):
        versions.derived(frames, what=f"made {n}", mark="h64", move=False)
    (versions.root / "2" / "mine.txt").write_text("v2", encoding="utf-8")
    return versions


def test_a_versions_file_refused_for_now_stops_a_save_and_loses_no_version(
    frames, tmp_path, monkeypatch
):
    versions = four_versions(frames, tmp_path / "out")

    def refuse(path):
        raise PermissionError(13, "held", str(path))

    with monkeypatch.context() as held:
        held.setattr("workbench_fs.jsonfile.read_text_shared", refuse)
        with pytest.raises(PermissionError):
            versions.derived(frames, what="one more", mark="h64", move=False)

    assert [v.n for v in versions.all()] == [4, 3, 2, 1]
    assert (versions.root / "2" / "mine.txt").is_file()


def test_a_broken_versions_file_is_set_aside_and_no_versions_frames_are_written_over(
    frames, tmp_path
):
    versions = four_versions(frames, tmp_path / "out")
    (versions.root / "versions.json").write_text("{not json", encoding="utf-8")

    made = versions.derived(frames, what="one more", mark="h64", move=False)

    assert made.n == 5
    assert (versions.root / "2" / "mine.txt").read_text(encoding="utf-8") == "v2"
    assert len(list(versions.root.glob("versions.json.corrupt-*"))) == 1


def test_two_takes_made_at_once_are_a_version_each(frames, tmp_path):
    # The page and the chat share one workbench; both once wrote their frames into one scratch.
    workbench = Workbench(frames, output_root=tmp_path / "out")
    together = Barrier(2, timeout=10)

    def take(seed: int):
        def images():
            for at in range(3):
                if at == 1:
                    together.wait()  # both are half written
                yield f"frame_{at:06d}.png", scene(seed, size=16)

        return workbench.note_derived(images(), what=f"take {seed}", mark="16")

    with ThreadPoolExecutor(2) as pool:
        made = list(pool.map(take, [7, 8]))

    assert sorted(version.n for version in made) == [2, 3]
    for seed, version in zip([7, 8], made, strict=True):
        written = sorted(workbench.versions.folder_of(version.n).glob("*.png"))
        assert len(written) == 3
        for path in written:
            with Image.open(path) as opened:
                assert opened.convert("RGB").tobytes() == scene(seed, size=16).tobytes()
    assert not list(workbench.versions.root.glob(".derive*"))


def test_a_take_that_fails_leaves_no_scratch(frames, tmp_path):
    workbench = Workbench(frames, output_root=tmp_path / "out")

    def images():
        yield "frame_000000.png", scene(1, size=16)
        raise OSError("the disk is full")

    with pytest.raises(OSError, match="full"):
        workbench.note_derived(images(), what="a take", mark="16")

    assert not list(workbench.versions.root.glob(".derive*"))
    assert workbench.versions.current == 1


def test_two_picks_saved_at_once_are_a_version_each(frames, tmp_path):
    workbench = Workbench(frames, output_root=tmp_path / "out")
    flow = SaveFlow(library_root=lambda: None)

    with ThreadPoolExecutor(2) as pool:
        made = list(pool.map(lambda picks: flow.pick(workbench, picks), [[0, 3], [1, 4, 6]]))

    assert sorted(answer["version"]["n"] for answer in made) == [2, 3]
    counts = [workbench.versions.get(answer["version"]["n"]).count for answer in made]
    assert counts == [2, 3]


def test_a_sheet_is_behind_only_when_packed_from_another_version(frames, tmp_path):
    workbench = Workbench(frames, output_root=tmp_path / "out")
    for picks in ([0, 3, 6], [0, 3]):
        workbench.pick.save(picks)
        workbench.note_saved_picks()
    sheet = workbench.sheet_output()
    workbench.pack.save({}, sheet)
    workbench.note_saved_sheet()
    # Written well after the versions, so only what the sheet was packed from can say otherwise.
    later = sheet.stat().st_mtime + 60
    os.utime(sheet, (later, later))
    assert workbench.versions.current == 3 and not workbench.sheet_behind()

    workbench.make_current(2)
    assert workbench.sheet_behind()
    workbench.make_current(3)
    assert not workbench.sheet_behind()


def test_forgetting_an_older_version_leaves_the_sheet_up_to_date(frames, tmp_path):
    workbench = Workbench(frames, output_root=tmp_path / "out")
    for picks in ([0, 3, 6], [0, 3]):
        workbench.pick.save(picks)
        workbench.note_saved_picks()
    workbench.pack.save({}, workbench.sheet_output())
    workbench.note_saved_sheet()
    earlier = workbench.sheet_output().stat().st_mtime
    assert not workbench.sheet_behind()

    workbench.forget_version(2)
    listing = workbench.versions.root / "versions.json"
    os.utime(listing, (earlier + 60, earlier + 60))  # written after the sheet, whatever the clock

    assert not workbench.sheet_behind()
