"""The save flow on its own: repeatable saves, the library copy and the log."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from sprite_workbench import SaveFlow, Workbench, packed_here
from sprite_workbench.outputs import images_in
from sprite_workbench.refusals import Invalid
from workbench_events import Event


class Sink:
    """What a host's log looks like to the flow: something that records."""

    def __init__(self) -> None:
        self.events: list[Event] = []

    def record(self, event: Event) -> None:
        self.events.append(event)


@pytest.fixture()
def workbench(tmp_path: Path, make_frames) -> Workbench:
    return Workbench(make_frames([1, 2], name="capture"), output_root=tmp_path / "out")


def make_flow(tmp_path: Path, events=None, library: Path | None = None) -> SaveFlow:
    return SaveFlow(library_root=lambda: library, events=events)


def test_every_pick_save_is_a_version_of_its_own(workbench, tmp_path):
    flow = make_flow(tmp_path)
    first = flow.pick(workbench, [0, 1])

    second = flow.pick(workbench, [0])

    assert first["version"]["n"] == 2 and second["version"]["n"] == 3
    assert second["written"] == 1
    assert workbench.pack.count == 1


def test_a_second_pack_and_preview_file_overwrite_only_when_told(workbench, tmp_path):
    flow = make_flow(tmp_path)
    flow.pack(workbench, {})
    flow.animate(workbench, "run", {})
    flow.export_animation(workbench, "run", {})

    with pytest.raises(FileExistsError):
        flow.pack(workbench, {})
    with pytest.raises(FileExistsError):
        flow.export_animation(workbench, "run", {})

    assert flow.pack(workbench, {}, overwrite=True)["output"]
    assert flow.export_animation(workbench, "run", {}, overwrite=True)["output"]


def test_an_animation_waits_for_the_sheet(workbench, tmp_path):
    from sprite_workbench import NoSheet

    with pytest.raises(NoSheet, match="pack it first"):
        make_flow(tmp_path).animate(workbench, "run", {})


def test_a_sheet_packed_again_keeps_its_animations_and_says_which_changed(workbench, tmp_path):
    flow = make_flow(tmp_path)
    flow.pack(workbench, {})
    count = workbench.animate.count
    flow.animate(workbench, "all", {})
    flow.animate(workbench, "first", {"frames": [0]})

    workbench.pick.save([0, 1])
    workbench.note_saved_picks()
    result = flow.pack(workbench, {}, overwrite=True)

    assert count > 2
    assert result["animations"] == ["all", "first"]
    assert result["changed"] == ["all"]
    assert workbench.animate.count == 2


def test_every_save_is_recorded_in_the_log_it_is_given(workbench, tmp_path):
    sink = Sink()
    flow = make_flow(tmp_path, events=lambda _workbench: sink)

    flow.pick(workbench, [0, 1, 2])
    flow.edit(workbench, None)
    flow.pack(workbench, {})
    flow.animate(workbench, "run", {})

    assert [event.kind for event in sink.events] == ["picked", "cutout", "packed", "animated"]
    assert sink.events[0].count == 3
    assert sink.events[2].name.endswith(".png")
    assert sink.events[3].name == "capture › run"


def test_an_edit_save_says_the_operation_that_made_its_version(workbench, tmp_path):
    # Edit's background removal saved as a version (canvas RpGRbqPZ, B2): the frames keyed on the
    # page, saved as edit always saves, and the version says what made it.
    flow = make_flow(tmp_path)
    knobs = {"method": "pixel", "tolerance": 12}
    keyed = {0: {"source": {"op": "remove-background", "knobs": knobs}, "layers": []}}

    made = flow.edit(workbench, keyed, made={"op": "remove-background", "knobs": knobs})
    again = flow.edit(workbench, None, overwrite=True)

    assert made["keyed"] == 1
    assert made["version"]["what"] == "background removed · pixel"
    assert made["version"]["by"] == "edit"
    # The key is kept with the hand work, so the next save still has it; it says what it did.
    assert again["version"]["n"] == made["version"]["n"] + 1
    assert again["keyed"] == 1 and again["version"]["what"] == "cut out"
    # The page names the version the next save makes from the answer, `last` and all.
    assert workbench.versions.as_dict()["next"] == again["version"]["n"] + 1


def test_an_edit_save_naming_no_operation_there_is_writes_nothing(workbench, tmp_path):
    flow = make_flow(tmp_path)
    count = len(workbench.versions.all())

    with pytest.raises(Invalid) as refused:
        flow.edit(workbench, None, made={"op": "sharpen", "knobs": {}})

    assert refused.value.code == "edit.op_unknown"
    assert not images_in(workbench.edit.output)
    assert len(workbench.versions.all()) == count


def test_without_a_log_saves_still_work(workbench, tmp_path):
    flow = make_flow(tmp_path)

    assert flow.pick(workbench, [0])["written"] == 1


def test_a_save_that_replaces_forgets_the_version_current_before_it_unless_kept(
    workbench, tmp_path
):
    # TODO canvas 2026-11-24, 3A; ADR 0004, amended 2026-11-24: replace = save, then forget.
    flow = make_flow(tmp_path)
    flow.pick(workbench, [0, 1])  # v2, what edit works on

    first = flow.edit(workbench, None, replace=True)
    second = flow.edit(workbench, None, overwrite=True, replace=True)

    # v2 is edit's base, so it stays and the answer says why.
    assert first["version"]["n"] == 3 and first["replaced"] == {"n": 2, "kept": {"why": "edit"}}
    # v3, an edit save nothing holds, goes; v4 says it replaced it.
    assert second["replaced"] == {"n": 3, "kept": None}
    assert second["version"]["n"] == 4 and second["version"]["replaced"] == 3
    assert [v.n for v in workbench.versions.all()] == [4, 2, 1]
    assert not (workbench.versions.root / "3").exists()

    # What a host says holds a version stays too; a number is never used again.
    workbench.version_holds = lambda: {4: {"why": "sheet", "name": "capture"}}
    third = flow.edit(workbench, None, overwrite=True, replace=True)
    plain = flow.edit(workbench, None, overwrite=True)

    assert third["version"]["n"] == 5
    assert third["replaced"] == {"n": 4, "kept": {"why": "sheet", "name": "capture"}}
    assert "replaced" not in third["version"]
    assert plain["version"]["n"] == 6 and plain["replaced"] is None
    assert workbench.versions.as_dict()["next"] == 7


def test_a_pack_save_reports_its_exports_and_writes_them_again_beside_the_library_copy(
    workbench, tmp_path
):
    library = tmp_path / "library"
    flow = make_flow(tmp_path, library=library)

    result = flow.pack(workbench, {"exports": ["godot", "aseprite"]})

    output = Path(result["output"])
    assert [Path(e["file"]).name for e in result["exports"]] == [
        output.stem + ".tres",
        output.stem + ".aseprite.json",
    ]
    copy = Path(result["library_copy"])
    tres = copy.with_suffix(".tres").read_text(encoding="utf-8")
    # The copy is renamed <project>-<sheet>, and its export names that file.
    assert f'path="{copy.name}"' in tres
    assert copy.with_suffix(".aseprite.json").is_file()


def test_a_host_names_the_library_copy_and_keeps_the_record(workbench, tmp_path):
    recorded = []

    class Host(SaveFlow):
        def _record(self, workbench, stage, manifest, output, extra):
            recorded.append((stage, extra["library_copy"]))

        def _record_animation(self, workbench, name, previous):
            recorded.append(("animation", name, previous))

    library = tmp_path / "library"
    flow = Host(library_root=lambda: library, label=lambda _workbench: "deer: walk/1")

    sheet = flow.pack(workbench, {})
    flow.animate(workbench, "walk", {})
    flow.animate(workbench, "run", {}, previous="walk")
    result = flow.export_animation(workbench, "run", {})

    # Whatever a label holds that a file name cannot is made safe.
    assert Path(result["library_copy"]).name == "deer_ walk_1-capture.run.gif"
    assert recorded == [
        ("pack", sheet["library_copy"]),
        ("animation", "walk", None),
        ("animation", "run", "walk"),
        ("animate", result["library_copy"]),
    ]


def test_a_flip_plays_mirrored_copies_of_its_source_and_follows_it(workbench, tmp_path):
    flow = make_flow(tmp_path)
    flow.pack(workbench, {"exports": ["godot"]})
    packed = workbench.animate.count
    flow.animate(workbench, "run", {"frames": [0, 1], "fps": 10})
    stored = flow.animate(workbench, "run_left", {}, flip_of="run")["animations"]

    left = next(a for a in stored if a["name"] == "run_left")
    assert (left["flip_of"], left["flip"], left["durations"]) == ("run", "h", [100, 100])
    assert left["frames"] == [packed, packed + 1]
    # The copies are frames of the sheet, but not ones an animation is made of.
    assert workbench.animate.count == packed and len(workbench.animate.paths) == packed + 2
    tres = Path(workbench.animate.sheet).with_suffix(".tres").read_text(encoding="utf-8")
    assert '&"run_left"' in tres

    # The source retimed and renamed, the flip follows; the source removed, the flip goes.
    stored = flow.animate(workbench, "dash", {"frames": [0, 1, 2], "fps": 20}, previous="run")
    left = next(a for a in stored["animations"] if a["name"] == "run_left")
    assert (left["flip_of"], left["durations"]) == ("dash", [50, 50, 50])
    assert flow.remove_animation(workbench, "dash")["animations"] == []
    assert len(workbench.animate.paths) == packed


def test_a_flip_of_a_flip_or_of_nothing_is_refused(workbench, tmp_path):
    from sprite_workbench.refusals import Invalid

    flow = make_flow(tmp_path)
    flow.pack(workbench, {})
    flow.animate(workbench, "run", {})
    flow.animate(workbench, "run_left", {}, flip_of="run")
    with pytest.raises(Invalid, match="is a flip itself"):
        flow.animate(workbench, "run_again", {}, flip_of="run_left")
    with pytest.raises(Invalid, match="no animation called 'walk'"):
        flow.animate(workbench, "walk_left", {}, flip_of="walk")
    with pytest.raises(Invalid, match=r"h \(left-right\) or v"):
        flow.animate(workbench, "run_up", {}, flip_of="run", flip="x")


def test_a_sheet_packed_again_makes_its_flips_copies_again(workbench, tmp_path):
    flow = make_flow(tmp_path)
    flow.pack(workbench, {})
    flow.animate(workbench, "first", {"frames": [0]})
    flow.animate(workbench, "first_up", {}, flip_of="first", flip="v")

    workbench.pick.save([0, 1])
    workbench.note_saved_picks()
    result = flow.pack(workbench, {}, overwrite=True)

    assert result["animations"] == ["first", "first_up"] and result["changed"] == []
    assert workbench.animate.count == 2 and len(workbench.animate.paths) == 3
    up = next(a for a in workbench.animate.animations if a["name"] == "first_up")
    assert up["frames"] == [2]


def test_a_run_until_the_game_says_is_kept_as_three_animations(workbench, tmp_path):
    from sprite_workbench.refusals import Invalid

    flow = make_flow(tmp_path)
    flow.pack(workbench, {"exports": ["godot"]})
    knobs = {"frames": [0, 1, 2, 3], "fps": 10, "runs": [{"start": 1, "end": 2, "times": 0}]}
    answer = flow.animate(workbench, "jump", knobs)

    assert answer["name"] == "jump"
    parts = [(a["name"], a["frames"], a["loop"], a.get("part")) for a in answer["animations"]]
    assert parts == [
        ("jump_start", [0], 1, "start"),
        ("jump_loop", [1, 2], 0, "loop"),
        ("jump_end", [3], 1, "end"),
    ]
    assert {a["part_of"] for a in answer["animations"]} == {"jump"}
    assert answer["animations"][1]["knobs"]["runs"] == knobs["runs"]
    tres = Path(workbench.animate.sheet).with_suffix(".tres").read_text(encoding="utf-8")
    assert '&"jump_loop"' in tres and '&"jump"' not in tres

    # Renamed, the parts follow; stored plain again, they become one; a part's name is taken.
    stored = flow.animate(workbench, "hop", knobs, previous="jump")["animations"]
    assert [a["name"] for a in stored] == ["hop_start", "hop_loop", "hop_end"]
    with pytest.raises(Invalid, match="already has an animation called 'hop_loop'"):
        flow.animate(workbench, "hop_loop", {})
    with pytest.raises(Invalid, match="flip it in the game"):
        flow.animate(workbench, "hop_left", {}, flip_of="hop")
    stored = flow.animate(workbench, "hop", {"frames": [0, 1]}, previous="hop")["animations"]
    assert [a["name"] for a in stored] == ["hop"]

    flow.animate(workbench, "hop", knobs, previous="hop")
    assert flow.remove_animation(workbench, "hop")["animations"] == []


def test_an_animation_with_flips_does_not_split_into_parts(workbench, tmp_path):
    from sprite_workbench.refusals import Invalid

    flow = make_flow(tmp_path)
    flow.pack(workbench, {})
    flow.animate(workbench, "run", {"frames": [0, 1, 2]})
    flow.animate(workbench, "run_left", {}, flip_of="run")
    with pytest.raises(Invalid, match="'run' has flips"):
        flow.animate(
            workbench,
            "run",
            {"frames": [0, 1, 2], "runs": [{"start": 1, "end": 1, "times": 0}]},
            previous="run",
        )


def test_a_whole_sheet_animation_plays_the_packed_frames_not_the_flips_copies(workbench, tmp_path):
    from sprite_workbench.refusals import Invalid

    flow = make_flow(tmp_path)
    flow.pack(workbench, {})
    packed = workbench.animate.count
    flow.animate(workbench, "run", {"frames": [0, 1]})
    flow.animate(workbench, "run_left", {}, flip_of="run")
    assert len(workbench.animate.paths) == packed + 2

    # The page sends no frames for the whole sheet: the packed ones, never the mirrored copies.
    stored = flow.animate(workbench, "all", {"frames": []})["animations"]
    assert next(a for a in stored if a["name"] == "all")["frames"] == list(range(packed))
    with pytest.raises(Invalid, match=f"there is no frame {packed}"):
        flow.animate(workbench, "copy", {"frames": [packed]})


def test_a_flip_cannot_take_the_name_of_an_animation_kept_in_parts(workbench, tmp_path):
    from sprite_workbench.refusals import Invalid

    flow = make_flow(tmp_path)
    flow.pack(workbench, {})
    flow.animate(workbench, "run", {"frames": [0, 1]})
    knobs = {"frames": [0, 1, 2], "runs": [{"start": 1, "end": 1, "times": 0}]}
    flow.animate(workbench, "jump", knobs)

    with pytest.raises(Invalid, match="already has an animation called 'jump'"):
        flow.animate(workbench, "jump", {}, flip_of="run")


def test_the_library_copy_follows_its_sheet_packed_again_and_flipped(workbench, tmp_path):
    library = tmp_path / "library"
    flow = make_flow(tmp_path, library=library)
    copy = Path(flow.pack(workbench, {"exports": ["godot", "aseprite"]})["library_copy"])

    flow.animate(workbench, "run", {"frames": [0, 1]})
    flow.animate(workbench, "run_left", {}, flip_of="run")

    # A flip adds mirrored copies to the sheet: the library's copy carries them, picture and all.
    sheet = Path(workbench.animate.sheet)
    assert copy.read_bytes() == sheet.read_bytes()
    atlas = json.loads(copy.with_suffix(".json").read_text(encoding="utf-8"))
    left = next(a for a in atlas["animations"] if a["name"] == "run_left")
    assert max(left["frames"]) < len(atlas["frames"])
    assert '&"run_left"' in copy.with_suffix(".tres").read_text(encoding="utf-8")

    # Packed again from fewer frames, the sheet replaces its own earlier copy.
    workbench.pick.save([0, 1])
    workbench.note_saved_picks()
    result = flow.pack(workbench, {"exports": ["godot"]}, overwrite=True)
    assert result["library_copy"] == str(copy) and result["note"] is None
    assert copy.read_bytes() == sheet.read_bytes()
    copied = json.loads(copy.with_suffix(".json").read_text(encoding="utf-8"))
    packed = json.loads(sheet.with_suffix(".json").read_text(encoding="utf-8"))
    # The project's atlas names its frames from beside it; the copy, elsewhere, names them in full.
    assert not Path(packed["source"]["dir"]).is_absolute()
    assert copied["source"].pop("dir") == str(
        (sheet.parent / packed["source"].pop("dir")).resolve()
    )
    assert copied == packed


def test_another_projects_sheet_of_the_same_name_is_never_written_over(
    workbench, tmp_path, make_frames
):
    library = tmp_path / "library"
    other = Workbench(make_frames([3], name="elsewhere"), output_root=tmp_path / "other")
    other.pack.save({}, other.sheet_output())
    copy = library / "sheets" / f"capture-{workbench.sheet_output().name}"
    copy.parent.mkdir(parents=True)
    copy.write_bytes(other.sheet_output().read_bytes())
    copy.with_suffix(".json").write_bytes(other.sheet_output().with_suffix(".json").read_bytes())
    before = (copy.read_bytes(), copy.with_suffix(".json").read_bytes())

    flow = make_flow(tmp_path, library=library)
    result = flow.pack(workbench, {})
    flow.animate(workbench, "run", {"frames": [0]})

    assert result["library_copy"] is None and "already in the library" in result["note"]
    assert (copy.read_bytes(), copy.with_suffix(".json").read_bytes()) == before


def test_a_library_sheet_packed_from_picks_before_versions_is_this_sets_own(workbench, tmp_path):
    copy = tmp_path / "library" / "sheets" / "capture.png"
    copy.parent.mkdir(parents=True)
    copy.write_bytes(b"png")
    picked = workbench.output_root / "picked" / workbench.name
    for packed_from, own in ((picked, True), (tmp_path / "elsewhere", False)):
        atlas = {"source": {"dir": str(packed_from)}}
        copy.with_suffix(".json").write_text(json.dumps(atlas), encoding="utf-8")

        assert packed_here(workbench, copy) is own


def test_the_library_copy_leaves_no_temporary_file(workbench, tmp_path):
    library = tmp_path / "library"
    flow = make_flow(tmp_path, library=library)

    flow.pack(workbench, {})

    assert not [f for f in library.rglob("*") if f.name.endswith((".part", ".tmp"))]
