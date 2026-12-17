"""Redraw: the frames a model drew again saved as the set's next version, each at the size of the
frame it takes the place of, the others with their hand work and the anchors where they were."""

from __future__ import annotations

from pathlib import Path

import pytest
from PIL import Image

from sprite_packer import anchors as anchor_marks
from sprite_workbench import operations, redraw
from sprite_workbench.chain import Workbench
from sprite_workbench.refusals import Invalid

SIZE = (24, 16)
COLOURS = ((200, 30, 30, 255), (30, 200, 30, 255), (30, 30, 200, 255))


@pytest.fixture()
def bench(tmp_path) -> Workbench:
    folder = tmp_path / "walk"
    folder.mkdir()
    for n, colour in enumerate(COLOURS):
        Image.new("RGBA", SIZE, colour).save(folder / f"walk_{n}.png")
    marks = {**anchor_marks.empty(), "frames": {"walk_1": {"pivot": [12, 15]}}}
    anchor_marks.write(folder, marks)
    return Workbench(folder)


def _picture(tmp_path: Path, name: str, size: tuple[int, int]) -> str:
    file = tmp_path / name
    Image.new("RGB", size, (250, 250, 0)).save(file)
    return str(file)


def test_the_chosen_frames_take_the_places_of_theirs_at_their_size(bench, tmp_path):
    knobs = {"pictures": {"1": _picture(tmp_path, "new.png", (96, 64))}}

    images, info = operations.run(bench.edit, "redraw", None, knobs)

    assert [image.size for image in images] == [SIZE] * 3
    assert images[0].getpixel((5, 5)) == COLOURS[0]
    assert images[1].getpixel((5, 5)) == (250, 250, 0, 255)
    assert operations.version_words("redraw", knobs, info) == ("redrawn · frame 2", "redraw")
    anchors = operations.anchors_of(info)
    assert anchors is not None and anchors["frames"] == bench.edit.anchors()["frames"]


def test_a_picture_of_another_shape_is_whole_and_in_the_middle():
    square = Image.new("RGBA", (64, 64), (250, 250, 0, 255))

    out = redraw.fitted(square, SIZE)

    assert out.size == SIZE
    assert out.getpixel((0, 8)) == (0, 0, 0, 0) and out.getpixel((12, 0))[3] == 255


def test_a_frame_that_is_not_there_or_nothing_chosen_is_refused(bench, tmp_path):
    for pictures, code in [
        ({}, "redraw.nothing_chosen"),
        ({3: _picture(tmp_path, "new.png", SIZE)}, "redraw.no_frame"),
    ]:
        with pytest.raises(Invalid) as refused:
            operations.run(bench.edit, "redraw", None, {"pictures": pictures})
        assert refused.value.code == code
    with pytest.raises(Invalid):
        redraw.shown(bench.edit, [5])


def test_the_frames_shown_come_in_the_order_asked(bench):
    pictures = redraw.shown(bench.edit, [2, 0])
    assert [picture.getpixel((1, 1)) for picture in pictures] == [COLOURS[2], COLOURS[0]]
