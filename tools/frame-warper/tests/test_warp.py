"""Pictures on the floor, on the walls, at four corners and made flat: which pixels, and what is
refused."""

from __future__ import annotations

from collections import Counter

import pytest
from conftest import BLUE, GREEN, RED, WHITE, opaque, quarters
from PIL import Image, ImageChops, ImageStat

from frame_warper import MAX_SIDE, WarpError, rise, warp_set, warp_settings
from frame_warper.quad import inverse, landed


def warped(image, **knobs):
    (made,), info = warp_set([image], warp_settings({"from": knobs.pop("source", None), **knobs}))
    return made, info


def test_a_drawing_lies_on_the_floor_with_its_top_left_corner_at_the_back():
    made, info = warped(quarters(), floor=[3, 2], tile=[120, 60])
    assert made.size == (300, 150)
    assert info["corners"] == [[[120, 0], [300, 90], [180, 150], [0, 60]]]
    # A pixel to the right is 180/80 across and 90/80 down; one down goes to the left.
    assert info["moves"] == [[2.25, -1.5, 120, 1.125, 0.75, 0, 0, 0, 1]]
    # The back, the right, the front and the left corner of the room's floor.
    spots = {(120, 6): RED, (290, 90): GREEN, (180, 143): BLUE, (10, 60): WHITE}
    assert {at: made.getpixel(at) for at in spots} == spots


@pytest.mark.parametrize("tile", [(120, 60), (64, 32), (100, 30), (33, 17)])
def test_tiles_side_by_side_leave_no_pixel_empty_and_share_none(tile):
    one, _ = warped(quarters(256, 256), floor=[2, 2], tile=tile)
    pixels, times = opaque(one), Counter()
    for right in range(3):
        for left in range(3):
            x, y = (right - left) * tile[0], (right + left) * tile[1]
            times.update((x + px, y + py) for px, py in pixels)
    assert set(times.values()) == {1}
    # Row by row there is no gap: each row is as many pixels as it is wide.
    rows: dict[int, list[int]] = {}
    for x, y in times:
        rows.setdefault(y, []).append(x)
    assert all(len(row) == max(row) - min(row) + 1 for row in rows.values())


def test_a_sign_reads_the_same_way_on_both_walls():
    on = {
        side: warped(quarters(), wall=side, wide=2, tile=[120, 60])[0] for side in ("left", "right")
    }
    # A tile's length is 60 across, 30 down and 73.5 high on a wall: a square drawing looks square.
    assert rise((120, 60)) == pytest.approx(73.4847, abs=1e-4)
    assert {side: image.size for side, image in on.items()} == {
        "left": (120, 207),
        "right": (120, 207),
    }
    assert on["right"].getpixel((5, 10)) == RED and on["left"].getpixel((5, 70)) == RED
    assert on["right"].getpixel((114, 65)) == GREEN and on["left"].getpixel((114, 10)) == GREEN
    # Upright edges stay upright.
    assert {x for x, _ in opaque(on["left"])} == set(range(120))


def test_a_height_said_is_the_height():
    _, info = warped(quarters(), wall="right", wide=1, high=50, tile=[120, 60])
    assert info["corners"] == [[[0, 0], [60, 30], [60, 80], [0, 50]]]


def test_corners_anywhere_give_the_box_round_them_and_where_it_is():
    made, info = warped(quarters(), corners=[[210, 330], [400, 300], [420, 480], [190, 460]])
    assert info["at"] == [190, 300] and made.size == (230, 180)
    assert info["corners"][0][0] == [20, 30]
    # Outside the frame's own corner is as good as inside it.
    away, elsewhere = warped(quarters(), corners=[[10, 30], [200, 0], [220, 180], [-10, 160]])
    assert elsewhere["at"] == [-10, 0] and away.tobytes() == made.tobytes()


def test_only_the_colours_drawn_are_there_and_no_pixel_is_half_clear():
    corners = [[3, 9], [90, 0], [120, 77], [0, 60]]
    made, _ = warped(quarters(), corners=corners)
    assert {p for _, p in made.getcolors()} == {RED, GREEN, BLUE, WHITE, (0, 0, 0, 0)}
    smooth, _ = warped(quarters(), corners=corners, resample="smooth")
    assert smooth.size == made.size and len(smooth.getcolors()) > 20


def test_a_smooth_edge_fades_and_does_not_darken():
    made, _ = warped(
        Image.new("RGB", (80, 80), RED[:3]),
        corners=[[3, 9], [90, 0], [120, 77], [0, 60]],
        resample="smooth",
    )
    there = [p for _, p in made.getcolors() if p[3]]
    assert {p[3] for p in there} > {255, 128}
    assert all(abs(a - b) <= 1 for p in there for a, b in zip(p[:3], RED))


def test_made_flat_again_it_is_the_drawing():
    drawing = quarters(240, 160)
    corners = [[30, 0], [380, 50], [330, 290], [0, 240]]
    pulled, _ = warped(drawing, corners=corners, resample="smooth")
    flat, _ = warped(pulled, source=corners, to=[240, 160], resample="smooth")
    off = ImageStat.Stat(ImageChops.difference(flat.convert("RGB"), drawing.convert("RGB"))).mean
    assert flat.size == (240, 160) and max(off) < 1


def test_only_a_part_is_taken_and_its_shape_makes_the_height():
    # The right half is taken: 40 wide and 80 high, so it hangs twice as high as it is wide.
    half = [[40, 0], [80, 0], [80, 80], [40, 80]]
    made, info = warped(quarters(), source=half, wall="right", wide=1, tile=[120, 60])
    assert {p for _, p in made.getcolors()} == {GREEN, BLUE, (0, 0, 0, 0)}
    assert info["corners"][0][3] == [0, 147]


def test_what_is_taken_from_outside_the_picture_is_clear():
    made, _ = warped(quarters(), source=[[-80, 0], [80, 0], [80, 80], [-80, 80]], to=[160, 80])
    assert made.getbbox() == (80, 0, 160, 80)


def test_a_vanishing_line_through_the_corner_of_the_picture_made_is_no_trouble():
    corners = [[90, 0], [120, 0], [0, 270], [0, 180]]
    made, info = warped(quarters(), corners=corners)
    there = tuple(info["moves"][0])
    assert abs(inverse(there)[8]) < 1e-6  # pyright: ignore[reportArgumentType]
    assert made.size == (120, 270) and len(opaque(made)) == pytest.approx(8100, abs=60)
    for spot, colour in (((20, 20), RED), ((60, 20), GREEN), ((60, 60), BLUE), ((20, 60), WHITE)):
        x, y = landed(there, spot)  # pyright: ignore[reportArgumentType]
        assert made.getpixel((int(x), int(y))) == colour


def test_a_mark_goes_where_its_pixel_went():
    drawing = Image.new("RGBA", (400, 300), RED)
    drawing.paste(BLUE, (300, 200, 304, 204))
    made, info = warped(drawing, corners=[[20, 0], [600, 90], [500, 420], [0, 300]])
    x, y = landed(tuple(info["moves"][0]), (302, 202))  # pyright: ignore[reportArgumentType]
    assert made.getpixel((int(x), int(y))) == BLUE


def test_a_large_drawing_and_the_one_given_are_left_alone():
    drawing = quarters(1024, 1024)
    before = drawing.tobytes()
    made, _ = warped(drawing, floor=[1, 1], tile=[64, 32], resample="smooth")
    assert made.size == (64, 32) and drawing.tobytes() == before


SQUARE = [[0, 0], [9, 0], [9, 9], [0, 9]]


@pytest.mark.parametrize(
    "knobs, code",
    [
        ({}, "warp.choose_one"),
        ({"floor": [1, 1], "corners": SQUARE, "tile": [64, 32]}, "warp.choose_one"),
        ({"floor": [1, 1]}, "warp.no_tile"),
        ({"floor": [1], "tile": [64, 32]}, "warp.malformed"),
        ({"floor": [0, 1], "tile": [64, 32]}, "warp.not_above"),
        ({"floor": [1, float("nan")], "tile": [64, 32]}, "warp.not_number"),
        ({"floor": [1, True], "tile": [64, 32]}, "warp.not_number"),
        ({"floor": [1, 99999], "tile": [64, 32]}, "warp.too_far"),
        ({"floor": [1, 1], "tile": [64.5, 32]}, "warp.not_whole"),
        ({"floor": [1, 1], "tile": [32, 64]}, "warp.tile_shape"),
        ({"floor": [1, 1], "tile": [64, 32], "wide": 2}, "warp.only_with"),
        ({"wall": "back", "wide": 1, "tile": [64, 32]}, "warp.wall_unknown"),
        ({"wall": "left", "tile": [64, 32]}, "warp.no_width"),
        ({"wall": "left", "wide": 1, "tile": [64, 64]}, "warp.tile_shape"),
        ({"wall": "left", "wide": 1, "high": -4, "tile": [64, 32]}, "warp.not_above"),
        ({"corners": SQUARE[:3]}, "warp.malformed"),
        ({"corners": [[0, 0], [9, 9], [9, 0], [0, 9]]}, "warp.corners_order"),
        ({"corners": SQUARE, "tile": [64, 32]}, "warp.only_with"),
        ({"to": [9, 9]}, "warp.no_from"),
        ({"to": [9, 9], "from": SQUARE[::-1]}, "warp.corners_order"),
        ({"corners": SQUARE, "resample": "bicubic"}, "warp.resample_unknown"),
    ],
)
def test_settings_it_cannot_use_are_refused_with_a_code(knobs, code):
    with pytest.raises(WarpError) as refused:
        warp_settings(knobs)
    assert refused.value.code == code


def test_what_cannot_be_made_is_refused():
    with pytest.raises(WarpError, match="there are no frames"):
        warp_set([], warp_settings({"corners": SQUARE}))
    with pytest.raises(WarpError) as refused:
        warped(quarters(), floor=[60, 60], tile=[120, 60])
    assert refused.value.code == "warp.size_range"
    assert refused.value.params["max"] == MAX_SIDE
    beside = [[80, 0], [99, 0], [99, 9], [80, 9]]
    with pytest.raises(WarpError, match="miss frame 0") as refused:
        warped(quarters(), source=beside, to=[9, 9])
    assert refused.value.code == "warp.misses"
