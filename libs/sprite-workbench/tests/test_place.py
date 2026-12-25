"""Place: a box of one size at a place per frame, as the set's next version, its anchors moved."""

from __future__ import annotations

from pathlib import Path

import pytest
from PIL import Image

from sprite_packer import anchors as anchor_marks
from sprite_workbench import operations
from sprite_workbench.chain import Workbench
from sprite_workbench.refusals import Invalid

# A figure 6 wide and 10 tall that jumps in a tall frame: the row its head is on.
TOPS = (40, 20, 4, 30)
BODY = (200, 60, 40, 255)


@pytest.fixture()
def frames(tmp_path) -> Path:
    folder = tmp_path / "jump"
    folder.mkdir()
    for n, top in enumerate(TOPS):
        image = Image.new("RGBA", (24, 60), (0, 0, 0, 0))
        image.paste(BODY, (9, top, 15, top + 10))
        image.save(folder / f"jump_{n}.png")
    marks = {f"jump_{n}": {"pivot": [12, top + 9]} for n, top in enumerate(TOPS)}
    anchor_marks.write(folder, {"points": [], "frames": marks})
    return folder


def test_the_box_follows_the_figure_and_so_do_the_anchors(frames, tmp_path):
    workbench = Workbench(frames, output_root=tmp_path / "out")
    knobs: dict[str, object] = {"size": [24, 16], "at": [[0, top - 4] for top in TOPS]}
    images, info = operations.run(workbench.edit, "place", None, knobs)

    assert {image.getbbox() for image in images} == {(9, 4, 15, 14)}
    assert operations.version_words("place", knobs, info) == ("placed · 24x16 at 4 places", "place")
    assert operations.names_of(info) is None and operations.order_of(info, 4) == [0, 1, 2, 3]
    anchors = operations.anchors_of(info)
    assert anchors is not None
    assert {tuple(m["pivot"]) for m in anchors["frames"].values()} == {(12, 13)}  # pyright: ignore[reportAttributeAccessIssue]


def test_one_place_is_every_frames_and_what_does_not_fit_is_refused_with_the_tools_code(
    frames, tmp_path
):
    stage = Workbench(frames, output_root=tmp_path / "out").edit
    knobs: dict[str, object] = {"size": [6, 60], "at": [[9, 0]]}
    images, info = operations.run(stage, "place", None, knobs)
    assert [image.getbbox() for image in images] == [(0, top, 6, top + 10) for top in TOPS]
    assert operations.version_words("place", knobs, info)[0] == "placed · 6x60 at 9,0"

    for bad, code in (
        ({"size": [6, 60], "at": [[0, 0], [0, 1]]}, "place.count"),
        ({"size": [6, 60], "at": [[0, 60]]}, "place.misses"),
        ({"at": [[0, 0]]}, "place.malformed"),
    ):
        with pytest.raises(Invalid) as refused:
            operations.run(stage, "place", None, bad)
        assert refused.value.code == code
    with pytest.raises(Invalid, match="placing the frames needs"):
        operations.run(stage, "place", None, None)
