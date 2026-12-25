"""Warp: a set laid on the floor or a wall as its next version, its anchors going where their pixels
went."""

from __future__ import annotations

from pathlib import Path

import pytest
from PIL import Image

from sprite_packer import anchors as anchor_marks
from sprite_workbench import operations
from sprite_workbench.chain import Workbench
from sprite_workbench.refusals import Invalid

RED, BLUE = (200, 60, 40, 255), (40, 60, 200, 255)
TILE = [120, 60]


@pytest.fixture()
def frames(tmp_path) -> Path:
    folder = tmp_path / "sign"
    folder.mkdir()
    for n in range(2):
        image = Image.new("RGBA", (80, 40), RED)
        image.paste(BLUE, (58, 8, 63, 13))  # what the hand mark sits on
        image.save(folder / f"sign_{n}.png")
    marks = {
        "sign_0": {"pivot": [40, 40], "hurtbox": [0, 0, 80, 40], "points": {"hand": [60, 10]}},
        "sign_1": {"pivot": [40, 40]},
    }
    anchor_marks.write(folder, {"points": ["hand"], "frames": marks})
    return folder


def _run(folder, tmp_path, knobs):
    stage = Workbench(folder, output_root=tmp_path / "out").edit
    images, info = operations.run(stage, "warp", None, knobs)
    anchors = operations.anchors_of(info)
    assert anchors is not None
    return images, info, anchors["frames"]


@pytest.mark.parametrize(
    "knobs, said",
    [
        ({"wall": "left", "wide": 2, "tile": TILE}, "warped · left wall, 2 wide"),
        ({"floor": [2, 1.5], "tile": TILE}, "warped · floor 2x1.5"),
        ({"corners": [[0, 20], [190, 0], [200, 140], [10, 90]]}, "warped · four corners"),
    ],
)
def test_the_marks_go_where_their_pixels_went(frames, tmp_path, knobs, said):
    images, info, marks = _run(frames, tmp_path, knobs)

    assert operations.version_words("warp", knobs, info) == (said, "warp")
    assert operations.order_of(info, 2) == [0, 1] and len({image.size for image in images}) == 1
    # The hand is still on the blue, and the pivot at the middle of the lower edge.
    hand = marks["sign_0"]["points"]["hand"]
    assert images[0].getpixel(tuple(hand)) == BLUE
    x, y = marks["sign_1"]["pivot"]
    around = [
        images[1].getpixel((x, y - 3)),
        images[1].getpixel((x, min(y + 3, images[1].height - 1))),
    ]
    assert around[0] == RED and around[1][3] == 0
    # A box that was tilted is the box round it.
    assert marks["sign_0"]["hurtbox"] == [0, 0, *images[0].size]


def test_a_part_made_flat_keeps_the_marks_in_it(frames, tmp_path):
    part = {"from": [[40, 0], [80, 0], [80, 40], [40, 40]], "to": [80, 80]}
    images, info, marks = _run(frames, tmp_path, part)
    assert operations.version_words("warp", part, info)[0] == "warped · made flat"
    assert images[0].size == (80, 80) and marks["sign_0"]["points"] == {"hand": [40, 20]}


def test_what_cannot_be_warped_is_refused_with_the_tools_code(frames, tmp_path):
    stage = Workbench(frames, output_root=tmp_path / "out").edit
    for bad, code in (
        ({"floor": [1, 1]}, "warp.no_tile"),
        ({"wall": "left", "wide": 1, "to": [9, 9], "tile": TILE}, "warp.choose_one"),
        ({"floor": [90, 90], "tile": TILE}, "warp.size_range"),
    ):
        with pytest.raises(Invalid) as refused:
            operations.run(stage, "warp", None, bad)
        assert refused.value.code == code
    with pytest.raises(Invalid, match="warping the frames needs"):
        operations.run(stage, "warp", None, None)
