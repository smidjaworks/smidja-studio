"""Reducing a set of colours to a palette of at most N.

Every method works on the distinct colours and how many pixels each covers, so
a 4K render costs what its colours cost, not what its pixels do.
"""

from __future__ import annotations

import numpy as np
from PIL import Image

METHODS = ("median-cut", "octree", "kmeans", "exact")

# Rows of colours compared against the palette at once. 8192 x 256 x 3 floats is
# about 25 MB, which keeps a 256-colour palette over a busy photo in memory.
_CHUNK = 8192

# k-means stops after this many passes even if colours are still moving; by then
# a pass moves them by less than a level.
KMEANS_PASSES = 16


def distinct(pixels: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """The distinct colours of ``pixels`` ((N, 3) uint8) and how many pixels each covers."""
    keys = _keys(pixels)
    unique, counts = np.unique(keys, return_counts=True)
    return _rgb(unique), counts


def nearest(colours: np.ndarray, palette: np.ndarray) -> np.ndarray:
    """For each colour, the index of the closest palette entry (plain RGB distance)."""
    reference = palette.astype(np.float32)
    found = np.empty(len(colours), dtype=np.int64)
    for start in range(0, len(colours), _CHUNK):
        rows = colours[start : start + _CHUNK].astype(np.float32)
        gaps = ((rows[:, None, :] - reference[None, :, :]) ** 2).sum(axis=2)
        found[start : start + _CHUNK] = gaps.argmin(axis=1)
    return found


def reduce(colours: np.ndarray, counts: np.ndarray, size: int, method: str) -> np.ndarray:
    """At most ``size`` colours standing for ``colours`` weighted by ``counts``.

    ``exact`` keeps the colours as they are and refuses when there are more than
    ``size``. The others return the colours as they are when they already fit.
    """
    if method not in METHODS:
        raise ValueError(f"method must be one of {', '.join(METHODS)}")
    if len(colours) <= size:
        return colours.copy()
    if method == "exact":
        raise ValueError(
            f"the image has {len(colours)} distinct colours and --colors is {size}; "
            "exact keeps every colour, so raise --colors or pick another --method"
        )
    if method == "kmeans":
        return _kmeans(colours, counts, size)
    return _pillow(colours, counts, size, method)


def _pillow(colours: np.ndarray, counts: np.ndarray, size: int, method: str) -> np.ndarray:
    """Pillow's median cut or fast octree over the pixels the colours stand for."""
    strip = np.repeat(colours, counts, axis=0).reshape(1, -1, 3)
    image = Image.fromarray(strip, "RGB")
    how = Image.Quantize.MEDIANCUT if method == "median-cut" else Image.Quantize.FASTOCTREE
    reduced = image.quantize(colors=size, method=how)
    found = reduced.getcolors(maxcolors=256)
    palette = reduced.getpalette()
    if found is None or palette is None:  # a quantized picture has both, at most 256 colours
        raise ValueError("the quantized picture came back without its palette")
    used = sorted(index for _, index in found if isinstance(index, int))
    flat = palette[: 3 * 256]
    table = np.array(flat, dtype=np.uint8).reshape(-1, 3)
    return table[used]


def _kmeans(colours: np.ndarray, counts: np.ndarray, size: int) -> np.ndarray:
    """Weighted k-means, started from median cut so it is the same on every run."""
    centres = _pillow(colours, counts, size, "median-cut").astype(np.float64)
    weights = counts.astype(np.float64)
    points = colours.astype(np.float64)
    previous = None
    for _ in range(KMEANS_PASSES):
        owner = nearest(colours, centres)
        if previous is not None and np.array_equal(owner, previous):
            break
        previous = owner
        centres = _weighted_means(points, weights, owner, centres)
    return np.floor(centres + 0.5).clip(0, 255).astype(np.uint8)


def _weighted_means(
    points: np.ndarray, weights: np.ndarray, owner: np.ndarray, centres: np.ndarray
) -> np.ndarray:
    """Each centre moved to the weighted mean of its colours; a centre with none stays."""
    totals = np.bincount(owner, weights=weights, minlength=len(centres))
    moved = centres.copy()
    for channel in range(3):
        sums = np.bincount(owner, weights=points[:, channel] * weights, minlength=len(centres))
        held = totals > 0
        moved[held, channel] = sums[held] / totals[held]
    return moved


# _keys/_rgb, the chunked search in nearest and the weighted _kmeans are also in sprite-packer's
# recolour.py (_pack/_unpack, _nearest, _kmeans): tools stand alone, so each keeps its own; a
# fix to one is looked for in the other.
def _keys(pixels: np.ndarray) -> np.ndarray:
    """Each RGB row as one 24-bit integer, so colours sort and count as numbers."""
    wide = pixels.astype(np.uint32)
    return (wide[:, 0] << 16) | (wide[:, 1] << 8) | wide[:, 2]


def _rgb(keys: np.ndarray) -> np.ndarray:
    """24-bit integers back to (N, 3) uint8 rows."""
    return np.stack([(keys >> 16) & 255, (keys >> 8) & 255, keys & 255], axis=1).astype(np.uint8)
