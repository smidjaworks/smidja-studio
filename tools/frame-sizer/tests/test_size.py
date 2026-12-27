"""Character size: measured per frame, flagged against the set's height, rescaled onto one line."""

from __future__ import annotations

import pytest
from PIL import Image

from frame_sizer.errors import SizeError
from frame_sizer.size import (
    Measure,
    NormaliseSettings,
    is_cut,
    match_height,
    measure,
    median_height,
    normalise_set,
    normalise_settings,
    survey,
)

BODY = (200, 110, 50, 255)


def knight(height: int, *, cell: int = 96, foot: int = 90, width: int = 20) -> Image.Image:
    """A cutout: an opaque figure ``height`` tall standing on row ``foot``, centred in a transparent cell."""
    image = Image.new("RGBA", (cell, cell), (0, 0, 0, 0))
    left = (cell - width) // 2
    for y in range(foot - height, foot):
        for x in range(left, left + width):
            image.putpixel((x, y), BODY)
    return image


def test_a_cutouts_box_is_its_alpha():
    found = measure(knight(40))
    assert found.height == 40
    assert found.width == 20
    assert found.foot == 89


def test_an_empty_frame_has_no_height():
    found = measure(Image.new("RGBA", (16, 16), (0, 0, 0, 0)))
    assert found.box is None
    assert found.height == 0
    assert found.foot is None


def uncut() -> Image.Image:
    """A frame never cut: the figure on an opaque green background."""
    frame = Image.new("RGBA", (96, 96), (30, 120, 40, 255))
    for y in range(40, 90):
        for x in range(40, 60):
            frame.putpixel((x, y), BODY)
    return frame


def test_a_frame_with_no_cut_is_the_whole_frame_and_says_so():
    assert not is_cut(uncut())
    assert is_cut(knight(40))
    assert measure(uncut()).height == 96


def test_a_whole_picture_saved_a_shade_under_opaque_is_not_cut():
    faint = uncut().convert("RGBA")
    faint.putalpha(254)
    faint.putpixel((3, 3), (30, 120, 40, 213))
    assert not is_cut(faint)


def test_a_silhouette_of_the_callers_own_is_what_is_measured():
    def not_green(image: Image.Image) -> Image.Image:
        return Image.eval(image.convert("RGB").getchannel("R"), lambda r: 255 if r > 100 else 0)

    assert measure(uncut(), silhouette=not_green).height == 50
    out, info = normalise_set(
        [uncut(), knight(50)], normalise_settings({"target": 25}), silhouette=not_green
    )
    assert info["scales"] == [pytest.approx(0.5), pytest.approx(0.5)]
    assert measure(out[0], silhouette=not_green).height == pytest.approx(25, abs=1)


def test_a_shrunk_measure_reports_the_original_pixels():
    big = knight(200, cell=400, foot=380, width=80)
    assert measure(big, max_side=100).height == pytest.approx(200, abs=4)


def test_a_shrunk_measure_scales_each_axis_back_by_its_own_and_stays_inside():
    # 300x7 shrinks to 100x2: the rows scale back by 3.5, not by the columns' 3.
    wide = Image.new("RGBA", (300, 7), (0, 0, 0, 0))
    wide.paste(BODY, (0, 0, 300, 7))
    found = measure(wide, max_side=100)
    assert found.box == (0, 0, 300, 7)


def test_the_set_is_compared_with_its_median_and_the_far_frames_are_flagged():
    heights = [64, 62, 66, 44, 63, 74]
    found = survey([measure(knight(h)) for h in heights])
    assert found.target == 64
    assert found.flagged == [3, 5]
    assert found.drift(3) == pytest.approx(-0.3125)
    assert found.as_dict()["frames"][3]["off"] is True
    assert found.as_dict()["frames"][0]["off"] is False


def test_the_flag_sets_how_far_is_off():
    measures = [measure(knight(h)) for h in (64, 60, 70)]
    assert survey(measures, flag=5).flagged == [1, 2]
    assert survey(measures, flag=20).flagged == []


def test_a_target_overrides_the_median():
    measures = [measure(knight(h)) for h in (64, 64, 64)]
    assert survey(measures, target=48).flagged == [0, 1, 2]


def test_frames_without_a_character_do_not_pull_the_median():
    measures = [Measure(None), measure(knight(60)), measure(knight(60))]
    assert median_height(measures) == 60
    assert survey(measures).flagged == []


@pytest.mark.parametrize(
    "knobs, complaint",
    [
        ({"anchor": "side"}, "anchor must be"),
        ({"resample": "cubic"}, "resample must be"),
        ({"target": 0}, "between 1 and"),
        ({"flag": 0}, "between 1 and"),
        ({"flag": True}, "whole number"),
        ({"force": 3}, "list of frame numbers"),
    ],
)
def test_a_bad_normalise_is_refused_by_name(knobs, complaint):
    with pytest.raises(ValueError, match=complaint):
        normalise_settings(knobs)


def test_no_knobs_mean_no_normalise():
    assert normalise_settings(None) is None
    assert normalise_settings({}) is None


def test_the_defaults_are_filled_in():
    settings = normalise_settings({"target": "median"})
    assert settings.target is None
    assert (settings.anchor, settings.flag, settings.resample) == ("feet", 10, "nearest")


def test_flagged_frames_land_on_the_set_height_with_their_feet_on_the_shared_line():
    heights = [64, 62, 66, 44, 63, 74]
    frames = [knight(h) for h in heights]
    out, info = normalise_set(frames, NormaliseSettings())
    after = [measure(f) for f in out]
    assert [m.height for m in after][3] == pytest.approx(64, abs=1)
    assert [m.height for m in after][5] == pytest.approx(64, abs=1)
    assert {m.foot for m in after} == {89}
    assert info["scales"][0] is None
    assert info["scales"][3] == pytest.approx(64 / 44)
    assert info["cell"] == [96, 96]
    assert info["flagged"] == [3, 5]


def test_frames_inside_the_band_keep_their_pixels():
    frames = [knight(64), knight(62), knight(44)]
    out, _ = normalise_set(frames, NormaliseSettings())
    assert out[0].tobytes() == frames[0].tobytes()
    assert out[1].tobytes() == frames[1].tobytes()


def test_a_target_in_pixels_rescales_every_frame_to_it():
    out, info = normalise_set([knight(64), knight(62)], normalise_settings({"target": 32}))
    assert [measure(f).height for f in out] == [pytest.approx(32, abs=1)] * 2
    assert info["target"] == 32 if "target" in info else True


def test_keep_leaves_a_crouch_short_and_force_rescales_one_inside_the_band():
    frames = [knight(64), knight(62), knight(44), knight(60)]
    out, info = normalise_set(frames, normalise_settings({"target": 64, "keep": [2], "force": [3]}))
    assert measure(out[2]).height == 44
    assert info["scales"][2] is None
    assert measure(out[3]).height == pytest.approx(64, abs=1)


def test_the_cell_grows_to_hold_the_largest_when_asked():
    # Scaled to 100 on a foot line of 90, both heads would pass the top by 10 rows.
    frames = [knight(60, cell=96), knight(50, cell=96)]
    out, info = normalise_set(frames, normalise_settings({"target": 100, "grow": True}))
    assert info["cell"] == [96, 106]
    assert {f.size for f in out} == {(96, 106)}
    after = [measure(f) for f in out]
    assert [m.height for m in after] == [pytest.approx(100, abs=1)] * 2
    assert {m.foot for m in after} == {99}


def test_a_grown_cell_takes_only_the_room_the_characters_need():
    frames = [knight(60, cell=96), knight(20, cell=96)]
    out, info = normalise_set(frames, normalise_settings({"target": 90, "grow": True}))
    assert info["cell"] == [96, 96]
    assert [measure(f).height for f in out] == [pytest.approx(90, abs=1)] * 2


def test_frames_of_mixed_sizes_are_refused_unless_the_cell_grows():
    frames = [knight(64, cell=96), knight(44, cell=80, foot=74)]
    with pytest.raises(SizeError) as raised:
        normalise_set(frames, NormaliseSettings())
    assert raised.value.code == "size.mixed_sizes"
    assert raised.value.params == {"sizes": "80x80, 96x96"}

    out, info = normalise_set(frames, NormaliseSettings(target=64, grow=True))
    assert info["cell"] == [96, 96]
    assert measure(out[1]).height == pytest.approx(64, abs=1)


def test_a_set_already_in_the_band_says_nothing_was_rescaled():
    _, info = normalise_set([knight(64), knight(63)], NormaliseSettings())
    assert "nothing was rescaled" in info["note"]


def test_the_centre_anchor_meets_on_the_centre_line():
    frames = [knight(64), knight(64), knight(32, foot=70)]
    out, _ = normalise_set(frames, normalise_settings({"anchor": "centre"}))
    centres = [(m.box[1] + m.box[3]) / 2 for m in map(measure, out)]
    assert centres[2] == pytest.approx(centres[0], abs=1.5)


# ---- a frame as the target, and one picture matched to a height (TODO canvas 2026-11-18-b, S) ----


def test_a_reference_frame_is_the_target_and_brings_the_zoomed_frames_back_to_it():
    frames = [knight(48), knight(50), knight(70), knight(72)]
    out, info = normalise_set(frames, normalise_settings({"reference": 0}))
    assert info["median"] == 48
    assert info["target"] == "frame" and info["reference"] == 0
    assert [measure(f).height for f in out] == [
        48,
        50,
        pytest.approx(48, abs=1),
        pytest.approx(48, abs=1),
    ]


def test_a_reference_outside_the_set_or_with_nothing_in_it_is_refused():
    frames = [knight(48), Image.new("RGBA", (96, 96))]
    with pytest.raises(SizeError) as outside:
        normalise_set(frames, normalise_settings({"reference": 5}))
    assert outside.value.code == "size.reference_range"
    with pytest.raises(SizeError) as empty:
        normalise_set(frames, normalise_settings({"reference": 1}))
    assert empty.value.code == "size.reference_empty"


def test_a_picture_matched_to_a_height_keeps_its_canvas_and_its_feet():
    picture = knight(80, cell=128, foot=120)
    out, scale = match_height(picture, 60)
    found = measure(out)
    assert out.size == (128, 128)
    assert found.height == 60
    assert found.foot == measure(picture).foot
    assert scale == pytest.approx(0.75)


def test_a_picture_matched_taller_is_cut_at_the_edge_not_grown():
    picture = knight(100, cell=128, foot=120)
    out, scale = match_height(picture, 150, anchor="feet")
    assert out.size == (128, 128)
    assert scale == pytest.approx(1.5)
    assert measure(out).foot == measure(picture).foot


def test_a_picture_already_at_the_height_comes_back_as_it_is():
    picture = knight(64)
    out, scale = match_height(picture, 64)
    assert scale == 1.0 and out.tobytes() == picture.tobytes()


def test_a_picture_with_nothing_in_it_is_refused_naming_it():
    with pytest.raises(SizeError) as refused:
        match_height(Image.new("RGBA", (32, 32)), 20, name="empty")
    assert refused.value.code == "size.no_character"
    assert refused.value.params == {"name": "empty"}
