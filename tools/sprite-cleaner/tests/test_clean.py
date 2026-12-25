"""The checks themselves, on pictures small enough to read."""

import numpy as np
import pytest
from PIL import Image

from sprite_cleaner import CleanError, CleanSettings, clean, find_groups, is_cut

RED = (200, 30, 40, 255)
WHITE = (250, 250, 250, 255)
CLEAR = (0, 0, 0, 0)


def sprite(size=20, box=(5, 5, 15, 15)):
    """A red square on nothing."""
    image = Image.new("RGBA", (size, size), CLEAR)
    image.paste(RED, box)
    return image


def dotted(*dots, colour=RED, image=None):
    image = image or sprite()
    for dot in dots:
        image.putpixel(dot, colour)
    return image


def only(**on):
    """Settings with every check off but the ones named."""
    return CleanSettings(**{"speck_size": 0, "hole_size": 0, **on})


def white(**on):
    """Only leftovers of a white background."""
    return only(background=(255, 255, 255), **on)


def kinds(done):
    return [find.kind for find in done.finds]


def test_groups_touch_at_corners_only_when_asked():
    mask = np.eye(4, dtype=bool)
    assert find_groups(mask).sizes.tolist() == [0, 4]
    assert find_groups(mask, diagonal=False).sizes.tolist() == [0, 1, 1, 1, 1]


def test_groups_join_through_a_later_row():
    # Two arms that only meet at the bottom are one group.
    mask = np.array([[1, 0, 1], [1, 0, 1], [1, 1, 1]], dtype=bool)
    assert find_groups(mask, diagonal=False).sizes.tolist() == [0, 7]


def test_groups_of_an_empty_mask():
    assert find_groups(np.zeros((3, 3), dtype=bool)).sizes.tolist() == [0]


def test_a_clean_sprite_comes_back_as_it_was():
    image = sprite()
    done = clean(image, CleanSettings(background=WHITE[:3], odd=True))
    assert done.finds == [] and done.image.tobytes() == image.tobytes()


def test_a_speck_goes_and_the_sprite_stays():
    done = clean(dotted((1, 1), (2, 2)))
    assert kinds(done) == ["speck"]
    assert done.finds[0].box == (1, 1, 2, 2) and done.finds[0].pixels == 2
    assert done.image.tobytes() == sprite().tobytes()


def test_a_speck_over_the_size_stays():
    done = clean(dotted((1, 1), (2, 1), (3, 1)), only(speck_size=2))
    assert done.finds == []


def test_the_largest_group_is_the_sprite_however_small():
    image = dotted((2, 2), (3, 2), (8, 8), image=Image.new("RGBA", (12, 12), CLEAR))
    done = clean(image)
    assert [find.box for find in done.finds] == [(8, 8, 1, 1)]
    assert done.image.getpixel((2, 2)) == RED


def test_a_pinhole_is_filled_with_a_colour_around_it():
    done = clean(dotted((8, 8), (9, 8), colour=CLEAR))
    assert kinds(done) == ["pinhole"]
    assert done.image.tobytes() == sprite().tobytes()


def test_a_gap_open_to_the_outside_is_no_pinhole():
    image = dotted((5, 8), colour=CLEAR)  # a notch in the left side
    assert clean(image).finds == []


def test_a_gap_in_the_corner_of_the_picture_is_no_pinhole():
    image = Image.new("RGBA", (6, 6), RED)
    image.putpixel((0, 0), CLEAR)
    assert clean(image).finds == []


def test_leftovers_need_the_background_named():
    image = dotted((4, 8), colour=WHITE)
    assert clean(image).finds == []
    done = clean(image, CleanSettings(background=(255, 255, 255)))
    assert kinds(done) == ["leftover"] and done.image.tobytes() == sprite().tobytes()


def test_the_background_need_only_be_about_right():
    image = dotted((4, 8), colour=(215, 220, 230, 255))
    named = {"background": (255, 255, 255), "fringe": False}
    assert kinds(clean(image, only(**named, tolerance=40))) == ["leftover"]
    assert clean(image, only(**named, tolerance=39)).finds == []


def test_an_enclosed_patch_is_an_eye_until_told_otherwise():
    image = dotted((9, 9), (10, 9), colour=WHITE)
    settings = {"background": (255, 255, 255)}
    done = clean(image, CleanSettings(**settings))
    assert done.finds == [] and done.enclosed == 1
    done = clean(image, CleanSettings(**settings, enclosed=True))
    # Cleared, then closed over: a hole that small is a pinhole.
    assert kinds(done) == ["leftover", "pinhole"] and done.enclosed == 0
    assert done.image.tobytes() == sprite().tobytes()


def test_a_large_patch_of_the_background_colour_is_a_part_of_the_sprite():
    image = sprite()
    image.paste(WHITE, (5, 5, 10, 10))  # 25 pixels, on the cut
    assert clean(image, only(background=(255, 255, 255))).finds == []


def outlined(fill, line=(20, 15, 25, 255)):
    """A square of ``fill`` with a dark line around it."""
    image = sprite()
    image.paste(line, (5, 5, 15, 15))
    image.paste(fill, (6, 6, 14, 14))
    return image


GREY = (150, 148, 152, 255)  # white and the outline, about half of each


def test_the_background_mixed_into_the_edge_goes_and_the_outline_stays():
    image = outlined(RED)
    done = clean(dotted(*[(4, y) for y in range(7, 12)], colour=GREY, image=image.copy()), white())
    assert [(find.kind, find.box) for find in done.finds] == [("leftover", (4, 7, 1, 5))]
    assert done.image.tobytes() == image.tobytes()


def test_a_blurred_edge_two_pixels_wide_goes_whole():
    image = outlined(RED)
    blur = dotted(*[(4, y) for y in range(7, 12)], colour=GREY, image=image.copy())
    blur = dotted(*[(3, y) for y in range(8, 11)], colour=WHITE, image=blur)
    assert clean(blur, white()).image.tobytes() == image.tobytes()


def test_a_fringe_on_a_tip_goes():
    # The line is one pixel wide, so no pixel of it lies behind the edge.
    line = [(9, y) for y in range(3, 9)]
    image = dotted(*line, colour=(20, 15, 25, 255), image=Image.new("RGBA", (20, 20), CLEAR))
    done = clean(dotted((9, 2), colour=GREY, image=image.copy()), white())
    assert done.image.tobytes() == image.tobytes()


@pytest.mark.parametrize("pale", [(235, 225, 195, 255), (215, 220, 240, 255), (150, 148, 152, 255)])
def test_a_pale_part_that_reaches_the_edge_is_the_sprite(pale):
    # A cream coat, a white tail in shadow, a grey boot: like the pixels behind them, no mix.
    image = outlined(RED)
    image.paste(pale, (5, 7, 9, 12))
    assert clean(image, white()).finds == []


def test_the_fringe_can_be_left():
    image = dotted((4, 8), colour=GREY, image=outlined(RED))
    assert clean(image, white(fringe=False)).finds == []


def test_a_kept_fringe_stays_and_the_others_go():
    image = dotted((4, 8), (15, 8), colour=GREY, image=outlined(RED))
    first = clean(image, white()).finds
    done = clean(image, white(), keep=[first[0].id])
    assert done.kept == [first[0]] and done.finds == [first[1]]


def test_an_odd_pixel_is_repainted_only_when_asked():
    image = dotted((9, 9), colour=(20, 200, 60, 255))
    assert clean(image).finds == []
    done = clean(image, CleanSettings(odd=True))
    assert kinds(done) == ["odd"] and done.image.tobytes() == sprite().tobytes()


def test_a_line_is_drawing_not_odd():
    image = dotted(*[(x, 9) for x in range(7, 13)], colour=(20, 200, 60, 255))
    assert clean(image, CleanSettings(odd=True)).finds == []


def test_a_kept_find_stays_and_the_rest_go():
    image = dotted((1, 1), (18, 18))
    first = clean(image).finds
    done = clean(image, keep=[first[0].id])
    assert done.kept == [first[0]] and done.finds == [first[1]]
    assert done.image.getpixel((1, 1)) == RED and done.image.getpixel((18, 18)) == CLEAR


def test_a_kept_pinhole_stays_open_beside_a_filled_one():
    image = dotted((7, 7), (12, 12), colour=CLEAR)
    done = clean(image, keep=["pinhole-7-7-1-1"])
    assert done.image.getpixel((7, 7)) == CLEAR and done.image.getpixel((12, 12)) == RED


def test_on_a_grid_sizes_and_boxes_are_said_in_their_own_units():
    art = dotted((1, 1), (9, 9), image=sprite())
    art.putpixel((9, 9), (20, 200, 60, 255))
    big = art.resize((160, 160), Image.Resampling.NEAREST)
    assert clean(big, CleanSettings(odd=True)).finds == []  # 64 screen pixels, no speck
    done = clean(big, CleanSettings(odd=True, grid=8))
    assert [(find.kind, find.box, find.pixels) for find in done.finds] == [
        ("speck", (8, 8, 8, 8), 1),
        ("odd", (72, 72, 8, 8), 1),
    ]
    assert done.image.tobytes() == sprite().resize((160, 160), 0).tobytes()


def test_a_box_on_a_grid_that_starts_inside_the_picture():
    # Many colours, so the grid shows: a flat square has too few edges to find one by.
    art = sprite()
    blocks = np.random.default_rng(3).integers(0, 255, (10, 10, 3), dtype=np.uint8)
    art.paste(Image.fromarray(blocks), (5, 5))
    dotted((1, 1), image=art)
    big = art.resize((160, 160), Image.Resampling.NEAREST).crop((3, 3, 160, 160))
    done = clean(big, CleanSettings(grid="auto"))
    assert done.grid is not None and (done.grid.cell, done.grid.x0) == (8, 5)
    assert [find.box for find in done.finds] == [(5, 5, 8, 8)]


def test_a_named_grid_size_starts_where_the_blocks_do_though_no_grid_is_detected():
    big = dotted((1, 1)).resize((160, 160), Image.Resampling.NEAREST).crop((3, 3, 160, 160))
    assert clean(big, CleanSettings(grid="auto")).grid is None
    done = clean(big, CleanSettings(grid=8))
    assert done.grid is not None and (done.grid.cell, done.grid.x0, done.grid.y0) == (8, 5, 5)
    assert [find.box for find in done.finds] == [(5, 5, 8, 8)]


def test_an_empty_picture_and_an_uncut_one():
    empty = Image.new("RGBA", (8, 8), CLEAR)
    assert clean(empty, CleanSettings(background=(0, 0, 0), odd=True)).finds == []
    assert is_cut(empty) and not is_cut(Image.new("RGB", (8, 8), "white"))


@pytest.mark.parametrize("size", [(1, 1), (2, 5), (3, 3)])
def test_a_tiny_picture_is_no_trouble(size):
    image = Image.new("RGBA", size, RED)
    done = clean(image, CleanSettings(background=(255, 255, 255), odd=True))
    assert done.image.tobytes() == image.tobytes()


@pytest.mark.parametrize(
    ("wrong", "code"),
    [
        ({"speck_size": -1}, "clean.negative"),
        ({"tolerance": 256}, "clean.out_of_range"),
        ({"grid": 0}, "clean.grid"),
        ({"grid": "big"}, "clean.grid"),
    ],
)
def test_a_wrong_setting_is_refused_with_a_code(wrong, code):
    with pytest.raises(CleanError) as refused:
        CleanSettings(**wrong)
    assert refused.value.code == code
