"""Crop (frame sets TODO canvas, C2): each frame's box found round the character, on frames whose
background is still there, their union; a crop of the set saved as its next version, the anchors
moved with it."""

from __future__ import annotations

from pathlib import Path

import pytest
from PIL import Image

from sprite_packer import anchors as anchor_marks
from sprite_workbench import crop, operations
from sprite_workbench.chain import Workbench
from sprite_workbench.edit import EditStage
from sprite_workbench.refusals import Invalid

SIZE = 64
# A dark figure, 12 wide and 20 tall, on white, a little further right on each frame.
LEFTS = (10, 14, 18)
TOP = 20


def figure(left: int) -> Image.Image:
    image = Image.new("RGBA", (SIZE, SIZE), (255, 255, 255, 255))
    for y in range(TOP, TOP + 20):
        for x in range(left, left + 12):
            image.putpixel((x, y), (40, 30, 50, 255))
    return image


@pytest.fixture()
def frames(tmp_path) -> Path:
    folder = tmp_path / "walk"
    folder.mkdir()
    for n, left in enumerate(LEFTS):
        figure(left).save(folder / f"walk_{n}.png")
    return folder


def _near(box, wanted, slack: int = 2) -> bool:
    return all(abs(a - b) <= slack for a, b in zip(box, wanted, strict=True))


def test_find_answers_each_frames_box_and_their_union_on_uncut_frames(frames, tmp_path):
    stage = EditStage(frames, output=tmp_path / "out")
    found = crop.find(stage, None, {"find": "character", "room": 0})

    assert found["cell"] == [SIZE, SIZE]
    for box, left in zip(found["boxes"], LEFTS, strict=True):
        assert box is not None and _near(box, [left, TOP, 12, 20])
    union = found["union"]
    assert union is not None and _near(union, [10, TOP, 20, 20])

    roomy = crop.find(stage, None, {"find": "character", "room": 4})
    assert roomy["union"] is not None and _near(roomy["union"], [6, TOP - 4, 28, 28])


def test_everything_that_shows_is_every_pixel_not_see_through(frames, tmp_path):
    # White is not see-through: on uncut frames everything that shows is the whole frame.
    stage = EditStage(frames, output=tmp_path / "out")
    found = crop.find(stage, None, {"find": "everything", "room": 0})
    assert found["union"] == [0, 0, SIZE, SIZE]


def test_a_crop_is_the_next_version_and_the_anchors_move_with_it(frames, tmp_path):
    anchor_marks.write(
        frames,
        {"points": [], "frames": {"walk_0": {"pivot": [16, 40], "hurtbox": [10, 20, 12, 20]}}},
    )
    workbench = Workbench(frames, output_root=tmp_path / "out")
    knobs: dict[str, object] = {"box": [8, 18, 24, 24], "after": "keep"}
    images, info = operations.run(workbench.edit, "crop", None, knobs)
    what, mark = operations.version_words("crop", knobs, info)

    assert {image.size for image in images} == {(24, 24)}
    assert (what, mark) == ("cropped · 24x24 at 8,18", "crop")
    named = zip((p.name for p in workbench.edit.paths), images, strict=True)
    version = workbench.note_derived(
        named, what=what, mark=mark, anchors=operations.anchors_of(info)
    )

    assert (version.n, version.by, version.mark) == (2, "derive", "crop")
    folder = workbench.versions.folder_of(2)
    assert workbench.edit.folder == folder
    with Image.open(folder / "walk_0.png") as first:
        assert first.size == (24, 24)
        assert first.getpixel((2, 2)) == (40, 30, 50, 255)  # the figure's corner, at 10, 20 before
    marks = anchor_marks.read(folder)["frames"]["walk_0"]
    assert marks == {"pivot": [8, 22], "hurtbox": [2, 2, 12, 20]}
    # The first version keeps its frames as they were.
    with Image.open(workbench.versions.folder_of(1) / "walk_0.png") as kept:
        assert kept.size == (SIZE, SIZE)


def test_some_frames_scaled_back_keep_the_sets_size(frames, tmp_path):
    workbench = Workbench(frames, output_root=tmp_path / "out")
    images, info = operations.run(
        workbench.edit, "crop", None, {"box": [8, 16, 32, 32], "after": "fit"}, [1]
    )
    assert info is not None and info["cropped"] == 1
    assert {image.size for image in images} == {(SIZE, SIZE)}
    with pytest.raises(Invalid) as refused:
        operations.run(workbench.edit, "crop", None, {"box": [8, 16, 32, 32], "after": "keep"}, [1])
    assert refused.value.code == "crop.keep_some"
