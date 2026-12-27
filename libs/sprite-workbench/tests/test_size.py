"""Size and resize as the stages use them: frame-sizer's work (tested there), keyed and refused here.

What only the workbench does: a frame not cut yet is measured as background-remover's default cut
would leave it, and a setting the tool refuses is an ``Invalid`` carrying the tool's code.
"""

from __future__ import annotations

import numpy as np
import pytest
from PIL import Image, ImageFilter

from sprite_workbench.refusals import Invalid
from sprite_workbench.resize import resize_settings
from sprite_workbench.size import (
    match_height,
    measure,
    normalise_set,
    normalise_settings,
    told_apart,
)

BODY = (200, 110, 50, 255)


def uncut() -> Image.Image:
    """A frame never cut: the figure on an opaque green background."""
    frame = Image.new("RGBA", (96, 96), (30, 120, 40, 255))
    frame.paste(BODY, (40, 40, 60, 90))
    return frame


def cutout(height: int) -> Image.Image:
    frame = Image.new("RGBA", (96, 96), (0, 0, 0, 0))
    frame.paste(BODY, (38, 90 - height, 58, 90))
    return frame


def test_a_frame_with_no_cut_is_measured_by_what_a_cut_would_keep():
    assert measure(uncut()).height == pytest.approx(50, abs=2)
    # An image model saves a whole picture a shade under opaque: it is as uncut.
    faint = uncut().convert("RGBA")
    faint.putalpha(254)
    assert measure(faint).height == measure(uncut()).height


def rendered(ground: tuple[int, int, int], *, shade: int, body=BODY[:3]) -> Image.Image:
    """A figure 150 tall with a soft edge, as a model paints one: never cut, its ground up to
    ``shade`` a channel off in the corners, two of them less than the others."""
    drawn = Image.new("L", (256, 256), 0)
    drawn.paste(255, (90, 60, 160, 210))
    share = np.asarray(drawn.filter(ImageFilter.GaussianBlur(1)))[..., None] / 255
    y, x = np.mgrid[0:256, 0:256]
    corner = np.clip(np.hypot(x - 128, y - 128) / 181 - 0.7, 0, 0.3) / 0.3
    off = (corner * np.where(x > y, 1.0, 0.5) * shade)[..., None]
    main = np.array(ground, float)
    painted = np.where(main > 128, main - off, main + off)
    pixels = painted * (1 - share) + np.array(body, float) * share
    return Image.fromarray(pixels.round().astype(np.uint8)).convert("RGBA")


@pytest.mark.parametrize("ground", [(254, 51, 229), (255, 0, 255), (20, 230, 30)])
def test_a_ground_painted_to_be_keyed_is_told_from_the_figure_though_its_corners_shade(ground):
    picture = rendered(ground, shade=40)
    for side in (None, 128):
        found = measure(picture, max_side=side)
        assert found.height == pytest.approx(150, abs=4), side
        assert told_apart(picture, found)


@pytest.mark.parametrize("ground", [(255, 0, 255), (20, 230, 30)])
def test_a_figure_drawn_to_the_waist_is_told_from_the_ground_its_shoulders_reach_across(ground):
    noise = np.random.default_rng(1).normal(0, 3, (256, 256, 3))
    pixels = np.array(ground, float) + noise
    pixels[60:, 90:160] = pixels[180:, :] = BODY[:3]
    picture = Image.fromarray(pixels.clip(0, 255).round().astype(np.uint8)).convert("RGBA")
    assert measure(picture).height == pytest.approx(196, abs=4)


@pytest.mark.parametrize("ground", [(255, 255, 255), (235, 235, 235)])
def test_a_pale_figure_on_white_or_grey_keeps_its_edges(ground):
    # Nearer its ground than the tolerance a magenta or a green gets, which would take it whole.
    pale = tuple(channel - 25 for channel in ground)
    assert measure(rendered(ground, shade=0, body=pale)).height == pytest.approx(150, abs=4)


def test_a_green_figure_wide_across_a_small_white_frame_is_not_taken_for_the_ground():
    frame = Image.new("RGBA", (32, 32), (255, 255, 255, 255))
    frame.paste((60, 205, 60, 255), (4, 2, 28, 30))
    assert measure(frame).height == 28


def test_a_picture_not_cut_that_comes_out_whole_is_not_told_apart_and_a_cut_one_is():
    shaded = rendered((255, 255, 255), shade=60)
    assert not told_apart(shaded, measure(shaded))

    full = Image.new("RGBA", (32, 32), BODY)
    full.putpixel((0, 0), (0, 0, 0, 0))  # its own cut says where it is, to every edge
    assert measure(full).height == 32 and told_apart(full, measure(full))


def test_a_normalise_keys_an_uncut_frame_too():
    _, info = normalise_set([uncut(), cutout(50), cutout(50)], normalise_settings({"target": 50}))
    # Measured on its own alpha, the uncut frame would be 96 tall and rescaled.
    assert info["frames"][0]["height"] == pytest.approx(50, abs=2)
    assert info["scales"][0] is None


def test_a_refused_setting_is_an_invalid_with_the_tools_code():
    with pytest.raises(Invalid) as flag:
        normalise_settings({"flag": 0})
    assert flag.value.code == "size.out_of_range"
    assert flag.value.params == {"field": "flag", "low": 1, "high": 100, "value": 0}

    with pytest.raises(Invalid) as size:
        resize_settings({"width": 5000})
    assert size.value.code == "resize.out_of_range"


def test_a_reference_outside_the_set_is_an_invalid():
    with pytest.raises(Invalid) as outside:
        normalise_set([cutout(48)], normalise_settings({"reference": 5}))
    assert outside.value.code == "size.reference_range"


def test_a_picture_with_nothing_in_it_is_refused_naming_it():
    with pytest.raises(Invalid) as refused:
        match_height(Image.new("RGBA", (32, 32)), 20, name="empty")
    assert refused.value.code == "size.no_character"
    assert refused.value.params == {"name": "empty"}
