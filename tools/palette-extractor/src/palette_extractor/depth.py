"""Colour depths: how many bits each of red, green and blue keeps.

A colour is snapped to a depth by rounding each channel to the nearest of its
levels and spreading those levels back over 0-255, so ``#ffffff`` stays white
and ``#000000`` black at every depth. The snapped colour is what an 8-bit image
would show; ``levels`` are the channel values the hardware would store.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class Depth:
    """A colour depth: its total bits, its name and the bits of each channel."""

    bits: int
    name: str
    channels: tuple[int, int, int]

    @property
    def maxima(self) -> tuple[int, int, int]:
        """The highest level of each channel (31, 63, 31 for rgb565)."""
        red, green, blue = self.channels
        return (1 << red) - 1, (1 << green) - 1, (1 << blue) - 1


# By total bits, the flag's value. The notes are what each is known from, so the
# help can say which to pick for a target.
DEPTHS = {
    24: Depth(24, "rgb888", (8, 8, 8)),
    16: Depth(16, "rgb565", (5, 6, 5)),
    15: Depth(15, "rgb555", (5, 5, 5)),
    12: Depth(12, "rgb444", (4, 4, 4)),
    9: Depth(9, "rgb333", (3, 3, 3)),
    8: Depth(8, "rgb332", (3, 3, 2)),
    6: Depth(6, "rgb222", (2, 2, 2)),
}

DEPTH_NOTES = {
    24: "full colour, 8 bits a channel",
    16: "16-bit high colour, 5-6-5",
    15: "15-bit: SNES, GBA, 5-5-5",
    12: "12-bit: Amiga OCS, 4-4-4",
    9: "9-bit: Mega Drive, 3-3-3",
    8: "8-bit: 3-3-2 in one byte",
    6: "6-bit: Master System, 2-2-2",
}


def depth_of(bits: int | Depth) -> Depth:
    """The :class:`Depth` for a bit count (or the depth itself)."""
    if isinstance(bits, Depth):
        return bits
    try:
        return DEPTHS[bits]
    except KeyError:
        known = ", ".join(str(b) for b in DEPTHS)
        raise ValueError(f"depth must be one of {known}") from None


def to_levels(rgb: np.ndarray, depth: int | Depth) -> np.ndarray:
    """Each channel of ``rgb`` (an (N, 3) array of 0-255) as the nearest level of ``depth``."""
    maxima = np.array(depth_of(depth).maxima, dtype=np.float64)
    scaled = np.asarray(rgb, dtype=np.float64) * maxima / 255.0
    return np.floor(scaled + 0.5).astype(np.int64)  # half up, not numpy's half to even


def from_levels(levels: np.ndarray, depth: int | Depth) -> np.ndarray:
    """The 0-255 colour each row of ``levels`` stands for, as uint8."""
    maxima = np.array(depth_of(depth).maxima, dtype=np.float64)
    spread = np.asarray(levels, dtype=np.float64) * 255.0 / maxima
    return np.floor(spread + 0.5).astype(np.uint8)


def snap(rgb: np.ndarray, depth: int | Depth) -> np.ndarray:
    """``rgb`` rounded to the colours ``depth`` can show, still 0-255."""
    return from_levels(to_levels(rgb, depth), depth)


def pack(levels: tuple[int, int, int], depth: int | Depth) -> int:
    """One colour's levels as the integer the hardware stores: red high, blue low."""
    _, green_bits, blue_bits = depth_of(depth).channels
    red, green, blue = (int(level) for level in levels)
    return (red << (green_bits + blue_bits)) | (green << blue_bits) | blue
