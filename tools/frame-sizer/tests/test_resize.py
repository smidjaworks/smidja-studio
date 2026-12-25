"""Resize: a set brought to one pixel-art size, snapped, trimmed and placed."""

from __future__ import annotations

import pytest
from PIL import Image, ImageFilter

from frame_sizer.resize import ResizeSettings, resize_set, resize_settings

INK = (30, 20, 40, 255)
BODY = (200, 110, 50, 255)
SHADES = [BODY, (240, 214, 170, 255), (120, 60, 30, 255)]


def painted(art: Image.Image, block: int, *, blur: float = 0.8) -> Image.Image:
    """Pixel art as an image model paints it: every art pixel a soft block of ``block``."""
    big = art.resize((art.width * block, art.height * block), Image.Resampling.NEAREST)
    return big.filter(ImageFilter.GaussianBlur(blur)) if blur else big


def critter(
    width: int = 20, height: int = 20, *, at: tuple[int, int] = (4, 6), size=(10, 12)
) -> Image.Image:
    """A transparent canvas with an inked box of ``size`` art pixels at ``at``."""
    art = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    x0, y0 = at
    w, h = size
    for y in range(y0, y0 + h):
        for x in range(x0, x0 + w):
            edge = x in (x0, x0 + w - 1) or y in (y0, y0 + h - 1)
            art.putpixel((x, y), INK if edge else SHADES[(x * 7 + y * 3) % 3])
    return art


def test_no_knobs_mean_no_resize():
    assert resize_settings(None) is None
    assert resize_settings({}) is None


def test_the_knobs_are_checked_and_the_defaults_filled_in():
    settings = resize_settings({"width": 64, "height": "48"})
    assert settings == ResizeSettings(64, 48, "pad", "centre", "snap", True)
    assert resize_settings({"width": 32}).height == 32
    assert resize_settings({"art": True, "resample": "smooth"}).resample == "snap"
    assert resize_settings({"art": True}).as_knobs()["size"] == "art"


@pytest.mark.parametrize(
    "knobs, complaint",
    [
        ({"width": 0}, "between 1 and"),
        ({"width": 5000}, "between 1 and"),
        ({"width": "big"}, "whole number"),
        ({"width": True}, "whole number"),
        ({"width": 64, "fit": "squash"}, "fit must be"),
        ({"width": 64, "anchor": "top"}, "anchor must be"),
        ({"width": 64, "resample": "cubic"}, "resample must be"),
    ],
)
def test_a_bad_size_is_refused_by_name(knobs, complaint):
    with pytest.raises(ValueError, match=complaint):
        resize_settings(knobs)


def test_art_snaps_to_the_painted_grid_and_trims_to_the_sprite():
    frame = painted(critter(), 8)
    out, info = resize_set([frame], resize_settings({"art": True}))
    assert info["art_pixel"] == 8
    assert info["from"] == [160, 160]
    # The 10x12 box of art pixels, its margin gone.
    assert out[0].size == (10, 12)
    assert info["content"] == info["to"] == [10, 12]
    assert out[0].getpixel((0, 0)) == INK
    assert out[0].getpixel((5, 6)) == SHADES[(9 * 7 + 12 * 3) % 3]


def test_the_whole_set_shares_one_trim_box_so_a_walk_stays_registered():
    still = painted(critter(at=(4, 6)), 4, blur=0)
    stepped = painted(critter(at=(6, 6)), 4, blur=0)
    out, info = resize_set([still, stepped], resize_settings({"art": True}))
    assert info["content"] == [12, 12]
    assert out[0].size == out[1].size == (12, 12)
    # The first frame's box starts at the left edge, the second's two pixels in.
    assert out[0].getpixel((0, 0)) == INK and out[0].getpixel((11, 0))[3] == 0
    assert out[1].getpixel((0, 0))[3] == 0 and out[1].getpixel((2, 0)) == INK


def test_a_faint_haze_does_not_hold_the_trim_open():
    hazy = critter()
    hazy.putpixel((0, 0), (255, 255, 255, 5))
    hazy.putpixel((19, 19), (255, 255, 255, 8))
    settings = resize_settings({"width": 10, "height": 12, "resample": "nearest"})
    _, info = resize_set([hazy], settings)
    assert info["content"] == [10, 12]


def test_pad_fits_inside_and_the_feet_anchor_keeps_the_ground_line():
    frame = painted(critter(size=(10, 12)), 8)
    settings = resize_settings({"width": 24, "height": 24, "anchor": "feet"})
    out, info = resize_set([frame], settings)
    assert out[0].size == (24, 24) and info["to"] == [24, 24]
    alpha = out[0].getchannel("A")
    # 10x12 doubled is 20x24: two columns of padding each side, none above or below.
    assert alpha.getbbox() == (2, 0, 22, 24)

    centred, _ = resize_set([frame], resize_settings({"width": 30, "height": 30, "fit": "pad"}))
    left, top, right, bottom = centred[0].getchannel("A").getbbox()
    # An odd gap leaves the extra pixel on the right or the bottom.
    assert 0 <= (30 - right) - left <= 1 and 0 <= (30 - bottom) - top <= 1


def test_feet_rest_on_the_bottom_edge_when_there_is_room_above():
    frame = painted(critter(size=(12, 6)), 8)
    out, _ = resize_set([frame], resize_settings({"width": 24, "height": 24, "anchor": "feet"}))
    assert out[0].getchannel("A").getbbox()[3] == 24


def test_crop_covers_the_size_and_stretch_ignores_the_aspect():
    frame = painted(critter(size=(10, 12)), 8)
    cropped, _ = resize_set([frame], resize_settings({"width": 20, "height": 20, "fit": "crop"}))
    assert cropped[0].getchannel("A").getbbox() == (0, 0, 20, 20)
    stretched, _ = resize_set(
        [frame], resize_settings({"width": 30, "height": 12, "fit": "stretch"})
    )
    assert stretched[0].size == (30, 12)
    assert stretched[0].getchannel("A").getbbox() == (0, 0, 30, 12)


def test_snap_keeps_hard_pixels_and_smooth_blends_them():
    frame = painted(critter(), 8)
    snapped, _ = resize_set([frame], resize_settings({"width": 20, "height": 24}))
    assert set(snapped[0].getchannel("A").get_flattened_data()) <= {0, 255}
    smooth, info = resize_set(
        [frame], resize_settings({"width": 7, "height": 7, "resample": "smooth"})
    )
    assert info["resample_used"] == "smooth"
    assert len(set(smooth[0].getchannel("A").get_flattened_data()) - {0, 255}) > 0


def test_an_uneven_step_says_so_and_names_an_even_size():
    frame = painted(critter(size=(10, 10)), 8)
    _, info = resize_set([frame], resize_settings({"width": 16, "height": 16}))
    assert info["note"].startswith("note: 10×10 to 16×16 is not a whole step")
    assert "20×20 keeps them even" in info["note"] and "or art" in info["note"]
    _, even = resize_set([frame], resize_settings({"width": 20, "height": 20}))
    assert even["note"] is None
    _, down = resize_set(
        [painted(critter(at=(2, 2), size=(16, 16)), 4)], resize_settings({"width": 6, "height": 6})
    )
    assert "4×4 keeps them even" in down["note"]


def test_without_a_pixel_grid_snap_falls_back_to_nearest_and_says_so():
    flat = Image.new("RGBA", (40, 40), (0, 0, 0, 0))
    for y in range(5, 35):
        for x in range(10, 30):
            flat.putpixel((x, y), BODY)
    out, info = resize_set([flat], resize_settings({"width": 10, "height": 10}))
    assert info["art_pixel"] == 1 and info["resample_used"] == "nearest"
    assert "no pixel grid found" in info["note"]
    assert out[0].size == (10, 10)
    kept, art = resize_set([flat], resize_settings({"art": True}))
    assert kept[0].size == (20, 30) and "keep their own size" in art["note"]


def test_trim_off_keeps_the_whole_frame_and_an_empty_set_is_left_whole():
    frame = painted(critter(), 8)
    out, info = resize_set([frame], resize_settings({"art": True, "trim": False}))
    assert out[0].size == (20, 20) and info["content"] == [20, 20]
    empty = Image.new("RGBA", (16, 16), (0, 0, 0, 0))
    out, info = resize_set([empty], resize_settings({"width": 8, "resample": "nearest"}))
    assert out[0].size == (8, 8) and info["content"] == [16, 16]
    assert resize_set([], resize_settings({"width": 8}))[0] == []


def test_a_sprite_nothing_divides_is_pointed_at_art_rather_than_an_even_size():
    # 13x17 art pixels share no divisor, so no smaller size keeps them even.
    frame = painted(critter(width=20, height=24, at=(2, 2), size=(13, 17)), 4)
    _, info = resize_set([frame], resize_settings({"width": 8, "height": 8}))
    assert info["note"].endswith("art keeps every pixel even")


def test_a_sprite_that_drifts_by_a_screen_pixel_does_not_jump_by_an_art_pixel():
    sprite = critter(10, 12, at=(0, 0)).resize((80, 96), Image.Resampling.NEAREST)
    frames = []
    for x in (32, 31, 32, 33):
        frame = Image.new("RGBA", (160, 160), (0, 0, 0, 0))
        frame.alpha_composite(sprite, (x, 32))
        frames.append(frame)

    out, info = resize_set(frames, resize_settings({"art": True}))

    assert info["art_pixel"] == 8
    assert info["to"] == [10, 12]
    assert all(frame.tobytes() == out[0].tobytes() for frame in out)
