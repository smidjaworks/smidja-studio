"""Find the pixel grid "pixel art" was painted on, and put it back on that grid.

Copied from sprite-packer's ``pixelsnap.py`` on purpose (the tools stand alone; CONTRIBUTING.md,
*copies that stay*): only the detection and the snap, which a resize to the art's own size needs.
A fix to one copy is made to the other by hand.

An image model asked for pixel art paints blocks of roughly N x N screen pixels with soft edges.
:func:`detect_pixel_size` reads where colour changes in a set of frames: edges in pixel art fall
on the block boundaries, so their spacing repeats every N. :func:`snap` takes each block's median
colour (its rim left out, where the soft edges are), giving the image at its true size, and
:func:`snap_set` does it to a set of frames on one grid.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
from PIL import Image

MAX_PIXEL_SIZE = 64

# A peak scoring at least this share of the best one counts; the first such peak is the
# block size (its multiples score about as high, later).
_NEAR_BEST = 0.6

# Below this the edges are not periodic enough to call it a grid at all. Blurred noise
# scores up to about 0.16, painted pixel art 0.27 and up.
_MIN_CONTRAST = 0.2


def _edge_profiles(image: Image.Image) -> tuple[np.ndarray, np.ndarray]:
    """How much colour changes between each column, and between each row."""
    pixels = np.asarray(image.convert("RGBA"), dtype=np.float32)
    # Transparent pixels' colours are noise; weight colour by coverage.
    alpha = pixels[..., 3:4] / 255.0
    signal = np.concatenate([pixels[..., :3] * alpha, pixels[..., 3:4]], axis=-1)
    across = np.abs(np.diff(signal, axis=1)).sum(axis=(0, 2))
    down = np.abs(np.diff(signal, axis=0)).sum(axis=(1, 2))
    return across, down


def _autocorrelation(profile: np.ndarray, largest: int) -> np.ndarray:
    """How alike the edge profile is to itself shifted by each lag, 1 at lag 0."""
    z = profile - profile.mean()
    power = float((z * z).mean())
    out = np.zeros(largest + 2)
    if power == 0:
        return out
    for lag in range(1, min(largest + 2, len(z))):
        out[lag] = float((z[:-lag] * z[lag:]).mean()) / power
    return out


def _phase_of(profile: np.ndarray, size: int) -> int:
    """Where blocks of ``size`` start: just after the phase the edges gather on."""
    sums = [profile[o::size].mean() if profile[o::size].size else 0.0 for o in range(size)]
    return (int(np.argmax(sums)) + 1) % size


@dataclass(frozen=True)
class Grid:
    """A pixel grid found in an image: block size, and where blocks start."""

    size: int
    phase_x: int = 0
    phase_y: int = 0
    contrast: float = 0.0

    @property
    def found(self) -> bool:
        return self.size > 1


def detect_grid(image: Image.Image, *, max_size: int = MAX_PIXEL_SIZE) -> Grid:
    """The pixel grid ``image`` was painted on, or ``Grid(1)`` when none shows."""
    across, down = _edge_profiles(image)
    largest = min(max_size, len(across) // 2, len(down) // 2)
    if largest < 2 or across.sum() == 0 or down.sum() == 0:
        return Grid(1)
    # Both axes share the block size, so their autocorrelations are averaged.
    ac = (_autocorrelation(across, largest) + _autocorrelation(down, largest)) / 2
    # A grid repeats: a peak scores the mean of itself and its next two multiples, which
    # noise's chance peaks do not keep up. One with no multiple in range counts half.
    scores = {}
    for lag in range(2, largest + 1):
        if ac[lag] >= ac[lag - 1] and ac[lag] >= ac[lag + 1] and ac[lag] > 0:
            harmonics = [ac[k * lag] for k in (1, 2, 3) if k * lag <= largest]
            scores[lag] = float(np.mean(harmonics)) if len(harmonics) > 1 else float(ac[lag]) / 2
    if not scores:
        return Grid(1)
    top = max(scores.values())
    if top < _MIN_CONTRAST:
        return Grid(1)
    size = next(lag for lag in sorted(scores) if scores[lag] >= top * _NEAR_BEST)
    return Grid(size, _phase_of(across, size), _phase_of(down, size), scores[size])


def detect_pixel_size(images: list[Image.Image], *, max_size: int = MAX_PIXEL_SIZE) -> int:
    """One block size for a set of frames: the one most of them show (1 for none)."""
    sizes = [detect_grid(image, max_size=max_size).size for image in images]
    found = [s for s in sizes if s > 1]
    if not found or len(found) * 2 < len(sizes):
        return 1
    return max(set(found), key=lambda s: (found.count(s), -s))


def _phases(profiles: Sequence[np.ndarray], size: int) -> tuple[int, list[int]]:
    """Where blocks of a known size start along one axis, from each frame's edges on it: for the
    set, the start most frames show, and for each frame its own, the one nearest to the set's.
    That can be before the image's edge: a frame drifted a pixel to the left has its blocks
    from -1."""
    # A frame with no edges at all shows no start: it neither votes nor moves.
    shown = [_phase_of(p, size) if p.size and p.any() else None for p in profiles]
    votes = Counter(phase for phase in shown if phase is not None)
    common = votes.most_common(1)[0][0] if votes else 0
    half = size // 2
    return common, [
        common if phase is None else common + (phase - common + half) % size - half
        for phase in shown
    ]


def snap_set(images: list[Image.Image], size: int) -> list[Image.Image]:
    """A set's frames at their true size (:func:`snap`), on one grid.

    Each frame's blocks are read where that frame has them, but counted from the set's own
    start, so a frame that drifted by less than half a block lands on the same pixels as the
    others, and frames of one size come out as one size.
    """
    if size <= 1:
        return [snap(image, size) for image in images]
    across, down = zip(*(_edge_profiles(image) for image in images)) if images else ((), ())
    set_x, starts_x = _phases(across, size)
    set_y, starts_y = _phases(down, size)
    return [
        snap(
            image,
            size,
            phase=(x, y),
            cells=((image.width - set_x) // size, (image.height - set_y) // size),
        )
        for image, x, y in zip(images, starts_x, starts_y)
    ]


def snap(
    image: Image.Image,
    size: int,
    *,
    phase: tuple[int, int] | None = None,
    cells: tuple[int, int] | None = None,
) -> Image.Image:
    """``image`` at its true size: one pixel per ``size`` x ``size`` block.

    Each block's colour is the median of its inside, leaving a one-pixel rim
    out when the block is big enough to have one; its alpha is made fully on
    or off at half coverage. ``phase`` is where the blocks start, found when left
    out, and ``cells`` how many to take across and down: left out, the whole ones,
    a partial block at an edge dropped. What they take past an edge is transparent.
    """
    image = image.convert("RGBA")
    if size <= 1:
        return image.copy()
    px, py = phase or (_phases([profile], size)[0] for profile in _edge_profiles(image))
    pixels = np.asarray(image)
    height, width = pixels.shape[:2]
    cols, rows = cells if cells is not None else ((width - px) // size, (height - py) // size)
    if cols < 1 or rows < 1:
        return image.copy()
    below, right = py + rows * size - height, px + cols * size - width
    pixels = np.pad(pixels, ((max(0, -py), max(0, below)), (max(0, -px), max(0, right)), (0, 0)))
    px, py = max(0, px), max(0, py)
    blocks = pixels[py : py + rows * size, px : px + cols * size]
    blocks = blocks.reshape(rows, size, cols, size, 4)
    rim = 1 if size >= 4 else 0
    inner = blocks[:, rim : size - rim, :, rim : size - rim, :]
    colour = np.median(inner, axis=(1, 3))
    colour[..., 3] = np.where(colour[..., 3] >= 128, 255, 0)
    colour[colour[..., 3] == 0] = 0
    return Image.fromarray(colour.astype(np.uint8), "RGBA")
