"""Roles and importance: which colours a character is made of, and which stand out."""

import numpy as np
import pytest
from conftest import blocks
from palette_extractor import Colour, assign_roles, extract_palette, to_lab


def colour(rgb, pixels, total):
    return Colour(rgb=rgb, levels=rgb, packed=0, pixels=pixels, share=round(pixels / total, 4))


def roles(palette):
    return {c.hex: c.role for c in palette.colours}


def character(skin=40, hair=30, outfit=20, shade=8, eye=2):
    """Bands in proportion: a skin tone, red hair, a dark outfit, a hair shade and a blue eye."""
    bands = (
        [(232, 196, 170)] * skin
        + [(190, 40, 30)] * hair
        + [(40, 30, 50)] * outfit
        + [(170, 35, 28)] * shade
        + [(30, 120, 230)] * eye
    )
    return blocks(bands, size=4)


def test_the_largest_colours_covering_half_are_dominant():
    palette = extract_palette([character()])
    assert roles(palette)["#e8c4aa"] == "dominant"
    assert roles(palette)["#be281e"] == "dominant"
    assert roles(palette)["#281e32"] == "secondary"


def test_a_small_saturated_distinct_colour_is_an_accent():
    assert roles(extract_palette([character()]))["#1e78e6"] == "accent"


def test_a_speck_is_never_an_accent():
    image = blocks([(230, 200, 170)] * 1999 + [(30, 120, 230)], size=1)
    assert roles(extract_palette([image]))["#1e78e6"] == "detail"


def test_a_shade_of_a_larger_colour_is_only_detail():
    # The darker hair step covers 8% but sits close to the hair; at 4% it is detail.
    palette = extract_palette([character(shade=4, skin=44)])
    assert roles(palette)["#aa231c"] == "detail"


def test_one_colour_alone_is_dominant_and_fully_important():
    [only] = extract_palette([blocks([(10, 200, 10)])]).colours
    assert only.role == "dominant" and only.importance == pytest.approx(1.0)


def test_never_more_than_three_dominant():
    even = [(255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 0), (0, 255, 255), (255, 0, 255)]
    palette = extract_palette([blocks(even)])
    assert sum(c.role == "dominant" for c in palette.colours) == 3


def test_a_dominant_colour_over_half_stands_alone():
    palette = extract_palette([blocks([(200, 0, 0)] * 6 + [(0, 0, 200)] * 4)])
    assert roles(palette) == {"#c80000": "dominant", "#0000c8": "secondary"}


def test_the_accent_outranks_a_larger_dull_colour_by_importance():
    palette = extract_palette([character()], order="importance")
    order = [c.hex for c in palette.colours]
    assert order.index("#1e78e6") < order.index("#aa231c")
    # The red hair covers less than the skin but is far more colourful.
    assert order[0] == "#be281e"


def test_importance_stays_between_0_and_1():
    rng = np.random.default_rng(4)
    pixels = rng.integers(0, 256, (3000, 3), dtype=np.uint8)
    palette = extract_palette([pixels], colors=32)
    assert all(0 <= c.importance <= 1 for c in palette.colours)
    assert {c.role for c in palette.colours} <= {"dominant", "secondary", "accent", "detail"}


def test_assign_roles_of_nothing_is_nothing():
    assert assign_roles([]) == []


def test_assign_roles_returns_largest_first():
    marked = assign_roles([colour((0, 0, 0), 1, 4), colour((255, 255, 255), 3, 4)])
    assert [c.pixels for c in marked] == [3, 1]


def test_lab_of_white_and_black():
    lab = to_lab(np.array([[255, 255, 255], [0, 0, 0]], dtype=np.float64))
    assert lab[0] == pytest.approx([100, 0, 0], abs=0.05)
    assert lab[1] == pytest.approx([0, 0, 0], abs=0.05)


def test_keep_accents_brings_a_small_bright_colour_into_a_short_palette():
    folded = {c.hex for c in extract_palette([character()], colors=3, method="kmeans").colours}
    kept = {c.hex for c in extract_palette([character()], colors=3, accents="keep").colours}
    assert "#1e78e6" not in folded
    assert "#1e78e6" in kept and len(kept) == 3


def test_kept_colours_still_share_out_every_pixel():
    palette = extract_palette([character()], colors=3, accents="keep")
    assert sum(c.pixels for c in palette.colours) == palette.pixels


def test_exact_keeps_every_colour_whatever_the_accents():
    image = character()
    kept = extract_palette([image], colors=8, method="exact", accents="keep")
    plain = extract_palette([image], colors=8, method="exact")
    assert [c.hex for c in kept.colours] == [c.hex for c in plain.colours]


def test_an_unknown_accents_is_refused():
    with pytest.raises(ValueError, match="accents must be one of fold, keep"):
        extract_palette([character()], accents="drop")


def test_importance_is_a_plain_float():
    assert all(type(c.importance) is float for c in extract_palette([character()]).colours)
