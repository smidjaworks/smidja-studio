"""Anchors: the file beside the frames, what edit writes into it and what pack carries out of it."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from PIL import Image

from sprite_workbench import anchors
from sprite_workbench.edit import EditStage
from sprite_workbench.pack import PackStage

SIZE = (32, 48)


@pytest.fixture()
def frames(tmp_path: Path) -> Path:
    folder = tmp_path / "walk"
    folder.mkdir()
    for index in range(3):
        image = Image.new("RGBA", SIZE, (0, 0, 0, 0))
        image.paste((200, 30, 30, 255), (8, 10, 24, 44))
        image.save(folder / f"walk_{index}.png")
    return folder


SIZES = {"walk_0": SIZE, "walk_1": SIZE, "walk_2": SIZE}


def test_a_document_is_checked_against_the_frames_and_empty_frames_go():
    document = anchors.clean(
        {
            "points": ["Hand", "head"],
            "frames": {
                "walk_0": {
                    "pivot": [16, 44],
                    "hurtbox": [8, 10, 16, 34],
                    "points": {"hand": [20, 20]},
                },
                "walk_1": {"pivot": None, "points": {}},
            },
        },
        SIZES,
    )
    assert document["points"] == ["hand", "head"]
    assert list(document["frames"]) == ["walk_0"]
    assert document["frames"]["walk_0"]["hurtbox"] == [8, 10, 16, 34]


@pytest.mark.parametrize(
    ("entry", "complaint"),
    [
        ({"pivot": [40, 4]}, "outside"),
        ({"pivot": [1.5, 4]}, "whole number"),
        ({"pivot": [1]}, "must be"),
        ({"hurtbox": [0, 0, 0, 5]}, "at least 1"),
        ({"hitbox": [20, 0, 20, 5]}, "outside"),
        ({"points": {"tail": [1, 1]}}, "does not list"),
    ],
)
def test_a_mark_that_does_not_fit_its_frame_is_refused_naming_it(entry, complaint):
    with pytest.raises(ValueError, match=complaint):
        anchors.clean({"points": ["hand"], "frames": {"walk_0": entry}}, SIZES)


def test_an_unknown_frame_or_a_bad_point_name_is_refused():
    with pytest.raises(ValueError, match="no frame ghost"):
        anchors.clean({"frames": {"ghost": {"pivot": [1, 1]}}}, SIZES)
    with pytest.raises(ValueError, match="point name"):
        anchors.clean({"points": ["2fast"]}, SIZES)


def test_every_frame_gets_a_pivot_and_the_first_anchored_frame_fills_the_rest():
    document = {"frames": {"walk_1": {"pivot": [10, 40], "hurtbox": [8, 10, 5, 30]}}}
    data = anchors.frame_data(document, [(stem, SIZE) for stem in SIZES])

    assert data["walk_1"]["pivot"] == [10, 40]
    assert data["walk_0"] == data["walk_2"] == data["walk_1"]
    assert data["walk_0"] is not data["walk_1"]


def test_a_set_with_no_anchors_pivots_at_the_bottom_centre():
    data = anchors.frame_data(anchors.empty(), [("a", (32, 48))])
    assert data == {"a": {"pivot": [16, 48]}}


def test_read_and_write_round_trip_and_an_empty_document_takes_the_file_away(tmp_path):
    document = anchors.clean({"frames": {"walk_0": {"pivot": [1, 2]}}}, SIZES)
    assert anchors.write(tmp_path, document) is True
    assert anchors.read(tmp_path) == document
    assert anchors.write(tmp_path, anchors.empty()) is False
    assert not (tmp_path / anchors.FILE).exists()
    assert anchors.read(tmp_path) == anchors.empty()


def test_a_file_that_is_not_anchors_reads_as_none(tmp_path):
    (tmp_path / anchors.FILE).write_text("[1, 2]", encoding="utf-8")
    assert anchors.read(tmp_path) == anchors.empty()
    (tmp_path / anchors.FILE).write_text("{not json", encoding="utf-8")
    assert anchors.read(tmp_path) == anchors.empty()


# --- edit ---------------------------------------------------------------------------------------


def marks(**frames):
    return {"points": ["hand"], "frames": frames}


def test_edit_saves_anchors_beside_the_cutouts_and_shows_them_again(frames, tmp_path):
    stage = EditStage(frames, output=tmp_path / "cutouts")
    summary = stage.save(
        {},
        anchors=marks(
            **{
                "0": {"pivot": [16, 44], "points": {"hand": [22, 20]}},
                "2": {"hurtbox": [8, 10, 16, 34]},
            }
        ),
    )

    assert summary["anchors"] == 2
    written = json.loads((tmp_path / "cutouts" / anchors.FILE).read_text(encoding="utf-8"))
    assert set(written["frames"]) == {"walk_0", "walk_2"}
    assert written["frames"]["walk_0"]["points"] == {"hand": [22, 20]}
    assert EditStage(frames, output=tmp_path / "cutouts").payload()["anchors"] == written


def test_a_save_that_sends_no_anchors_leaves_the_file_and_an_empty_set_removes_it(frames, tmp_path):
    stage = EditStage(frames, output=tmp_path / "cutouts")
    stage.save({}, anchors=marks(**{"0": {"pivot": [1, 1]}}))
    stage.save({}, force=True)
    assert (tmp_path / "cutouts" / anchors.FILE).is_file()

    stage.save({}, force=True, anchors={"points": [], "frames": {}})
    assert not (tmp_path / "cutouts" / anchors.FILE).exists()


def test_anchors_that_do_not_fit_stop_the_save_before_anything_is_written(frames, tmp_path):
    stage = EditStage(frames, output=tmp_path / "cutouts")
    with pytest.raises(ValueError, match="outside"):
        stage.save({}, anchors=marks(**{"0": {"pivot": [99, 1]}}))
    with pytest.raises(ValueError, match="no frame 7"):
        stage.save({}, anchors=marks(**{"7": {"pivot": [1, 1]}}))
    assert not (tmp_path / "cutouts").exists()


def test_a_resize_and_anchors_cannot_share_a_save(frames, tmp_path):
    stage = EditStage(frames, output=tmp_path / "cutouts")
    with pytest.raises(ValueError, match="save the resize first"):
        stage.save({}, size={"width": 16, "height": 16}, anchors=marks(**{"0": {"pivot": [1, 1]}}))


# --- pack ---------------------------------------------------------------------------------------


def test_pack_carries_the_anchors_into_the_atlas_with_a_pivot_for_every_frame(frames, tmp_path):
    anchors.write(
        frames,
        anchors.clean(
            {"frames": {"walk_0": {"pivot": [16, 44], "hurtbox": [8, 10, 16, 34]}}}, SIZES
        ),
    )
    stage = PackStage(frames)

    layout = stage.layout({"frame_data": True})
    assert [f["data"]["pivot"] for f in layout["frames"]] == [[16, 44]] * 3
    assert layout["frames"][2]["data"]["hurtbox"] == [8, 10, 16, 34]

    saved = stage.save({"frame_data": True}, tmp_path / "out" / "walk.png")
    on_disk = json.loads((tmp_path / "out" / "walk.json").read_text(encoding="utf-8"))
    assert on_disk["frames"] == saved["frames"]
    assert on_disk["frames"][1]["data"]["pivot"] == [16, 44]


def test_pack_without_the_switch_writes_no_frame_data(frames):
    anchors.write(frames, anchors.clean({"frames": {"walk_0": {"pivot": [16, 44]}}}, SIZES))
    assert all("data" not in f for f in PackStage(frames).layout({})["frames"])


def test_pack_says_which_frames_stand_off_the_sets_height(frames):
    short = Image.new("RGBA", SIZE, (0, 0, 0, 0))
    short.paste((200, 30, 30, 255), (8, 28, 24, 44))
    short.save(frames / "walk_1.png")

    drift = PackStage(frames).layout({"frame_data": True})["drift"]
    assert drift["median"] == 34
    assert [(f["index"], f["height"]) for f in drift["off"]] == [(1, 16)]


def test_frame_data_and_pixel_snap_cannot_share_a_pack(frames):
    with pytest.raises(ValueError, match="pixel snap"):
        PackStage(frames).layout({"frame_data": True, "pixel_snap": True, "pixel_size": 2})


def test_a_box_can_be_an_ellipse_a_capsule_or_a_polygon_and_a_rectangle_still_reads():
    document = anchors.clean(
        {
            "frames": {
                "walk_0": {
                    "hurtbox": {"shape": "capsule", "box": [8, 10, 16, 34]},
                    "hitbox": {
                        "shape": "polygon",
                        "points": [[10, 10], [30, 12], [28, 30], [12, 28]],
                    },
                },
                "walk_1": {
                    "hurtbox": {"shape": "ellipse", "box": [8, 10, 16, 34]},
                    "hitbox": [4, 4, 8, 8],
                },
            }
        },
        SIZES,
    )
    assert document["frames"]["walk_0"]["hurtbox"] == {"shape": "capsule", "box": [8, 10, 16, 34]}
    assert document["frames"]["walk_0"]["hitbox"]["points"][0] == [10, 10]
    assert document["frames"]["walk_1"]["hitbox"] == [4, 4, 8, 8]


@pytest.mark.parametrize(
    "hitbox, complaint",
    [
        ({"shape": "polygon", "points": [[0, 0], [10, 10], [10, 0], [0, 10]]}, "crosses itself"),
        ({"shape": "polygon", "points": [[0, 0], [10, 0]]}, "3 to 64 corners"),
        (
            {"shape": "polygon", "points": [[i % 30, i // 30 + (i % 2)] for i in range(65)]},
            "3 to 64 corners",
        ),
        ({"shape": "polygon", "points": [[0, 0], [5, 5], [10, 10]]}, "no area"),
        ({"shape": "polygon", "points": [[0, 0], [0, 0], [10, 10], [0, 10]]}, "same place"),
        ({"shape": "polygon", "points": [[0, 0], [40, 0], [40, 10]]}, "outside"),
        ({"shape": "ellipse", "box": [30, 0, 10, 10]}, "outside"),
        ({"shape": "star", "box": [0, 0, 4, 4]}, "unknown shape"),
        ("box", "or a shape"),
    ],
)
def test_a_shape_that_cannot_be_a_collider_is_refused(hitbox, complaint):
    with pytest.raises(ValueError, match=complaint):
        anchors.clean({"frames": {"walk_0": {"hitbox": hitbox}}}, SIZES)


def test_an_outline_may_be_concave_as_drawn():
    notch = [[0, 0], [20, 0], [20, 20], [10, 8], [0, 20]]
    document = anchors.clean(
        {"frames": {"walk_0": {"hitbox": {"shape": "polygon", "points": notch}}}}, SIZES
    )
    assert document["frames"]["walk_0"]["hitbox"]["points"] == notch


def test_the_atlas_carries_a_shape_as_it_was_drawn(frames, tmp_path):
    shape = {"shape": "polygon", "points": [[10, 10], [30, 12], [28, 30]]}
    document = anchors.clean({"frames": {"walk_0": {"hitbox": shape}}}, SIZES)
    data = anchors.frame_data(document, [("walk_0", SIZE), ("walk_1", SIZE)])
    assert data["walk_0"]["hitbox"] == shape
    assert data["walk_1"]["hitbox"] == shape  # the first anchored frame fills the rest
    assert data["walk_1"]["hitbox"] is not data["walk_0"]["hitbox"]
