import pytest
from PIL import Image

from background_remover.color import parse_color, sample_background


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


def test_a_transparent_border_has_nothing_to_sample():
    with pytest.raises(ValueError):
        sample_background(Image.new("RGBA", (8, 8), (255, 255, 255, 0)))
