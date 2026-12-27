import numpy as np
import pytest
from PIL import Image

from background_remover.color import (
    is_key_colour,
    median_background,
    parse_color,
    sample_background,
    sample_checker,
)


def test_parse_hex_name_and_triple():
    assert parse_color("#2b8a3e") == (43, 138, 62)
    assert parse_color("white") == (255, 255, 255)
    assert parse_color(" 43,138,62 ") == (43, 138, 62)


def test_alpha_is_dropped():
    # The key colour is never drawn, only compared, so its opacity is noise.
    assert parse_color("#2b8a3e80") == (43, 138, 62)
    assert parse_color("43,138,62,128") == (43, 138, 62)


@pytest.mark.parametrize("value", ["", "puce-ish", "300,0,0", "1,2", "#gg0000"])
def test_nonsense_is_refused(value):
    with pytest.raises(ValueError):
        parse_color(value)


def test_sample_takes_the_commonest_border_colour():
    image = Image.new("RGBA", (32, 32), (0, 255, 0, 255))
    image.paste((10, 20, 30, 255), (8, 8, 24, 24))

    assert sample_background(image) == (0, 255, 0)


def test_the_subject_does_not_win_by_covering_the_middle():
    # Most of the picture is the subject; only the ring around it is background.
    image = Image.new("RGBA", (32, 32), (255, 0, 255, 255))
    image.paste((10, 20, 30, 255), (1, 1, 31, 31))

    assert sample_background(image) == (255, 0, 255)


def test_the_top_alone_is_sampled_when_the_picture_stands_on_the_other_edges():
    image = Image.new("RGBA", (32, 32), (10, 20, 30, 255))
    image.paste((0, 255, 0, 255), (0, 0, 32, 6))

    assert sample_background(image) == (10, 20, 30)
    assert sample_background(image, sample_from="top") == (0, 255, 0)


def test_a_transparent_border_has_nothing_to_sample():
    with pytest.raises(ValueError):
        sample_background(Image.new("RGBA", (8, 8), (255, 255, 255, 0)))


def _noisy_white(size=64, seed=0):
    import numpy as np

    rng = np.random.default_rng(seed)
    pixels = np.full((size, size, 4), 255, np.int16)
    pixels[..., :3] -= rng.integers(0, 10, (size, size, 3)).astype(np.int16)
    return Image.fromarray(pixels.astype("uint8"), "RGBA")


def test_a_flat_but_noisy_border_counts_as_flat():
    from background_remover.color import border_flatness, is_busy

    share, colour = border_flatness(_noisy_white())
    assert share > 0.98
    assert all(c > 240 for c in colour)
    assert not is_busy(_noisy_white())


def test_a_border_half_covered_by_scenery_is_busy():
    from PIL import ImageDraw

    from background_remover.color import border_flatness, is_busy

    image = _noisy_white()
    ImageDraw.Draw(image).rectangle(
        (0, 32, 63, 63), fill=(60, 120, 40, 255)
    )  # grass along the bottom
    share, _ = border_flatness(image)
    assert 0.4 < share < 0.75
    assert is_busy(image)


def test_a_transparent_border_has_nothing_left_to_key():
    from background_remover.color import border_flatness, is_busy

    assert border_flatness(Image.new("RGBA", (16, 16), (0, 0, 0, 0))) == (1.0, None)
    assert not is_busy(Image.new("RGBA", (16, 16), (0, 0, 0, 0)))


def test_the_median_is_the_noisy_background_where_the_commonest_colour_is_a_flat_post():
    noise = np.random.default_rng(3).integers(-9, 10, (60, 80, 3))
    pixels = np.clip(np.array((0, 220, 0)) + noise, 0, 255).astype(np.uint8)
    pixels[20:, 30:50] = (90, 60, 30)
    image = Image.fromarray(pixels)

    assert sample_background(image) == (90, 60, 30)
    red, green, blue = median_background([image])
    assert red < 12 and abs(green - 220) < 4 and blue < 12


def test_the_median_is_taken_over_all_the_pictures_and_none_where_nothing_shows():
    clear = Image.new("RGBA", (16, 16), (0, 0, 0, 0))
    reds = [Image.new("RGB", (16, 16), (red, 0, 0)) for red in (10, 200, 30)]

    assert median_background([*reds, clear]) == (30, 0, 0)
    assert median_background([clear]) is None
    assert median_background([]) is None


def test_the_median_of_the_top_leaves_out_the_ground():
    image = Image.new("RGB", (16, 32), (0, 0, 200))
    image.paste((90, 60, 30), (0, 20, 16, 32))

    assert median_background([image], sample_from="top") == (0, 0, 200)
    with pytest.raises(ValueError, match="sample_from"):
        median_background([image], sample_from="left")


def painted_checkerboard(size=32, square=4, light=(250, 250, 250), dark=(200, 200, 200)):
    image = Image.new("RGBA", (size, size), (*light, 255))
    for y in range(0, size, square):
        for x in range(0, size, square):
            if (x // square + y // square) % 2:
                image.paste((*dark, 255), (x, y, x + square, y + square))
    return image


def test_sample_checker_finds_both_squares():
    first, second = sample_checker(painted_checkerboard())

    assert {first, second} == {(250, 250, 250), (200, 200, 200)}


def test_sample_checker_refuses_a_border_of_one_colour():
    with pytest.raises(ValueError, match="not a checkerboard"):
        sample_checker(Image.new("RGBA", (16, 16), (255, 255, 255, 255)))


def test_sample_checker_does_not_split_one_noisy_colour_into_two():
    image = Image.new("RGBA", (16, 16), (255, 255, 255, 255))
    for x in range(0, 16, 2):
        image.putpixel((x, 0), (247, 249, 246, 255))  # grain across a bin edge

    with pytest.raises(ValueError):
        sample_checker(image)


@pytest.mark.parametrize(
    ("rgb", "is_key"),
    [
        ((254, 51, 229), True),  # what Qwen Image painted for "magenta"
        ((254, 77, 178), True),
        ((59, 205, 60), True),  # and for "green"
        ((255, 0, 255), True),
        ((90, 30, 160), False),  # a purple
        ((220, 30, 40), False),
        ((250, 200, 230), False),  # a pale pink
        ((250, 250, 250), False),
    ],
)
def test_which_colours_are_made_to_be_keyed(rgb, is_key):
    assert is_key_colour(rgb) is is_key
