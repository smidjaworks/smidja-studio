"""Snapping colours to a bit depth, and their levels and packed values."""

import numpy as np
import pytest
from palette_extractor import DEPTHS, depth_of, from_levels, pack, snap, to_levels


@pytest.mark.parametrize("bits", list(DEPTHS))
def test_black_and_white_survive_every_depth(bits):
    ends = np.array([[0, 0, 0], [255, 255, 255]], dtype=np.uint8)
    assert snap(ends, bits).tolist() == ends.tolist()


@pytest.mark.parametrize("bits", list(DEPTHS))
def test_the_channel_bits_add_up_to_the_depth(bits):
    assert sum(DEPTHS[bits].channels) == bits


def test_24_bit_changes_nothing():
    colours = np.array([[1, 2, 3], [128, 127, 254]], dtype=np.uint8)
    assert snap(colours, 24).tolist() == colours.tolist()
    assert to_levels(colours, 24).tolist() == colours.tolist()


def test_rgb565_keeps_more_green_than_red():
    levels = to_levels(np.array([[255, 255, 255]]), 16)
    assert levels.tolist() == [[31, 63, 31]]


def test_a_level_spreads_back_over_0_to_255():
    # Mega Drive: 3 bits a channel, levels 0-7, so level 4 is 4 * 255 / 7 = 145.7.
    assert from_levels(np.array([[4, 4, 4]]), 9).tolist() == [[146, 146, 146]]


def test_snapping_rounds_to_the_nearest_level():
    # 2 bits: levels sit at 0, 85, 170, 255. 42 is nearer 0, 43 nearer 85.
    snapped = snap(np.array([[42, 43, 200]], dtype=np.uint8), 6)
    assert snapped.tolist() == [[0, 85, 170]]


def test_snapping_twice_is_snapping_once():
    rng = np.random.default_rng(1)
    colours = rng.integers(0, 256, (200, 3), dtype=np.uint8)
    for bits in DEPTHS:
        once = snap(colours, bits)
        assert snap(once, bits).tolist() == once.tolist()


def test_packing_puts_red_high_and_blue_low():
    assert pack((31, 0, 0), 16) == 0b11111_000000_00000
    assert pack((0, 63, 0), 16) == 0b00000_111111_00000
    assert pack((0, 0, 31), 16) == 0b11111
    assert pack((0x12, 0x34, 0x56), 24) == 0x123456


def test_an_unknown_depth_is_refused():
    with pytest.raises(ValueError, match="depth must be one of"):
        depth_of(10)
