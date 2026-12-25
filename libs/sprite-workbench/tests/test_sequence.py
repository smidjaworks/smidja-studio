"""Sequence: the frames named, in the order named, as the set's next version."""

from __future__ import annotations

from pathlib import Path

import pytest
from PIL import Image, ImageDraw

from sprite_packer import anchors as anchor_marks
from sprite_workbench import operations
from sprite_workbench.chain import Workbench
from sprite_workbench.refusals import Invalid

GREEN = (0, 200, 0)


@pytest.fixture()
def frames(tmp_path) -> Path:
    """Six frames of a block on green, one pixel further right on each."""
    folder = tmp_path / "hit"
    folder.mkdir()
    for n in range(6):
        image = Image.new("RGB", (40, 40), GREEN)
        ImageDraw.Draw(image).rectangle((10 + n, 10, 20 + n, 34), fill=(120, 40, 160))
        image.save(folder / f"hit_{n}.png")
    return folder


def _made(workbench: Workbench, op: str, knobs: dict[str, object]):
    """The operation's frames noted as the next version, as a host's derive does it."""
    images, info = operations.run(workbench.edit, op, None, knobs)
    names = operations.names_of(info) or [path.name for path in workbench.edit.paths]
    what, mark = operations.version_words(op, knobs, info)
    return workbench.note_derived(
        zip(names, images, strict=True), what=what, mark=mark, anchors=operations.anchors_of(info)
    )


def test_the_next_version_plays_the_frames_as_written_one_of_them_twice(frames, tmp_path):
    marks = {"hit_2": {"pivot": [15, 34]}, "hit_5": {"pivot": [18, 34]}}
    anchor_marks.write(frames, {"points": [], "frames": marks})
    workbench = Workbench(frames, output_root=tmp_path / "out")
    version = _made(workbench, "sequence", {"frames": "1,2,4,2"})

    assert (version.n, version.count, version.mark) == (2, 4, "sequence")
    assert version.what == "sequenced · 4 frames · 1,2,4,2"
    names = [path.name for path in workbench.edit.paths]
    assert names == ["000_hit_1.png", "001_hit_2.png", "002_hit_4.png", "003_hit_2.png"]
    for path, source in zip(workbench.edit.paths, (1, 2, 4, 2), strict=True):
        with Image.open(path) as made, Image.open(frames / f"hit_{source}.png") as own:
            assert made.convert("RGB").tobytes() == own.tobytes()
    # A frame's marks come under each of its names; a frame left out takes its own with it.
    held = anchor_marks.read(workbench.versions.folder_of(2))["frames"]
    assert held == {"001_hit_2": {"pivot": [15, 34]}, "003_hit_2": {"pivot": [15, 34]}}


def test_a_cut_frame_still_knows_the_background_it_stood_on(frames, tmp_path):
    # The strays tab reads the removed colour off the set's own frame, which a sequence renamed.
    workbench = Workbench(frames, output_root=tmp_path / "out")
    _made(workbench, "sequence", {"frames": "5-0/5,5"})
    _made(workbench, "sequence", {"frames": "2,1"})  # twice: two places before the name
    _made(workbench, "remove-background", {"method": "pixel"})

    assert [path.stem for path in workbench.edit.paths] == ["000_002_hit_5", "001_001_hit_0"]
    assert [workbench.edit.background_of(i) for i in range(2)] == [GREEN, GREEN]


@pytest.mark.parametrize(
    "asked, code",
    [("6", "sequence.no_frame"), ("", "sequence.empty"), ("1..3", "sequence.malformed")],
)
def test_an_order_the_set_cannot_play_is_refused_with_the_tools_code(frames, tmp_path, asked, code):
    stage = Workbench(frames, output_root=tmp_path / "out").edit
    with pytest.raises(Invalid) as refused:
        operations.run(stage, "sequence", None, {"frames": asked})
    assert refused.value.code == code


def test_a_long_order_is_cut_short_on_the_versions_line(frames, tmp_path):
    workbench = Workbench(frames, output_root=tmp_path / "out")
    said = _made(workbench, "sequence", {"frames": ",".join(["0-5"] * 30)}).what
    assert said.startswith("sequenced · 180 frames · 0-5,0-5") and said.endswith("0-5…")
