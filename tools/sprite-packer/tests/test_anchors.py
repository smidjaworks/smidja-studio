"""Anchors: the file beside the frames, its checks, and what the atlas carries out of it."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from conftest import run_cli
from PIL import Image

from sprite_packer import anchors
from sprite_packer.anchors import AnchorError
from sprite_packer.sheet import write_sheet

SIZE = (32, 48)
SIZES = {"walk_0": SIZE, "walk_1": SIZE, "walk_2": SIZE}


@pytest.fixture()
def frames(tmp_path: Path) -> Path:
    folder = tmp_path / "walk"
    folder.mkdir()
    for index in range(3):
        image = Image.new("RGBA", SIZE, (0, 0, 0, 0))
        image.paste((200, 30, 30, 255), (8, 10, 24, 44))
        image.save(folder / f"walk_{index}.png")
    return folder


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


@pytest.mark.parametrize("value", [float("nan"), float("inf"), float("-inf")])
def test_a_mark_that_is_not_a_finite_number_is_refused_as_not_whole(value):
    with pytest.raises(AnchorError) as raised:
        anchors.clean({"frames": {"walk_0": {"pivot": [value, 4]}}}, SIZES)
    assert raised.value.code == "anchors.not_whole"


@pytest.mark.parametrize("marked", [[1], "walk_0", 3])
def test_frames_that_are_not_an_object_are_refused_with_a_code(marked):
    with pytest.raises(AnchorError) as raised:
        anchors.clean({"frames": marked}, SIZES)
    assert raised.value.code == "edit.anchors_frames_not_object"


def test_a_frames_point_names_are_normalised_as_the_sets_are():
    document = anchors.clean(
        {"points": ["Hand"], "frames": {"walk_0": {"points": {" HAND ": [2, 3]}}}}, SIZES
    )
    assert document["frames"]["walk_0"]["points"] == {"hand": [2, 3]}


def test_a_complaint_carries_its_code_and_the_values_its_sentence_is_built_from():
    with pytest.raises(AnchorError) as raised:
        anchors.clean({"frames": {"walk_0": {"pivot": [40, 4]}}}, SIZES)
    error = raised.value
    assert error.code == "anchors.point_outside"
    assert error.params == {"field": "walk_0 pivot", "x": 40, "y": 4, "width": 32, "height": 48}
    assert error.template.format(**error.params) == str(error)


def test_every_frame_gets_a_pivot_and_the_first_anchored_frame_fills_the_rest():
    document = {"frames": {"walk_1": {"pivot": [10, 40], "hurtbox": [8, 10, 5, 30]}}}
    data = anchors.frame_data(document, [(stem, SIZE) for stem in SIZES])

    assert data["walk_1"]["pivot"] == [10, 40]
    assert data["walk_0"] == data["walk_2"] == data["walk_1"]
    assert data["walk_0"] is not data["walk_1"]


def test_an_unmarked_frame_of_another_size_pivots_at_its_own_bottom_centre():
    document = {"frames": {"a": {"pivot": [10, 40], "hurtbox": [8, 10, 5, 30]}}}
    data = anchors.frame_data(document, [("a", SIZE), ("b", (20, 24)), ("c", SIZE)])

    assert data["b"] == {"pivot": [10, 24]}
    assert data["c"] == data["a"]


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


def test_the_atlas_data_carries_a_shape_as_it_was_drawn():
    shape = {"shape": "polygon", "points": [[10, 10], [30, 12], [28, 30]]}
    document = anchors.clean({"frames": {"walk_0": {"hitbox": shape}}}, SIZES)
    data = anchors.frame_data(document, [("walk_0", SIZE), ("walk_1", SIZE)])
    assert data["walk_0"]["hitbox"] == shape
    assert data["walk_1"]["hitbox"] == shape  # the first anchored frame fills the rest
    assert data["walk_1"]["hitbox"] is not data["walk_0"]["hitbox"]


# --- packing ------------------------------------------------------------------------------------


def _mark(frames: Path) -> None:
    anchors.write(
        frames,
        anchors.clean(
            {"frames": {"walk_0": {"pivot": [16, 44], "hurtbox": [8, 10, 16, 34]}}}, SIZES
        ),
    )


def test_write_sheet_carries_the_folders_anchors_with_a_pivot_on_every_frame(frames, tmp_path):
    _mark(frames)
    atlas = write_sheet(frames, tmp_path / "walk.png", anchors=True, trim=True)

    assert [f["data"]["pivot"] for f in atlas["frames"]] == [[16, 44]] * 3
    assert atlas["frames"][2]["data"]["hurtbox"] == [8, 10, 16, 34]


def test_write_sheet_refuses_anchors_with_pixel_snap(frames, tmp_path):
    with pytest.raises(ValueError, match="pixel snap"):
        write_sheet(frames, tmp_path / "walk.png", anchors=True, pixel_size=2)


def test_write_sheet_checks_a_hand_written_anchors_file(frames, tmp_path):
    (frames / anchors.FILE).write_text(
        json.dumps({"points": [], "frames": {"walk_0": {"pivot": [99, 1]}}}), encoding="utf-8"
    )
    with pytest.raises(AnchorError, match="outside"):
        write_sheet(frames, tmp_path / "walk.png", anchors=True)
    (frames / anchors.FILE).write_text("{not json", encoding="utf-8")
    with pytest.raises(ValueError, match="not JSON"):
        write_sheet(frames, tmp_path / "walk.png", anchors=True)


def test_write_sheet_leaves_out_marks_for_frames_it_does_not_pack(frames, tmp_path):
    (frames / anchors.FILE).write_text(
        json.dumps({"frames": {"gone": {"pivot": [99, 1]}, "walk_1": {"pivot": [3, 4]}}}),
        encoding="utf-8",
    )
    atlas = write_sheet(frames, tmp_path / "walk.png", anchors=True)
    assert [f["data"]["pivot"] for f in atlas["frames"]] == [[3, 4]] * 3


def test_write_sheet_refuses_anchors_with_recursive(frames, tmp_path):
    with pytest.raises(ValueError, match="recursively"):
        write_sheet(frames, tmp_path / "walk.png", anchors=True, recursive=True)


def test_the_cli_refuses_anchors_with_recursive_and_packs_with_no_anchors(frames, tmp_path):
    _mark(frames)
    refused = run_cli(frames, "-o", tmp_path / "a.png", "--recursive")
    packed = run_cli(frames, "-o", tmp_path / "b.png", "--recursive", "--no-anchors")

    assert refused.returncode == 2
    assert "--no-anchors" in refused.stderr
    assert packed.returncode == 0, packed.stderr


def test_the_cli_refuses_a_mark_that_does_not_fit(frames, tmp_path):
    (frames / anchors.FILE).write_text(
        json.dumps({"frames": {"walk_0": {"pivot": [99, 1]}}}), encoding="utf-8"
    )
    result = run_cli(frames, "-o", tmp_path / "a.png")

    assert result.returncode == 1
    assert "outside" in result.stderr
    assert not (tmp_path / "a.png").exists()


def test_the_cli_carries_anchors_json_into_the_atlas(frames, tmp_path):
    _mark(frames)
    out = tmp_path / "walk.png"
    result = run_cli(frames, "-o", out)

    assert result.returncode == 0, result.stderr
    atlas = json.loads(out.with_suffix(".json").read_text(encoding="utf-8"))
    assert atlas["frames"][0]["data"]["pivot"] == [16, 44]
    assert "anchors: carried" in result.stderr


def test_the_cli_leaves_anchors_out_when_asked_or_when_snapping(frames, tmp_path):
    _mark(frames)
    asked = run_cli(frames, "-o", tmp_path / "a.png", "--no-anchors")
    snapped = run_cli(frames, "-o", tmp_path / "b.png", "--pixel-snap", "2")

    assert asked.returncode == 0 and snapped.returncode == 0, asked.stderr + snapped.stderr
    for name in ("a.json", "b.json"):
        atlas = json.loads((tmp_path / name).read_text(encoding="utf-8"))
        assert all("data" not in f for f in atlas["frames"])
    assert "left out" not in asked.stderr
    assert "anchors.json left out" in snapped.stderr


def test_a_folder_without_anchors_packs_as_before(frames, tmp_path):
    out = tmp_path / "walk.png"
    assert run_cli(frames, "-o", out).returncode == 0
    atlas = json.loads(out.with_suffix(".json").read_text(encoding="utf-8"))
    assert all("data" not in f for f in atlas["frames"])


def test_moved_marks_follow_a_crop_and_a_scale_and_what_leaves_the_frame_goes():
    document = {
        "points": ["hand", "head"],
        "frames": {
            "walk_0": {
                "pivot": [16, 44],
                "hurtbox": [8, 10, 16, 34],
                "hitbox": {"shape": "ellipse", "box": [0, 0, 6, 6]},
                "points": {"hand": [20, 20], "head": [2, 2]},
            },
            "walk_1": {"pivot": [16, 44]},
        },
    }
    # walk_0 cut to the box at 8, 8 and kept at 16×40; walk_1 untouched.
    sizes = {"walk_0": (16, 40), "walk_1": SIZE}
    moved = anchors.moved(document, {"walk_0": (1.0, 1.0, -8.0, -8.0)}, sizes)

    assert moved["frames"]["walk_0"] == {
        "pivot": [8, 36],
        "hurtbox": [0, 2, 16, 34],
        "points": {"hand": [12, 12]},
    }
    assert moved["frames"]["walk_1"] == {"pivot": [16, 44]}


def test_moved_marks_scale_with_the_frame():
    document = {"points": [], "frames": {"walk_0": {"pivot": [16, 44], "hurtbox": [8, 10, 16, 34]}}}
    moved = anchors.moved(document, {"walk_0": (2.0, 2.0, -16.0, -20.0)}, {"walk_0": (64, 96)})
    assert moved["frames"]["walk_0"] == {"pivot": [16, 68], "hurtbox": [0, 0, 32, 68]}


def test_a_shared_palette_alone_keeps_the_anchors(frames, tmp_path):
    _mark(frames)
    result = run_cli(frames, "-o", tmp_path / "walk.png", "--colors", "4", "--trim")

    assert result.returncode == 0, result.stderr
    atlas = json.loads((tmp_path / "walk.json").read_text(encoding="utf-8"))
    assert [f["data"]["pivot"] for f in atlas["frames"]] == [[16, 44]] * 3
    assert "left out" not in result.stderr


def test_marks_on_a_tilted_frame_go_where_the_tilt_takes_them():
    document = {
        "points": ["hand", "far"],
        "frames": {
            "rug_0": {
                "pivot": [80, 80],
                "hurtbox": [0, 0, 80, 80],
                "hitbox": {"shape": "polygon", "points": [[0, 0], [80, 0], [80, 80]]},
                "points": {"hand": [40, 40], "far": [-80, 80]},
            }
        },
    }
    # 80x80 laid over 2 by 2 tiles of 64x32: the top left corner at the back, 64 across.
    floor = (0.8, -0.8, 64.0, 0.4, 0.4, 0.0, 0.0, 0.0, 1.0)
    moved = anchors.moved(document, {"rug_0": floor}, {"rug_0": (128, 64)})
    assert moved["frames"]["rug_0"] == {
        "pivot": [64, 64],
        "hurtbox": [0, 0, 128, 64],
        "hitbox": {"shape": "polygon", "points": [[64, 0], [128, 32], [64, 64]]},
        "points": {"hand": [64, 32]},
    }
    # With a vanishing line a point on it is nowhere, and one behind it is not brought back.
    away = (1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0125, 0.0)
    marks = {"points": ["a"], "frames": {"rug_0": {"pivot": [40, 40], "points": {"a": [40, 0]}}}}
    assert anchors.moved(marks, {"rug_0": away}, {"rug_0": (128, 128)})["frames"]["rug_0"] == {
        "pivot": [80, 80]
    }
