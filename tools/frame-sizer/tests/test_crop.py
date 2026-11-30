"""Crop: frames cut to one box, found or given, then kept, scaled back or centred."""

from __future__ import annotations

import pytest
from conftest import BODY, figure
from PIL import Image

from frame_sizer import SizeError
from frame_sizer.crop import CropSettings, crop_set, crop_settings, find_boxes, found_box


def speckled(height: int) -> Image.Image:
    """A figure with a faint speck in the corner, under the character's alpha floor."""
    image = figure(height)
    image.putpixel((2, 2), (0, 0, 0, 4))
    return image


def test_no_knobs_mean_no_crop_and_the_defaults_are_filled_in():
    assert crop_settings(None) is None
    assert crop_settings({"box": [1, 2, 3, 4]}) == CropSettings((1, 2, 3, 4))
    found = crop_settings({"box": None, "find": "everything", "room": 0, "after": "fit"})
    assert found == CropSettings(None, "fit", "nearest", "everything", 0)


@pytest.mark.parametrize(
    ("knobs", "code"),
    [
        ({"box": [0, 0, 0, 4]}, "crop.box_empty"),
        ({"box": [0, 0, 4]}, "crop.box_malformed"),
        ({"box": [0, 0, 4.5, 4]}, "crop.not_whole"),
        ({"box": [0, 0, 4, 4], "after": "stretch"}, "crop.not_one_of"),
        ({"box": None, "find": "faces"}, "crop.not_one_of"),
        ({"box": None, "room": 9999}, "crop.room_range"),
    ],
)
def test_a_bad_knob_is_refused_with_its_code(knobs, code):
    with pytest.raises(SizeError) as caught:
        crop_settings(knobs)
    assert caught.value.code == code


def test_the_character_box_ignores_a_speck_and_everything_holds_it():
    image = speckled(40)
    assert found_box(image) == (38, 50, 20, 40)
    assert found_box(image, "everything") == (2, 2, 56, 88)
    assert found_box(Image.new("RGBA", (8, 8))) is None


def test_find_boxes_grows_each_box_by_the_room_and_answers_the_union():
    frames = [figure(40), figure(60), Image.new("RGBA", (96, 96))]
    found = find_boxes(frames, room=4)
    assert found["boxes"] == [[34, 46, 28, 48], [34, 26, 28, 68], None]
    assert found["union"] == [34, 26, 28, 68]


def test_the_room_stays_inside_the_frame():
    found = find_boxes([figure(90, foot=96)], room=10)
    assert found["union"] == [28, 0, 40, 96]


def test_keep_cuts_every_frame_to_the_found_union_and_says_the_move():
    frames, info = crop_set([figure(40), figure(60)], CropSettings(None, room=0))
    assert info["box"] == [38, 30, 20, 60]
    assert [f.size for f in frames] == [(20, 60), (20, 60)]
    assert frames[1].getpixel((0, 0)) == BODY
    assert info["moves"] == [[1.0, 1.0, -38.0, -30.0], [1.0, 1.0, -38.0, -30.0]]


def test_fit_scales_the_box_back_to_the_frames_size():
    frames, info = crop_set([figure(48)], CropSettings((38, 42, 20, 48), after="fit"))
    assert frames[0].size == (96, 96)
    assert frames[0].getchannel("A").getbbox() == (28, 0, 68, 96)
    assert info["to"] == [96, 96]
    sx, sy, dx, dy = info["moves"][0]
    assert (sx, sy) == (2.0, 2.0)
    assert (38 * sx + dx, 42 * sy + dy) == (28.0, 0.0)


def test_centre_keeps_the_pixels_and_clears_outside_the_box():
    image = figure(48)
    image.putpixel((1, 1), BODY)  # outside the box: cleared
    frames, info = crop_set([image], CropSettings((38, 42, 20, 48), after="centre"))
    assert frames[0].size == (96, 96)
    assert frames[0].getchannel("A").getbbox() == (38, 24, 58, 72)
    assert info["moves"][0] == [1.0, 1.0, 0.0, -18.0]


def test_only_the_frames_named_are_cropped_and_the_others_left_alone():
    first, second = figure(40), figure(60)
    frames, info = crop_set([first, second], CropSettings(None, after="fit", room=0), [1])
    assert frames[0].tobytes() == first.tobytes()
    assert info["moves"][0] is None and info["cropped"] == 1
    assert info["box"] == [38, 30, 20, 60]  # frame 2's own box, not the union


def test_keep_on_some_frames_only_is_refused():
    with pytest.raises(SizeError) as caught:
        crop_set([figure(40), figure(60)], CropSettings((0, 0, 10, 10)), [0])
    assert caught.value.code == "crop.keep_some"


def test_a_box_outside_the_frame_and_nothing_to_find_are_refused():
    with pytest.raises(SizeError) as caught:
        crop_set([figure(40)], CropSettings((90, 0, 10, 10)))
    assert caught.value.code == "crop.box_outside"
    with pytest.raises(SizeError) as caught:
        crop_set([Image.new("RGBA", (8, 8))], CropSettings(None))
    assert caught.value.code == "crop.nothing_found"


def test_measured_boxes_handed_in_are_used_instead_of_measuring():
    frames, info = crop_set([figure(40)], CropSettings(None, room=0), boxes=[(0, 0, 10, 10)])
    assert info["box"] == [0, 0, 10, 10]
    assert frames[0].size == (10, 10)
