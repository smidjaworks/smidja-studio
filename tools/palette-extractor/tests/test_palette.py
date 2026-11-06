"""Choosing a palette: the methods, the alpha threshold, the depth and the order."""

import numpy as np
import pytest
from conftest import blocks
from palette_extractor import METHODS, extract_palette, luminance, reduce, swatch

RED, GREEN, BLUE, WHITE, BLACK = (255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 255), (0, 0, 0)


def hexes(palette):
    return [c.hex for c in palette.colours]


@pytest.mark.parametrize("method", METHODS)
def test_an_image_with_few_colours_gives_them_back_exactly(method):
    palette = extract_palette([blocks([RED, GREEN, BLUE])], colors=16, method=method)
    assert sorted(hexes(palette)) == ["#0000ff", "#00ff00", "#ff0000"]
    assert palette.distinct == 3


@pytest.mark.parametrize("method", ["median-cut", "octree", "kmeans"])
def test_many_colours_come_down_to_at_most_the_count(method):
    rng = np.random.default_rng(7)
    pixels = rng.integers(0, 256, (5000, 3), dtype=np.uint8)
    palette = extract_palette([pixels], colors=8, method=method)
    assert 1 <= len(palette.colours) <= 8
    assert sum(c.pixels for c in palette.colours) == 5000


@pytest.mark.parametrize("method", ["median-cut", "kmeans"])
def test_two_clusters_give_a_colour_near_each(method):
    rng = np.random.default_rng(3)
    reds = np.clip(rng.normal((200, 30, 30), 6, (400, 3)), 0, 255).astype(np.uint8)
    blues = np.clip(rng.normal((30, 30, 200), 6, (400, 3)), 0, 255).astype(np.uint8)
    palette = extract_palette([np.concatenate([reds, blues])], colors=2, method=method)
    found = sorted(c.rgb for c in palette.colours)
    assert abs(found[0][2] - 200) < 15 and abs(found[1][0] - 200) < 15


def test_exact_refuses_more_colours_than_asked_for():
    with pytest.raises(ValueError, match="4 distinct colours and --colors is 2"):
        extract_palette([blocks([RED, GREEN, BLUE, WHITE])], colors=2, method="exact")


def test_reduce_refuses_an_unknown_method():
    with pytest.raises(ValueError, match="method must be one of"):
        reduce(np.zeros((1, 3), np.uint8), np.ones(1, np.int64), 4, "popularity")


def test_faint_pixels_are_not_counted():
    image = blocks([RED, (0, 255, 0, 60), BLUE], transparent=2)
    palette = extract_palette([image], alpha_threshold=128)
    assert sorted(hexes(palette)) == ["#0000ff", "#ff0000"]


def test_threshold_zero_counts_every_pixel():
    image = blocks([RED], transparent=1)
    palette = extract_palette([image], alpha_threshold=0)
    assert sorted(hexes(palette)) == ["#000000", "#ff0000"]


def test_a_fully_clear_image_is_refused():
    with pytest.raises(ValueError, match="no pixel has alpha 128"):
        extract_palette([blocks([], transparent=2)])


def test_the_depth_merges_colours_it_cannot_tell_apart():
    # 2 bits a channel: both reds snap to #ff0000.
    palette = extract_palette([blocks([(255, 0, 0), (240, 10, 5), BLUE])], depth=6)
    assert sorted(hexes(palette)) == ["#0000ff", "#ff0000"]
    red = next(c for c in palette.colours if c.hex == "#ff0000")
    assert red.levels == (3, 0, 0) and red.packed == 0b11_00_00


def test_every_colour_the_method_returns_is_snapped():
    rng = np.random.default_rng(5)
    pixels = rng.integers(0, 256, (3000, 3), dtype=np.uint8)
    palette = extract_palette([pixels], colors=12, method="kmeans", depth=9)
    allowed = {round(level * 255 / 7) for level in range(8)}
    assert all(set(c.rgb) <= allowed for c in palette.colours)


def test_shares_and_pixels_add_up():
    palette = extract_palette([blocks([RED, RED, RED, BLUE])])
    assert [(c.hex, c.pixels, c.share) for c in palette.colours] == [
        ("#ff0000", 192, 0.75),
        ("#0000ff", 64, 0.25),
    ]
    assert palette.pixels == 256


def test_order_luminance_runs_dark_to_light():
    palette = extract_palette([blocks([WHITE, BLUE, RED, BLACK, GREEN])], order="luminance")
    assert hexes(palette) == ["#000000", "#0000ff", "#ff0000", "#00ff00", "#ffffff"]
    assert luminance(BLACK) == 0 and luminance(WHITE) == pytest.approx(1)


def test_order_hue_puts_greys_first_then_the_wheel():
    grey = (128, 128, 128)
    palette = extract_palette([blocks([BLUE, WHITE, GREEN, grey, RED, BLACK])], order="hue")
    assert hexes(palette) == ["#000000", "#808080", "#ffffff", "#ff0000", "#00ff00", "#0000ff"]


def test_several_images_share_one_palette():
    palette = extract_palette([blocks([RED]), blocks([BLUE]), blocks([RED])])
    assert hexes(palette) == ["#ff0000", "#0000ff"]


def test_the_swatch_is_a_square_per_colour_sixteen_to_a_row():
    rng = np.random.default_rng(2)
    pixels = rng.integers(0, 256, (4000, 3), dtype=np.uint8)
    palette = extract_palette([pixels], colors=20, method="kmeans")
    picture = swatch(palette)
    rows = -(-len(palette.colours) // 16)
    assert picture.size == (16 * 32, rows * 32)
    assert picture.getpixel((5, 5))[:3] == palette.colours[0].rgb


@pytest.mark.parametrize(
    "settings,message",
    [
        ({"colors": 0}, "colors must be 1 to 256"),
        ({"colors": 257}, "colors must be 1 to 256"),
        ({"method": "magic"}, "method must be one of"),
        ({"depth": 7}, "depth must be one of"),
        ({"alpha_threshold": 256}, "alpha threshold must be 0 to 255"),
        ({"order": "random"}, "order must be one of"),
    ],
)
def test_settings_out_of_range_are_refused(settings, message):
    with pytest.raises(ValueError, match=message):
        extract_palette([blocks([RED])], **settings)
