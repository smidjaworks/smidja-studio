"""Make to build, over HTTP: render, build a frame set, run the sprite stages."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from conftest import get_json, post_json, put_json, render, save_animation
from PIL import Image

from sprite_workbench import anchors


def test_the_whole_flow_from_renders_to_an_animation(workbench):
    images = render(workbench)
    ids = [image["id"] for image in images[:3]]
    post_json(workbench.base, "/generate/mark", {"ids": ids[:1], "add_tags": ["walk"]})

    status, built = post_json(
        workbench.base, "/build/frames/build", {"render_ids": ids, "name": "deer-walk"}
    )
    assert status == 200
    assert [f["render_id"] for f in built["frames"]] == ids

    state = get_json(workbench.base, "/state.json")
    assert state["build"]["active"] == "deer-walk"
    assert [s["name"] for s in state["build"]["sets"]] == ["deer-walk"]

    # sprite-workbench's own stages, answering under /build.
    assert get_json(workbench.base, "/build/pick/frames.json")["count"] == 3
    assert post_json(workbench.base, "/build/pick/save", {"indices": [0, 1, 2]})[0] == 200
    assert post_json(workbench.base, "/build/edit/save", {"frames": {}})[0] == 200
    status, sheet = post_json(workbench.base, "/build/pack/save", {"mode": "grid", "columns": 3})
    assert status == 200
    status, anim = save_animation(workbench.base)
    assert status == 200

    entries = get_json(workbench.base, "/library.json")["entries"]
    by_kind = {entry["kind"]: entry for entry in entries}
    assert set(by_kind) == {"sheet", "animation"}
    sheet_entry, anim_entry = by_kind["sheet"], by_kind["animation"]
    assert sheet_entry["count"] == 3 and anim_entry["count"] == 3
    assert sheet_entry["provenance"]["set"] == "deer-walk"
    assert [f["render_id"] for f in sheet_entry["provenance"]["frames"]] == ids
    assert sheet_entry["provenance"]["steps"] == ["render", "build", "pick", "edit", "pack"]
    # The tag set in the gallery is still on the packed sheet.
    assert sheet_entry["tags"] == ["walk"]
    assert all("tags" not in frame for frame in sheet_entry["provenance"]["frames"])
    assert sheet_entry["exists"] is True
    assert sheet["output"].endswith("deer-walk.png")
    assert anim["animation"]["frames"] == 3

    kinds = [e["kind"] for e in get_json(workbench.base, "/events.json")["events"]]
    assert kinds[:5] == ["animated", "packed", "cutout", "picked", "built"]


def _pack(workbench, ids, name):
    assert (
        post_json(workbench.base, "/build/frames/build", {"render_ids": ids, "name": name})[0]
        == 200
    )
    assert (
        post_json(workbench.base, "/build/pick/save", {"indices": list(range(len(ids)))})[0] == 200
    )
    assert post_json(workbench.base, "/build/pack/save", {"mode": "grid", "columns": 3})[0] == 200
    entries = get_json(workbench.base, "/library.json")["entries"]
    return next(e for e in entries if e["kind"] == "sheet" and e["provenance"]["set"] == name)


def test_a_sheet_takes_its_frames_tags_as_they_are_now(workbench):
    ids = [image["id"] for image in render(workbench, count=3)]
    post_json(workbench.base, "/generate/mark", {"ids": ids, "add_tags": ["deer"]})
    post_json(workbench.base, "/generate/mark", {"ids": ids[:1], "add_tags": ["walk", "red"]})
    assert (
        post_json(workbench.base, "/build/frames/build", {"render_ids": ids, "name": "old"})[0]
        == 200
    )

    # Renamed and removed after the set was built: the sheet packed from it says so.
    post_json(workbench.base, "/tags/rename", {"tag": "walk", "to": "stroll"})
    post_json(workbench.base, "/tags/remove", {"tag": "red"})
    assert post_json(workbench.base, "/build/pick/save", {"indices": [0, 1, 2]})[0] == 200
    assert post_json(workbench.base, "/build/pack/save", {"mode": "grid", "columns": 3})[0] == 200

    sheet = next(
        e for e in get_json(workbench.base, "/library.json")["entries"] if e["kind"] == "sheet"
    )
    assert sheet["tags"] == ["deer", "stroll"]  # most frames share deer


def test_a_sheet_s_tags_go_by_how_many_frames_share_them_then_first_met(workbench):
    ids = [image["id"] for image in render(workbench, count=3)]
    words = [f"t{n:02d}" for n in range(14)]
    # The first frame alone carries t00-t11; the later two share t12 and t13.
    post_json(workbench.base, "/generate/mark", {"ids": ids[:1], "add_tags": words[:12]})
    post_json(workbench.base, "/generate/mark", {"ids": ids[1:], "add_tags": words[12:]})

    sheet = _pack(workbench, ids, "many")

    assert sheet["tags"] == ["t12", "t13", *words[:10]]  # never alphabetical, at most 12


def test_the_stage_routes_refuse_until_a_set_is_open(workbench):
    status, body = post_json(workbench.base, "/build/pack/save", {"mode": "grid"})

    assert status == 409
    assert "no frame set is open" in body["message"]


@pytest.mark.parametrize(
    ("path", "body"),
    [
        ("/build/frames/mirror", {"name": "flipped"}),
        ("/build/frames/duplicate", {"name": "copy"}),
        ("/build/frames/derive", {"op": "resize", "size": {"width": 8}}),
        ("/build/likeness", {}),
        ("/build/recolour/groups/find", {}),
    ],
)
def test_every_route_says_no_set_is_open_the_same_way(workbench, path, body):
    status, refused = post_json(workbench.base, path, body)

    assert (status, refused["code"]) == (409, "frameset.none_open")


def test_a_second_build_under_the_same_name_is_refused_until_it_says_how(workbench):
    ids = [image["id"] for image in render(workbench)[:2]]
    body = {"render_ids": ids, "name": "deer"}
    assert post_json(workbench.base, "/build/frames/build", body)[0] == 200

    status, refused = post_json(workbench.base, "/build/frames/build", body)
    assert status == 409
    assert "already exists" in refused["message"]
    assert post_json(workbench.base, "/build/frames/build", {**body, "mode": "replace"})[0] == 200


def test_bad_builds_are_400_or_404_and_write_nothing(workbench):
    ids = [image["id"] for image in render(workbench)[:2]]

    assert (
        post_json(workbench.base, "/build/frames/build", {"render_ids": ids, "name": "../x"})[0]
        == 400
    )
    assert (
        post_json(workbench.base, "/build/frames/build", {"render_ids": [], "name": "x"})[0] == 400
    )
    assert (
        post_json(workbench.base, "/build/frames/build", {"render_ids": ["nope"], "name": "x"})[0]
        == 404
    )
    assert (
        post_json(
            workbench.base, "/build/frames/build", {"render_ids": ids, "name": "x", "order": "up"}
        )[0]
        == 400
    )
    assert get_json(workbench.base, "/build/frames/sets")["sets"] == []
    assert not (workbench.project / "frames").exists()


def test_opening_a_set_switches_the_stages_to_it(workbench):
    ids = [image["id"] for image in render(workbench)[:3]]
    post_json(workbench.base, "/build/frames/build", {"render_ids": ids[:2], "name": "two"})
    post_json(workbench.base, "/build/frames/build", {"render_ids": ids, "name": "three"})

    assert get_json(workbench.base, "/build/pick/frames.json")["count"] == 3
    assert post_json(workbench.base, "/build/frames/open", {"name": "two"})[0] == 200
    assert get_json(workbench.base, "/build/pick/frames.json")["count"] == 2
    assert post_json(workbench.base, "/build/frames/open", {"name": "nope"})[0] == 404


def test_closing_the_open_set_leaves_none_open_and_keeps_every_set(workbench):
    ids = [image["id"] for image in render(workbench)[:2]]
    post_json(workbench.base, "/build/frames/build", {"render_ids": ids, "name": "deer"})

    status, answer = post_json(workbench.base, "/build/frames/close", {})

    assert status == 200
    assert answer["active"] is None
    assert [one["name"] for one in answer["sets"]] == ["deer"]
    state = get_json(workbench.base, "/build/state.json")
    assert state["active"] is None and state["stages"] is None
    assert post_json(workbench.base, "/build/frames/open", {"name": "deer"})[0] == 200
    assert get_json(workbench.base, "/build/state.json")["active"] == "deer"


def test_a_frame_index_out_of_range_is_a_404_not_a_server_error(workbench):
    ids = [image["id"] for image in render(workbench)[:2]]
    post_json(workbench.base, "/build/frames/build", {"render_ids": ids, "name": "deer"})

    status, _ = post_json(workbench.base, "/build/pick/save", {"indices": [99]})

    assert status in (400, 404)


def test_the_library_filters_by_kind_and_old_entries_read_as_stills(workbench):
    images = render(workbench)
    ids = [image["id"] for image in images[:2]]
    post_json(workbench.base, "/assets/state", {"ids": ids[:1], "state": "kept"})
    post_json(workbench.base, "/build/frames/build", {"render_ids": ids, "name": "deer"})
    post_json(workbench.base, "/build/pack/save", {"mode": "grid", "columns": 2})

    everything = get_json(workbench.base, "/library.json")["entries"]
    stills = get_json(workbench.base, "/library.json?kind=still")["entries"]
    sheets = get_json(workbench.base, "/library.json?kind=sheet")["entries"]

    assert sorted(e["kind"] for e in everything) == ["sheet", "still"]
    assert [e["kind"] for e in stills] == ["still"]
    assert [e["kind"] for e in sheets] == ["sheet"]
    assert get_json(workbench.base, "/library.json?kind=animation")["entries"] == []


def make_folder(base, names, size=(8, 8)):
    from PIL import Image

    base.mkdir(parents=True, exist_ok=True)
    for name in names:
        Image.new("RGB", size, (10, 200, 10)).save(base / name)
    return base


def test_a_folder_of_images_becomes_a_set_without_any_renders(workbench, tmp_path):
    folder = make_folder(tmp_path / "pics", ["frame_2.png", "frame_10.png", "frame_1.png"])

    status, built = post_json(
        workbench.base,
        "/build/frames/import",
        {"source": "folder", "path": str(folder), "name": "pics"},
    )

    assert status == 200
    # Natural order: 1, 2, 10.
    assert [f["source_file"].split("|")[1] for f in built["frames"]] == [
        "frame_1.png",
        "frame_2.png",
        "frame_10.png",
    ]
    assert get_json(workbench.base, "/state.json")["build"]["active"] == "pics"
    assert get_json(workbench.base, "/build/pick/frames.json")["count"] == 3
    assert [e["kind"] for e in get_json(workbench.base, "/events.json")["events"]][:1] == ["built"]


def make_video(path, frames=8):
    """A tiny silent mp4, encoded here so the test needs no fixture file."""
    import av
    from PIL import Image

    with av.open(str(path), mode="w") as container:
        stream = container.add_stream("libx264", rate=10)
        stream.width = stream.height = 32
        stream.pix_fmt = "yuv420p"
        stream.options = {"crf": "0", "preset": "veryfast", "tune": "stillimage"}
        for i in range(frames):
            frame = av.VideoFrame.from_image(Image.new("RGB", (32, 32), (i * 30, 0, 0)))
            container.mux(stream.encode(frame))
        container.mux(stream.encode())
    return path


def test_a_video_becomes_a_set(workbench, tmp_path):
    video = make_video(tmp_path / "clip.mp4")

    status, built = post_json(
        workbench.base,
        "/build/frames/import",
        {"source": "video", "path": str(video), "name": "clip", "max_frames": 4},
    )

    assert status == 200
    assert len(built["frames"]) == 4
    assert built["source"]["kind"] == "video"
    # The scratch folder is gone; only the set remains.
    assert [p.name for p in (workbench.project / "frames").iterdir()] == ["clip"]


def test_a_bad_import_says_what_is_wrong(workbench, tmp_path):
    empty = tmp_path / "empty"
    empty.mkdir()

    assert (
        post_json(
            workbench.base,
            "/build/frames/import",
            {"source": "folder", "path": str(empty), "name": "x"},
        )[0]
        == 400
    )
    assert (
        post_json(
            workbench.base,
            "/build/frames/import",
            {"source": "folder", "path": str(tmp_path / "nope"), "name": "x"},
        )[0]
        == 400
    )
    assert (
        post_json(
            workbench.base, "/build/frames/import", {"source": "zip", "path": "x", "name": "x"}
        )[0]
        == 400
    )
    folder = make_folder(tmp_path / "pics", ["a.png"])
    body = {"source": "folder", "path": str(folder), "name": "pics"}
    assert post_json(workbench.base, "/build/frames/import", body)[0] == 200
    assert post_json(workbench.base, "/build/frames/import", body)[0] == 409


def test_a_video_import_reports_progress_and_can_be_stopped(tmp_path):
    import pytest

    from asset_workbench.studio import Stopped, Studio

    video = make_video(tmp_path / "clip.mp4", frames=8)
    heard: list[int] = []
    studio = Studio(tmp_path / "project")

    built = studio.import_video(str(video), "clip", on_progress=heard.append)
    assert heard and heard[-1] == len(built["frames"]) == 8

    with pytest.raises(Stopped):
        studio.import_video(str(video), "other", should_stop=lambda: True)
    # Nothing of the stopped import is left: no set, no scratch folder.
    assert [p.name for p in (tmp_path / "project" / "frames").iterdir()] == ["clip"]


def test_measuring_a_set_reports_each_frame_once_and_a_held_set_reports_nothing(tmp_path):
    from asset_workbench.studio import Studio

    folder = make_folder(tmp_path / "pics", [f"f_{i}.png" for i in range(5)])
    studio = Studio(tmp_path / "project")
    studio.import_folder(str(folder), "pics")
    studio._benches.clear()  # the import leaves nothing measured yet

    assert studio.unmeasured_frames() == 5
    heard: list[int] = []
    studio.bench(on_progress=lambda scanned, _runs: heard.append(scanned))

    assert heard and heard[-1] == 5
    assert studio.unmeasured_frames() is None
    studio.bench(on_progress=lambda *_: heard.append(-1))
    assert -1 not in heard


def test_mirroring_the_open_set_makes_a_flipped_copy_and_opens_it(workbench):
    ids = [image["id"] for image in render(workbench)[:3]]
    post_json(workbench.base, "/build/frames/build", {"render_ids": ids, "name": "deer-walk"})

    status, built = post_json(workbench.base, "/build/frames/mirror", {"name": "deer-walk-left"})
    assert status == 200
    assert built["source"]["set"] == "deer-walk" and len(built["frames"]) == 3
    state = get_json(workbench.base, "/state.json")
    assert state["build"]["active"] == "deer-walk-left"
    kinds = [e["kind"] for e in get_json(workbench.base, "/events.json")["events"]]
    assert kinds[0] == "built"

    assert (
        post_json(
            workbench.base,
            "/build/frames/mirror",
            {"name": "deer-walk-left", "source": "deer-walk"},
        )[0]
        == 409
    )
    assert (
        post_json(workbench.base, "/build/frames/mirror", {"name": "x", "flip": "sideways"})[0]
        == 400
    )
    assert (
        post_json(workbench.base, "/build/frames/mirror", {"name": "x", "source": "nope"})[0] == 404
    )


def _anchored_picks(workbench) -> None:
    """The set ``walk`` at its picks 0 and 2 of three, the second marked: a pivot, a box and a
    point."""
    folder = workbench.project.parent / "walk-source"
    folder.mkdir()
    for n in range(3):
        Image.new("RGBA", (16, 12), (40 * n, 90, 200, 255)).save(folder / f"f_{n}.png")
    status, built = post_json(
        workbench.base,
        "/build/frames/import",
        {"source": "folder", "path": str(folder), "name": "walk"},
    )
    assert status == 200, built
    status, picked = post_json(workbench.base, "/build/pick/save", {"indices": [0, 2]})
    assert status == 200, picked
    marks = {"pivot": [5, 11], "hurtbox": [2, 3, 6, 4], "points": {"hand": [12, 7]}}
    anchors.write(
        Path(picked["output"]), {"version": 1, "points": ["hand"], "frames": {"frame_002": marks}}
    )


@pytest.mark.parametrize(
    ("made", "marks"),
    [
        (
            ("duplicate", {}),
            {"pivot": [5, 11], "hurtbox": [2, 3, 6, 4], "points": {"hand": [12, 7]}},
        ),
        (
            ("mirror", {"flip": "horizontal"}),
            {"pivot": [11, 11], "hurtbox": [8, 3, 6, 4], "points": {"hand": [4, 7]}},
        ),
        (
            ("mirror", {"flip": "vertical"}),
            {"pivot": [5, 1], "hurtbox": [2, 5, 6, 4], "points": {"hand": [12, 5]}},
        ),
    ],
)
def test_a_copy_starts_from_the_version_the_set_is_at_and_carries_its_anchors(
    workbench, made, marks
):
    _anchored_picks(workbench)
    how, asked = made

    status, copy = post_json(workbench.base, f"/build/frames/{how}", {"name": "other", **asked})

    assert status == 200, copy
    came_from = {"duplicate": "copied_from", "mirror": "mirrored_from"}[how]
    assert [f[came_from] for f in copy["frames"]] == ["walk/frame_000.png", "walk/frame_002.png"]
    # The marks follow the frame, which has another name in the new set.
    kept = anchors.read(Path(copy["path"]))
    assert kept["points"] == ["hand"] and kept["frames"] == {"frame_001": marks}


def test_a_duplicate_of_the_first_frames_and_one_added_to_keep_their_own_anchors(workbench):
    _anchored_picks(workbench)
    base = workbench.base
    first = {"name": "first", "source": "walk", "current": False}
    status, whole = post_json(base, "/build/frames/duplicate", first)
    assert status == 200 and len(whole["frames"]) == 3
    assert not (Path(whole["path"]) / anchors.FILE).exists()

    own = {"frame_000": {"pivot": [1, 2]}}
    anchors.write(Path(whole["path"]), {"version": 1, "points": [], "frames": own})
    added = {"name": "first", "source": "walk", "mode": "add"}
    # The two picks are there already: the same frames, by the names they were copied under.
    status, none = post_json(base, "/build/frames/duplicate", added)
    assert (status, none["code"]) == (400, "frameset.all_present")
    post_json(base, "/build/frames/mirror", {"name": "left", "source": "walk"})
    status, joined = post_json(
        base, "/build/frames/duplicate", {"name": "first", "source": "left", "mode": "add"}
    )
    assert status == 200 and len(joined["frames"]) == 5
    kept = anchors.read(Path(joined["path"]))["frames"]
    assert kept["frame_000"] == {"pivot": [1, 2]} and kept["frame_004"]["pivot"] == [11, 11]


def test_removing_the_background_or_resizing_is_the_open_sets_next_version(workbench):
    # Sets and characters canvas 2026-11-22, A1: a take of the same set is a version of it.
    ids = [image["id"] for image in render(workbench)[:3]]
    source = Path(
        post_json(workbench.base, "/build/frames/build", {"render_ids": ids, "name": "deer-walk"})[
            1
        ]["path"]
    )
    before = {p.name: p.read_bytes() for p in source.iterdir()}

    status, keyed = post_json(
        workbench.base,
        "/build/frames/derive",
        {
            "op": "remove-background",
            "knobs": {"method": "smooth", "color": "#ffffff"},
            "indices": [0],
        },
    )
    assert status == 200, keyed
    assert keyed["name"] == "deer-walk" and keyed["id"]
    version = keyed["version"]
    assert (version["n"], version["by"], version["base"], version["mark"]) == (
        2,
        "derive",
        1,
        "nobg",
    )
    assert version["what"] == "background removed · smooth"

    status, sized = post_json(
        workbench.base,
        "/build/frames/derive",
        {"op": "resize", "size": {"width": 16, "height": 16, "resample": "nearest"}},
    )
    assert status == 200, sized
    # Made on the version before it: the background removed, resized.
    assert (sized["version"]["n"], sized["version"]["base"], sized["version"]["mark"]) == (
        3,
        2,
        "16",
    )
    assert sized["resize"]["to"] == [16, 16]
    state = get_json(workbench.base, "/build/state.json")
    assert state["versions"]["current"] == 3 and state["versions"]["edit_base"] == 3
    assert state["stages"]["pack"]["count"] == 3
    built = get_json(workbench.base, "/state.json")["build"]
    assert built["active"] == "deer-walk"
    assert [s["name"] for s in built["sets"]] == ["deer-walk"]
    assert {p.name: p.read_bytes() for p in source.iterdir()} == before
    assert get_json(workbench.base, "/events.json")["events"][0]["mode"] == "version"


def test_frames_are_put_in_an_order_and_placed_as_a_version_or_a_new_set(workbench):
    ids = [image["id"] for image in render(workbench)[:3]]
    post_json(workbench.base, "/build/frames/build", {"render_ids": ids, "name": "deer-hurt"})
    order = {"op": "sequence", "sequence": {"frames": "2,0,2"}}
    status, played = post_json(workbench.base, "/build/frames/derive", order)
    assert status == 200, played
    version = played["version"]
    assert (version["n"], version["count"], version["mark"]) == (2, 3, "sequence")
    assert version["what"] == "sequenced · 3 frames · 2,0,2"

    # The sample renders are one pixel; the box reaches past them and what lies there is clear.
    box = {"op": "place", "place": {"size": [8, 6], "at": [[0, 0], [-1, -1], [-2, 0]]}}
    status, placed = post_json(workbench.base, "/build/frames/derive", box)
    assert status == 200, placed
    assert placed["version"]["what"] == "placed · 8x6 at 3 places"
    made_of = sorted(Path(placed["path"]).glob("*.png"))
    assert [Image.open(path).size for path in made_of] == [(8, 6)] * 3

    flat = {"op": "warp", "warp": {"floor": [3, 2], "tile": [64, 32]}, "into": "set"}
    status, laid = post_json(workbench.base, "/build/frames/derive", flat)
    assert status == 200, laid
    assert laid["name"] == "deer-hurt-warp" and laid["source"]["set"] == "deer-hurt"
    made_of = sorted(Path(laid["path"]).glob("*.png"))
    assert {Image.open(path).size for path in made_of} == {(160, 80)}
    status, answer = post_json(workbench.base, "/build/frames/open", {"name": "deer-hurt"})
    assert status == 200, answer

    status, made = post_json(workbench.base, "/build/frames/derive", {**order, "into": "set"})
    assert status == 200, made
    assert made["name"] == "deer-hurt-sequence" and made["source"]["set"] == "deer-hurt"
    # The new set names its frames itself; each says which of the source's frames it was.
    froms = [Path(frame["derived_from"]).stem.split("_", 1)[0] for frame in made["frames"]]
    assert froms == ["002", "000", "002"]

    for bad, code in (
        ({"op": "sequence", "sequence": {"frames": "3"}}, "sequence.no_frame"),
        ({"op": "sequence"}, "edit.op_needs"),
        ({"op": "place", "place": {"size": [8, 6], "at": [[0, 0], [0, 0]]}}, "place.count"),
        ({"op": "warp"}, "edit.op_needs"),
        ({"op": "warp", "warp": {"floor": [1, 1]}}, "warp.no_tile"),
    ):
        status, refused = post_json(workbench.base, "/build/frames/derive", bad)
        assert (status, refused["code"]) == (400, code)


def test_removing_the_background_into_a_set_makes_a_new_set_from_the_open_one(workbench):
    ids = [image["id"] for image in render(workbench)[:3]]
    source = Path(
        post_json(workbench.base, "/build/frames/build", {"render_ids": ids, "name": "deer-walk"})[
            1
        ]["path"]
    )
    before = {p.name: p.read_bytes() for p in source.iterdir()}

    status, keyed = post_json(
        workbench.base,
        "/build/frames/derive",
        {
            "op": "remove-background",
            "knobs": {"method": "smooth", "color": "#ffffff"},
            "indices": [0],
            "into": "set",
        },
    )
    assert status == 200, keyed
    assert keyed["name"] == "deer-walk-nobg" and keyed["version"] is None
    assert keyed["source"] == {"kind": "remove-background", "set": "deer-walk", "method": "smooth"}
    assert get_json(workbench.base, "/state.json")["build"]["active"] == "deer-walk-nobg"

    status, sized = post_json(
        workbench.base,
        "/build/frames/derive",
        {
            "op": "resize",
            "size": {"width": 16, "height": 16, "resample": "nearest"},
            "into": "set",
            "name": "deer small",
        },
    )
    assert status == 200, sized
    # Made from the set open then: the one the background was removed from, named as asked.
    assert sized["name"] == "deer small" and sized["source"]["set"] == "deer-walk-nobg"
    assert {tuple(f["size"]) for f in sized["frames"]} == {(16, 16)}
    assert sized["resize"]["to"] == [16, 16]
    assert {p.name: p.read_bytes() for p in source.iterdir()} == before

    history = get_json(workbench.base, "/lineage.json?kind=frameset&id=deer%20small")
    assert "resized from" in json.dumps(history)
    rows = {s["name"]: s for s in get_json(workbench.base, "/build/frames/sets")["sets"]}
    assert rows["deer small"]["made_from_set"] == rows["deer-walk-nobg"]["id"]
    assert rows["deer small"]["made_from_version"] == 1

    assert post_json(workbench.base, "/build/frames/derive", {"op": "blur"})[0] == 400
    assert post_json(workbench.base, "/build/frames/derive", {"op": "resize"})[0] == 400
    status, taken = post_json(
        workbench.base,
        "/build/frames/derive",
        {"op": "resize", "size": {"width": 8}, "into": "set", "name": "deer-walk-nobg"},
    )
    assert (status, taken["code"]) == (409, "frameset.exists")
    status, odd = post_json(
        workbench.base, "/build/frames/derive", {"op": "resize", "size": {"width": 8}, "into": "x"}
    )
    assert (status, odd["code"]) == (400, "frameset.into_unknown")


def test_the_hand_work_alone_makes_a_new_set_named_after_the_open_one(workbench):
    ids = [image["id"] for image in render(workbench)[:2]]
    made = post_json(
        workbench.base, "/build/frames/build", {"render_ids": ids, "name": "deer-walk"}
    )[1]
    before = {p.name: p.read_bytes() for p in Path(made["path"]).iterdir()}

    status, edited = post_json(
        workbench.base, "/build/frames/derive", {"op": "edit", "frames": {}, "into": "set"}
    )

    assert status == 200, edited
    assert edited["name"] == "deer-walk-edit" and edited["version"] is None
    assert edited["source"] == {"kind": "edit", "set": "deer-walk", "what": "by hand"}
    assert len(edited["frames"]) == 2
    assert {p.name: p.read_bytes() for p in Path(made["path"]).iterdir()} == before
    history = get_json(workbench.base, "/lineage.json?kind=frameset&id=deer-walk-edit")
    assert "edited from" in json.dumps(history)


def test_normalising_into_a_set_makes_a_new_set_at_one_character_height(workbench):
    ids = [image["id"] for image in render(workbench)[:3]]
    source = Path(
        post_json(workbench.base, "/build/frames/build", {"render_ids": ids, "name": "deer-walk"})[
            1
        ]["path"]
    )
    before = {p.name: p.read_bytes() for p in source.iterdir()}

    status, survey = post_json(
        workbench.base, "/build/edit/size", {"normalise": {"target": 12, "flag": 5}}
    )
    assert status == 200, survey
    assert survey["target"] == 12 and len(survey["scales"]) == 3 and survey["cell"]

    status, made = post_json(
        workbench.base,
        "/build/frames/derive",
        {
            "op": "normalise",
            "normalise": {"target": 12, "flag": 5, "force": [0]},
            "into": "set",
        },
    )
    assert status == 200, made
    assert made["name"] == "deer-walk-h12"
    assert made["source"] == {"kind": "normalise", "set": "deer-walk", "height": "12 px"}
    assert made["resize"] is None
    assert made["normalise"]["median"] == 12 and len(made["normalise"]["frames"]) == 3
    assert get_json(workbench.base, "/state.json")["build"]["active"] == "deer-walk-h12"
    assert {p.name: p.read_bytes() for p in source.iterdir()} == before
    assert "normalised from" in json.dumps(
        get_json(workbench.base, "/lineage.json?kind=frameset&id=deer-walk-h12")
    )

    assert post_json(workbench.base, "/build/frames/derive", {"op": "normalise"})[0] == 400
    assert (
        post_json(
            workbench.base,
            "/build/frames/derive",
            {"op": "normalise", "normalise": {"anchor": "side"}},
        )[0]
        == 400
    )


def test_replacing_a_set_drops_the_versions_and_cutouts_of_the_old_one(workbench):
    ids = [image["id"] for image in render(workbench)[:3]]
    post_json(workbench.base, "/build/frames/build", {"render_ids": ids, "name": "deer-walk"})
    assert post_json(workbench.base, "/build/pick/save", {"indices": [0, 1]})[0] == 200
    assert post_json(workbench.base, "/build/edit/save", {"frames": {}})[0] == 200
    out = workbench.project / "out"
    assert (out / "versions" / "deer-walk").is_dir() and (out / "cutouts" / "deer-walk").is_dir()

    status, _ = post_json(
        workbench.base,
        "/build/frames/build",
        {"render_ids": ids[:2], "name": "deer-walk", "mode": "replace"},
    )

    assert status == 200
    assert (
        not (out / "versions" / "deer-walk").exists()
        and not (out / "cutouts" / "deer-walk").exists()
    )
    assert get_json(workbench.base, "/build/pick/frames.json")["count"] == 2


def test_deriving_from_picks_says_so_and_a_stale_page_is_refused(workbench):
    ids = [image["id"] for image in render(workbench)[:3]]
    post_json(workbench.base, "/build/frames/build", {"render_ids": ids, "name": "deer-walk"})
    assert post_json(workbench.base, "/build/pick/save", {"indices": [0, 1]})[0] == 200
    opened_with = get_json(workbench.base, "/build/state.json")["stages"]["edit"]["revision"]

    status, built = post_json(
        workbench.base,
        "/build/frames/derive",
        {"op": "resize", "size": {"width": 8}, "revision": opened_with, "into": "set"},
    )
    assert status == 200 and len(built["frames"]) == 2
    assert built["notes"] == ["made from the 2 picked frames of deer-walk, not all 3"]

    # The page opened on deer-walk before the other set was made: it is not that set any more.
    post_json(workbench.base, "/build/frames/open", {"name": "deer-walk"})
    status, body = post_json(
        workbench.base,
        "/build/frames/derive",
        {"op": "resize", "size": {"width": 8}, "revision": "0123456789ab"},
    )
    assert status == 409 and "have changed since this page opened" in body["message"]


def test_picks_and_a_sheet_of_a_page_on_another_set_are_refused(workbench):
    ids = [image["id"] for image in render(workbench)[:3]]
    base = workbench.base
    post_json(base, "/build/frames/build", {"render_ids": ids, "name": "deer"})
    assert post_json(base, "/build/pack/save", {"mode": "grid"})[0] == 200
    page = get_json(base, "/build/state.json")["stages"]
    post_json(base, "/build/frames/build", {"render_ids": ids[:2], "name": "fox"})
    # Fox has a sheet of its own while the late writes of deer's page arrive, else they are
    # refused for want of one; it goes again below.
    assert post_json(base, "/build/pack/save", {"mode": "grid"})[0] == 200
    sheet = workbench.project / "out" / "sheets" / "fox.png"
    atlas = sheet.with_suffix(".json").read_bytes()

    sheets = page["animate"]["revision"]
    scene = page["compose"]["revision"]
    for path, body in [
        ("/build/pick/save", {"indices": [0], "revision": page["pick"]["revision"]}),
        ("/build/pack/save", {"mode": "grid", "revision": page["pack"]["revision"]}),
        ("/build/animate/save", {"name": "walk", "knobs": {"fps": 8}, "revision": sheets}),
        ("/build/animate/order", {"names": [], "revision": sheets}),
        ("/build/animate/remove", {"name": "walk", "revision": sheets}),
        ("/build/animate/export", {"name": "walk", "revision": sheets}),
        ("/build/layers/make-set", {"name": "deer-layered", "revision": scene}),
    ]:
        status, refused = post_json(base, path, body)
        assert status == 409 and refused["code"] == "conflict.stale", (path, refused)
    status, refused = put_json(base, "/build/compose/layers", {"layers": [], "revision": scene})
    assert status == 409 and refused["code"] == "conflict.stale", refused
    assert sheet.with_suffix(".json").read_bytes() == atlas
    sheet.unlink()
    sheet.with_suffix(".json").unlink()

    now = get_json(base, "/build/state.json")["stages"]
    saved = {"mode": "grid", "revision": now["pack"]["revision"], "sheet": "fox"}
    assert post_json(base, "/build/pack/save", saved)[0] == 200
    picks = {"indices": [0], "revision": now["pick"]["revision"]}
    assert post_json(base, "/build/pick/save", picks)[0] == 200


def test_duplicating_the_open_set_copies_its_frames_and_opens_the_copy(workbench):
    ids = [image["id"] for image in render(workbench)[:3]]
    source = Path(
        post_json(workbench.base, "/build/frames/build", {"render_ids": ids, "name": "deer-walk"})[
            1
        ]["path"]
    )

    status, copy = post_json(workbench.base, "/build/frames/duplicate", {"name": "deer-walk-copy"})

    assert status == 200
    assert copy["source"] == {"kind": "copy", "set": "deer-walk"}
    assert [f["render_id"] for f in copy["frames"]] == ids
    assert [p.read_bytes() for p in sorted(Path(copy["path"]).glob("frame_*.png"))] == [
        p.read_bytes() for p in sorted(source.glob("frame_*.png"))
    ]
    assert get_json(workbench.base, "/state.json")["build"]["active"] == "deer-walk-copy"
    assert (
        post_json(
            workbench.base,
            "/build/frames/duplicate",
            {"name": "deer-walk-copy", "source": "deer-walk"},
        )[0]
        == 409
    )
    assert (
        post_json(workbench.base, "/build/frames/duplicate", {"name": "x", "source": "nope"})[0]
        == 404
    )


def test_a_set_s_picks_copied_into_a_taken_name_replace_it_or_are_added_to_it(workbench):
    ids = [image["id"] for image in render(workbench)[:3]]
    post_json(workbench.base, "/build/frames/build", {"render_ids": ids, "name": "deer-walk"})
    post_json(workbench.base, "/build/frames/build", {"render_ids": ids, "name": "read"})
    assert post_json(workbench.base, "/build/pick/save", {"indices": [0, 2]})[0] == 200
    body = {"name": "deer-walk", "source": "read", "current": True}

    status, refused = post_json(workbench.base, "/build/frames/duplicate", body)
    assert status == 409 and refused["code"] == "frameset.exists", refused
    status, replaced = post_json(
        workbench.base, "/build/frames/duplicate", {**body, "mode": "replace"}
    )
    # The picked frames, each with what its frame recorded.
    assert status == 200 and [f["render_id"] for f in replaced["frames"]] == [ids[0], ids[2]]
    status, added = post_json(workbench.base, "/build/frames/duplicate", {**body, "mode": "add"})
    assert status == 400 and added["code"] == "frameset.all_present", added
    post_json(workbench.base, "/build/frames/open", {"name": "read"})
    assert post_json(workbench.base, "/build/pick/save", {"indices": [1]})[0] == 200
    status, added = post_json(workbench.base, "/build/frames/duplicate", {**body, "mode": "add"})
    assert status == 200 and [f["render_id"] for f in added["frames"]] == [ids[0], ids[2], ids[1]]


def test_removing_a_set_deletes_its_frames_and_what_the_stages_built_from_them(workbench):
    ids = [image["id"] for image in render(workbench)[:3]]
    post_json(workbench.base, "/build/frames/build", {"render_ids": ids, "name": "deer-walk"})
    post_json(workbench.base, "/build/frames/build", {"render_ids": ids[:2], "name": "other"})
    post_json(workbench.base, "/build/frames/open", {"name": "deer-walk"})
    assert post_json(workbench.base, "/build/pick/save", {"indices": [0, 1]})[0] == 200
    assert post_json(workbench.base, "/build/edit/save", {"frames": {}})[0] == 200
    assert post_json(workbench.base, "/build/pack/save", {"mode": "grid", "columns": 2})[0] == 200
    assert save_animation(workbench.base)[0] == 200
    out = workbench.project / "out"

    found = get_json(workbench.base, "/build/frames/footprint?name=deer-walk")
    assert (
        found["frames"],
        found["versions"],
        found["cutouts"],
        found["sheets"],
        found["animations"],
    ) == (3, 2, 2, 1, 1)

    status, removed = post_json(workbench.base, "/build/frames/sets/deer-walk", {}, method="DELETE")

    assert status == 200
    assert removed["active"] == "other"
    assert [s["name"] for s in removed["sets"]] == ["other"]
    assert not (workbench.project / "frames" / "deer-walk").exists()
    assert (
        not (out / "versions" / "deer-walk").exists()
        and not (out / "cutouts" / "deer-walk").exists()
    )
    assert not (out / "sheets" / "deer-walk.png").exists()
    assert not list((out / "anims").glob("deer-walk.*"))
    assert get_json(workbench.base, "/state.json")["build"]["active"] == "other"
    assert get_json(workbench.base, "/events.json")["events"][0]["kind"] == "removed"


def test_removing_a_set_leaves_the_sets_made_from_it_working(workbench):
    ids = [image["id"] for image in render(workbench)[:3]]
    post_json(workbench.base, "/build/frames/build", {"render_ids": ids, "name": "deer-walk"})
    post_json(
        workbench.base,
        "/build/frames/derive",
        {"op": "resize", "size": {"width": 16, "height": 16}, "into": "set"},
    )
    assert get_json(workbench.base, "/build/frames/footprint?name=deer-walk")["made_from"] == [
        "deer-walk-16"
    ]

    assert post_json(workbench.base, "/build/frames/sets/deer-walk", {}, method="DELETE")[0] == 200

    sets = get_json(workbench.base, "/build/frames/sets")
    assert sets["active"] == "deer-walk-16"
    assert sets["sets"][0]["from"] == "deer-walk" and sets["sets"][0]["count"] == 3
    assert get_json(workbench.base, "/build/pick/frames.json")["count"] == 3


def test_removing_the_last_set_leaves_none_open_and_an_unknown_one_is_a_404(workbench):
    ids = [image["id"] for image in render(workbench)[:2]]
    post_json(workbench.base, "/build/frames/build", {"render_ids": ids, "name": "deer-walk"})

    assert post_json(workbench.base, "/build/frames/sets/nope", {}, method="DELETE")[0] == 404
    assert get_json(workbench.base, "/build/frames/footprint?name=deer-walk")["frames"] == 2
    status, removed = post_json(workbench.base, "/build/frames/sets/deer-walk", {}, method="DELETE")

    assert status == 200 and removed["active"] is None and removed["sets"] == []
    assert get_json(workbench.base, "/state.json")["build"] == {
        "sets": [],
        "active": None,
        "sheet": None,
    }
    assert not list((workbench.project / "frames").glob("deer-walk*"))


def test_only_a_set_taken_in_bulk_with_nothing_picked_waits_for_a_pick(workbench, tmp_path):
    """The compose badge counts `waits_for_pick`. It once counted every set with no `picked`
    event among the latest 50, so sets made from another counted forever."""
    from PIL import Image

    folder = tmp_path / "walk-source"
    folder.mkdir()
    for i in range(4):
        Image.new("RGB", (8, 8), (40 * i, 80, 40)).save(folder / f"f_{i}.png")
    ids = [image["id"] for image in render(workbench)[:2]]
    post_json(workbench.base, "/build/frames/build", {"render_ids": ids, "name": "from-renders"})
    body = {"source": "folder", "path": str(folder), "name": "walk"}
    assert post_json(workbench.base, "/build/frames/import", body)[0] == 200
    post_json(workbench.base, "/build/frames/duplicate", {"name": "walk-copy", "source": "walk"})

    def waiting():
        sets = get_json(workbench.base, "/state.json")["build"]["sets"]
        return {s["name"]: (s["kind"], s["waits_for_pick"]) for s in sets}

    assert waiting() == {
        "from-renders": ("renders", True),
        "walk": ("folder", True),
        "walk-copy": ("copy", False),
    }
    assert get_json(workbench.base, "/build/frames/sets")["sets"][0]["waits_for_pick"] is False

    post_json(workbench.base, "/build/frames/open", {"name": "walk"})
    assert post_json(workbench.base, "/build/pick/save", {"indices": [0, 2]})[0] == 200
    # Work that went on without a pick (cut out straight from the frames) does not wait either.
    cut = workbench.project / "out" / "cutouts" / "from-renders"
    cut.mkdir(parents=True)
    Image.new("RGBA", (8, 8)).save(cut / "f_0.png")

    assert waiting()["walk"] == ("folder", False)
    listed = get_json(workbench.base, "/build/frames/sets")["sets"]
    assert not any(s["waits_for_pick"] for s in listed)


def _stages(workbench) -> dict:
    return get_json(workbench.base, "/build/state.json")["stages"]


def test_every_save_is_a_version_and_going_back_only_switches(workbench):
    """Picks, an edit save and picks again are versions 2 to 4; the stages read the current one
    however they are built (a restart, frames added), and going back switches to it: no version
    is made, and the next save is the newest plus one, made from the one gone back to."""
    ids = [image["id"] for image in render(workbench)[:4]]
    post_json(workbench.base, "/build/frames/build", {"render_ids": ids[:3], "name": "deer-walk"})
    assert post_json(workbench.base, "/build/pick/save", {"indices": [0, 1]})[0] == 200
    assert post_json(workbench.base, "/build/edit/save", {"frames": {}})[0] == 200
    assert post_json(workbench.base, "/build/pick/save", {"indices": [1]})[0] == 200
    versions = workbench.project / "out" / "versions" / "deer-walk"
    state = get_json(workbench.base, "/build/state.json")
    assert state["versions"]["current"] == 4
    assert [v["by"] for v in state["versions"]["versions"]] == ["pick", "edit", "pick", "import"]
    assert state["stages"]["pack"]["input"] == str(versions / "4")
    assert state["stages"]["pack"]["count"] == 1

    # A frame added to the set drops the stages held for it: they are built from the disk again.
    added = {"render_ids": ids[3:], "name": "deer-walk", "mode": "add"}
    assert post_json(workbench.base, "/build/frames/build", added)[0] == 200
    assert _stages(workbench)["pack"]["input"] == str(versions / "4")

    status, back = post_json(workbench.base, "/build/versions/3/current", {})
    assert status == 200 and back["current"] == 3 and back["made"]["n"] == 3
    assert [v["n"] for v in back["versions"]] == [4, 3, 2, 1]
    assert _stages(workbench)["pack"]["count"] == 2
    # Back to an edit save: edit works on what it was made on.
    assert _stages(workbench)["edit"]["input"] == str(versions / "2")

    for n in (2, 3, 2):
        assert post_json(workbench.base, f"/build/versions/{n}/current", {})[0] == 200
    held = get_json(workbench.base, "/build/versions.json")
    assert held["current"] == 2 and [v["n"] for v in held["versions"]] == [4, 3, 2, 1]
    assert sorted(p.name for p in versions.iterdir() if p.is_dir()) == ["2", "3", "4"]
    assert _stages(workbench)["edit"]["input"] == str(versions / "2")

    # Edit's cutouts are there from its first save: this one is a version too, so nothing is asked.
    saved = post_json(workbench.base, "/build/edit/save", {"frames": {}})
    assert saved[0] == 200
    held = get_json(workbench.base, "/build/versions.json")
    assert held["current"] == 5 and [v["n"] for v in held["versions"]] == [5, 4, 3, 2, 1]
    assert held["versions"][0]["by"] == "edit" and held["versions"][0]["base"] == 2
    assert held["versions"][0]["count"] == 2


def _files(folder: Path) -> dict[str, bytes]:
    return {path.name: path.read_bytes() for path in sorted(folder.iterdir()) if path.is_file()}


def _pixels(folder: Path) -> dict[str, bytes]:
    from PIL import Image

    return {path.name: Image.open(path).tobytes() for path in sorted(folder.glob("*.png"))}


def test_every_edit_save_is_a_new_version_and_an_older_one_saved_again_is_itself(
    workbench, tmp_path
):
    """Reported 2026-11-23: saving v2, v3 and v4 from edit (its background removal saved as the
    next version) made the older ones show as the newest. Each stays as it was saved on disk, and
    switched back to, edit holds that version's work, so saving it again makes it again."""
    folder = make_folder(tmp_path / "pics", ["f_1.png", "f_2.png", "f_3.png"])
    body = {"source": "folder", "path": str(folder), "name": "deer-walk"}
    assert post_json(workbench.base, "/build/frames/import", body)[0] == 200
    key = {"source": {"op": "remove-background", "knobs": {"method": "pixel"}}, "layers": []}
    made = {"op": "remove-background", "knobs": {"method": "pixel"}}
    numbers = []
    for index in range(3):
        body = {"frames": {str(index): key}, "made": made}
        status, saved = post_json(workbench.base, "/build/edit/save", body)
        assert status == 200
        numbers.append(saved["version"]["n"])
    versions = workbench.project / "out" / "versions" / "deer-walk"
    as_saved = {n: _files(versions / str(n)) for n in numbers}
    assert numbers == [2, 3, 4] and len({str(_pixels(versions / str(n))) for n in numbers}) == 3

    for n in numbers:
        assert post_json(workbench.base, f"/build/versions/{n}/current", {})[0] == 200
        again = post_json(workbench.base, "/build/edit/save", {"frames": {}})
        assert _pixels(versions / str(again[1]["version"]["n"])) == _pixels(versions / str(n))

    assert {n: _files(versions / str(n)) for n in numbers} == as_saved


def test_the_footprint_counts_the_frames_edit_keeps_hand_work_for(workbench):
    import base64
    import io

    from PIL import Image

    ids = [image["id"] for image in render(workbench)[:3]]
    post_json(workbench.base, "/build/frames/build", {"render_ids": ids, "name": "deer-walk"})
    assert get_json(workbench.base, "/build/frames/footprint?name=deer-walk")["hand_work"] == 0
    assert post_json(workbench.base, "/build/pick/save", {"indices": [0, 1]})[0] == 200
    picked = sorted((workbench.project / "out" / "versions" / "deer-walk" / "2").glob("*.png"))
    with Image.open(picked[0]) as frame:
        mask = Image.new("RGBA", frame.size, (255, 255, 255, 255))
    held = io.BytesIO()
    mask.save(held, "PNG")
    url = "data:image/png;base64," + base64.b64encode(held.getvalue()).decode()

    kept = post_json(workbench.base, "/build/edit/work", {"frames": {"0": {"mask": url}}})

    assert kept[0] == 200, kept
    found = get_json(workbench.base, "/build/frames/footprint?name=deer-walk")
    assert (found["versions"], found["cutouts"], found["hand_work"]) == (1, 0, 1)
