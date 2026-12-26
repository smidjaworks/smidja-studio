"""Edit's strays tab: what a background removal left behind, found in the frames as the page shows
them, one find kept, the rest taken out as the set's next version."""

from __future__ import annotations

import base64
import shutil
from io import BytesIO
from pathlib import Path

import pytest
from PIL import Image

from sprite_workbench import operations, strays
from sprite_workbench.chain import Workbench
from sprite_workbench.edit import EditStage
from sprite_workbench.refusals import Invalid

SIZE = 32
WHITE, BODY, CLEAR = (255, 255, 255, 255), (40, 30, 50, 255), (0, 0, 0, 0)
RIM, SPECK, HOLE, EYE = (8, 12), (2, 2), (14, 20), (16, 12)


def cutout() -> Image.Image:
    """A dark figure cut from white: a white pixel left on its edge, a loose speck, a pinhole,
    and a white eye inside, which is drawn."""
    image = Image.new("RGBA", (SIZE, SIZE), CLEAR)
    image.paste(BODY, (8, 8, 24, 28))
    image.putpixel(RIM, WHITE)
    image.putpixel(SPECK, (200, 40, 40, 255))
    image.putpixel(HOLE, CLEAR)
    image.putpixel(EYE, WHITE)
    return image


@pytest.fixture()
def frames(tmp_path) -> Path:
    folder = tmp_path / "walk"
    folder.mkdir()
    for n in range(2):
        cutout().save(folder / f"walk_{n}.png")
    return folder


@pytest.fixture()
def uncut(tmp_path) -> Path:
    """The set's own frames, still on their white."""
    folder = tmp_path / "own"
    folder.mkdir()
    for n in range(2):
        Image.new("RGBA", (SIZE, SIZE), WHITE).save(folder / f"walk_{n}.png")
    return folder


def _kinds(finds) -> list[str]:
    return [find["kind"] for find in finds]


def test_the_background_is_read_off_the_frame_before_it_was_cut(frames, uncut, tmp_path):
    stage = EditStage(frames, output=tmp_path / "out", first=uncut)
    (first, second) = strays.find(stage, None, {})["frames"]

    assert first["background"] == "#ffffff" and first["cut"]
    assert _kinds(first["finds"]) == ["leftover", "speck", "pinhole"]
    assert first["finds"][0]["box"] == [*RIM, 1, 1]
    assert first["enclosed"] == 1  # the eye stays
    assert second["frame"] == 1


def test_the_background_is_what_was_cut_also_when_the_figure_reaches_three_edges(tmp_path):
    """Such a frame is cut on the colour of its top; the rest of its edge is the figure's."""
    own, cut = tmp_path / "own", tmp_path / "hill"
    for folder, sky in ((own, WHITE), (cut, CLEAR)):
        folder.mkdir()
        image = Image.new("RGBA", (SIZE, SIZE), BODY)
        image.paste(sky, (0, 0, SIZE, 8))
        image.putpixel((10, 8), WHITE)
        image.save(folder / "hill_0.png")
    stage = EditStage(cut, output=tmp_path / "out", first=own)
    (looked,) = strays.find(stage, None, {})["frames"]
    assert looked["background"] == "#ffffff"
    assert [find["box"] for find in looked["finds"]] == [[10, 8, 1, 1]]


def test_with_no_frame_left_to_read_only_a_named_colour_finds_leftovers(frames, tmp_path):
    stage = EditStage(frames, output=tmp_path / "out")
    (looked,) = strays.find(stage, None, {}, [0])["frames"]
    assert looked["background"] is None and _kinds(looked["finds"]) == ["speck", "pinhole"]

    (looked,) = strays.find(stage, None, {"background": "#fafafa"}, [0])["frames"]
    assert _kinds(looked["finds"]) == ["leftover", "speck", "pinhole"]


def test_a_check_turned_off_finds_nothing_of_its_kind(frames, uncut, tmp_path):
    stage = EditStage(frames, output=tmp_path / "out", first=uncut)
    off = {"leftover": False, "pinhole": False}
    (looked,) = strays.find(stage, None, off, [1])["frames"]
    assert _kinds(looked["finds"]) == ["speck"]


def test_a_frame_not_cut_yet_has_nothing_to_find(uncut, tmp_path):
    stage = EditStage(uncut, output=tmp_path / "out")
    (looked,) = strays.find(stage, None, {}, [0])["frames"]
    assert not looked["cut"] and looked["finds"] == []


def test_a_kept_find_stays_in_the_preview_and_in_the_frames_made(frames, uncut, tmp_path):
    stage = EditStage(frames, output=tmp_path / "out", first=uncut)
    (looked,) = strays.find(stage, None, {}, [0])["frames"]
    speck = next(find["id"] for find in looked["finds"] if find["kind"] == "speck")
    (again,) = strays.find(stage, None, {}, [0], {0: [speck]})["frames"]
    assert _kinds(again["kept"]) == ["speck"] and "speck" not in _kinds(again["finds"])

    with Image.open(BytesIO(strays.cleaned_png(stage, None, {}, 0, {0: [speck]}))) as shown:
        assert shown.getpixel(SPECK) == (200, 40, 40, 255)
        assert shown.getpixel(RIM)[3] == 0

    # JSON makes the frame's number a string; the other frame is left as it was.
    images, info = operations.run(stage, "clean", None, {"keep": {"0": [speck]}}, [0])
    assert images[0].getpixel(SPECK)[3] == 255 and images[0].getpixel(HOLE) == BODY
    assert images[0].getpixel(EYE) == WHITE
    assert images[1].tobytes() == cutout().tobytes()
    assert info is not None and info["strays"] == 2


@pytest.mark.parametrize(
    ("knobs", "indices", "code"),
    [
        ({"tolerance": 300}, None, "clean.out_of_range"),
        ({}, [7], "clean.no_frame"),
        ({"keep": ["speck"]}, None, "clean.keep_malformed"),
        ({"leftover": False, "speck": False, "pinhole": False}, None, "clean.nothing_found"),
    ],
)
def test_a_clean_that_cannot_be_is_refused(frames, tmp_path, knobs, indices, code):
    stage = EditStage(frames, output=tmp_path / "out")
    with pytest.raises(Invalid) as refused:
        operations.run(stage, "clean", None, knobs, indices)
    assert refused.value.code == code


def test_a_cleaned_version_says_how_many_went_and_the_next_look_still_knows_the_colour(
    uncut, frames, tmp_path
):
    """v2 is the cut, v3 the clean: edit then works on v3, and the background is read off v1."""
    bench = Workbench(uncut, output_root=tmp_path / "out")
    cut = [(path.name, Image.open(path).copy()) for path in sorted(frames.glob("*.png"))]
    bench.note_derived(cut, what="background removed", mark="nobg")

    knobs: dict[str, object] = {}
    images, info = operations.run(bench.edit, "clean", None, knobs, None)
    what, mark = operations.version_words("clean", knobs, info)
    assert (what, mark) == ("strays taken out · 6", "clean")
    named = list(zip([path.name for path in bench.edit.paths], images))
    bench.note_derived(named, what=what, mark=mark)

    (looked, _) = strays.find(bench.edit, None, {})["frames"]
    assert looked["finds"] == [] and looked["background"] == "#ffffff"
    shutil.rmtree(tmp_path / "out")


def test_the_route_answers_the_finds_and_the_previewed_frame(frames, tmp_path):
    from fastapi.testclient import TestClient

    from sprite_workbench.web.app import create_app

    bench = Workbench(frames, output_root=tmp_path / "out")
    client = TestClient(create_app(bench), base_url="http://127.0.0.1")
    body = {"knobs": {"background": "#ffffff"}, "indices": [1], "preview": 1}
    answer = client.post("/edit/strays", json=body)
    assert answer.status_code == 200, answer.text
    found = answer.json()
    assert [frame["frame"] for frame in found["frames"]] == [1]
    prefix, data = found["image"].split(",")
    assert prefix == "data:image/png;base64"
    with Image.open(BytesIO(base64.b64decode(data))) as shown:
        assert shown.getpixel(RIM)[3] == 0
    assert client.post("/edit/strays", json={"revision": "old"}).status_code == 409


def test_a_gap_keeps_its_own_size_when_every_loose_piece_goes(tmp_path):
    # Keeping only the largest piece must not fill the gap between an arm and the body.
    folder = tmp_path / "gap"
    folder.mkdir()
    image = Image.new("RGBA", (SIZE, SIZE), CLEAR)
    image.paste(BODY, (8, 8, 24, 28))
    image.paste(CLEAR, (12, 12, 20, 24))  # a gap of 96 pixels
    image.paste(BODY, (1, 1, 5, 5))  # a loose piece of 16
    image.save(folder / "a.png")
    stage = EditStage(folder, output=tmp_path / "out")

    (shut,), _ = operations.run(stage, "clean", None, {"speck_size": 1000})
    assert shut.getpixel((15, 15)) == BODY and shut.getpixel((2, 2)) == CLEAR
    (open_,), _ = operations.run(stage, "clean", None, {"speck_size": 1000, "hole_size": 4})
    assert open_.getpixel((15, 15)) == CLEAR and open_.getpixel((2, 2)) == CLEAR
