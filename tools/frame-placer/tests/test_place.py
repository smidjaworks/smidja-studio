"""A box of one size at a place per frame: which pixels are kept, and what is refused."""

from __future__ import annotations

import pytest
from conftest import BODY, figure
from PIL import Image

from frame_placer import MAX_SIDE, PlaceError, place_set, place_settings

TOPS = [70, 40, 5, 60]


def settings(size, *at):
    return place_settings({"size": list(size), "at": [list(point) for point in at]})


def test_the_box_goes_with_a_jump_so_the_figure_stays_where_it_is():
    frames = [figure(top) for top in TOPS]
    placed, info = place_set(frames, settings((40, 30), *[(0, top - 5) for top in TOPS]))

    assert {image.size for image in placed} == {(40, 30)}
    assert {image.getbbox() for image in placed} == {(15, 5, 25, 25)}
    assert info["at"] == [[0, 65], [0, 35], [0, 0], [0, 55]]
    assert info["moves"][0] == [1.0, 1.0, 0.0, -65.0]
    assert info["outside"] == 0


def test_no_pixel_kept_is_changed():
    frame = Image.effect_noise((40, 100), 90).convert("RGBA")
    frame.putalpha(Image.effect_noise((40, 100), 90))
    (placed,), _ = place_set([frame], settings((20, 30), (7, 11)))
    assert placed.tobytes() == frame.crop((7, 11, 27, 41)).tobytes()


def test_one_place_is_every_frames():
    placed, info = place_set([figure(10), figure(30)], settings((20, 60), (10, 0)))
    assert [image.getbbox() for image in placed] == [(5, 10, 15, 30), (5, 30, 15, 50)]
    assert info["at"] == [[10, 0], [10, 0]]


def test_what_lies_outside_the_frame_is_see_through():
    solid = Image.new("RGB", (10, 10), BODY[:3])  # opaque, and without an alpha of its own
    (placed,), info = place_set([solid], settings((20, 20), (-4, -6)))
    assert placed.getbbox() == (4, 6, 14, 16)
    assert placed.getpixel((4, 6)) == BODY and placed.getpixel((3, 6)) == (0, 0, 0, 0)
    assert info["outside"] == 1


def test_the_images_given_are_left_as_they_were():
    frame = figure(10)
    before = frame.tobytes()
    place_set([frame], settings((5, 5), (15, 10)))
    assert frame.tobytes() == before


@pytest.mark.parametrize(
    "knobs, code",
    [
        ({"at": [[0, 0]]}, "place.malformed"),
        ({"size": [10], "at": [[0, 0]]}, "place.malformed"),
        ({"size": [10, 1.5], "at": [[0, 0]]}, "place.not_whole"),
        ({"size": [True, 10], "at": [[0, 0]]}, "place.not_whole"),
        ({"size": [0, 10], "at": [[0, 0]]}, "place.size_range"),
        ({"size": [10, MAX_SIDE + 1], "at": [[0, 0]]}, "place.size_range"),
        ({"size": [10, 10]}, "place.no_places"),
        ({"size": [10, 10], "at": []}, "place.no_places"),
        ({"size": [10, 10], "at": [3]}, "place.malformed"),
        ({"size": [10, 10], "at": [[0, "1"]]}, "place.not_whole"),
        ({"size": [10, 10], "at": [[0, MAX_SIDE + 1]]}, "place.too_far"),
    ],
)
def test_settings_it_cannot_use_are_refused_with_a_code(knobs, code):
    with pytest.raises(PlaceError) as refused:
        place_settings(knobs)
    assert refused.value.code == code


def test_places_that_do_not_fit_the_frames_are_refused():
    three = [figure(10)] * 3
    with pytest.raises(PlaceError, match="2 places for 3 frames") as refused:
        place_set(three, settings((10, 10), (0, 0), (0, 1)))
    assert refused.value.code == "place.count"
    with pytest.raises(PlaceError, match="there are no frames"):
        place_set([], settings((10, 10), (0, 0)))


@pytest.mark.parametrize("place", [(40, 0), (0, 100), (-10, 0), (0, -10)])
def test_a_box_that_misses_its_frame_is_refused(place):
    with pytest.raises(PlaceError, match="misses frame 1") as refused:
        place_set([figure(10)] * 2, settings((10, 10), (0, 0), place))
    assert refused.value.code == "place.misses"
