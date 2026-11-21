"""Anchors in the stages: what edit writes beside the cutouts and what pack carries out of it.

The file and its checks are sprite-packer's (``sprite_packer.anchors``, tested there)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from PIL import Image

from sprite_workbench import anchors
from sprite_workbench.edit import EditStage
from sprite_workbench.pack import PackStage
from sprite_workbench.refusals import Invalid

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


@pytest.mark.parametrize("raw", [{"frames": [1]}, {"frames": "walk_0"}])
def test_anchors_whose_frames_are_not_an_object_are_refused_with_a_code(frames, tmp_path, raw):
    stage = EditStage(frames, output=tmp_path / "cutouts")
    with pytest.raises(Invalid) as raised:
        stage.save({}, anchors=raw)
    assert raised.value.code == "edit.anchors_frames_not_object"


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


# --- the facade ---------------------------------------------------------------------------------


def test_a_mark_that_does_not_fit_is_an_invalid_with_the_tools_code():
    """The checks are sprite-packer's; the workbench says their no as an Invalid, same code."""
    with pytest.raises(Invalid) as raised:
        anchors.clean({"frames": {"walk_0": {"pivot": [40, 4]}}}, SIZES)
    assert raised.value.code == "anchors.point_outside"
    assert raised.value.params["field"] == "walk_0 pivot"
    assert str(raised.value) == "walk_0 pivot 40, 4 is outside the 32×48 frame"
