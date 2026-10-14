"""What one frame looks like, reduced to three numbers.

Each frame is opened exactly once and boiled down to a :class:`FrameStats`:
a perceptual hash for "is this the same picture again", a sharpness score for
"is this the one in focus", and a colour histogram for "did the shot cut here".
Every later decision is arithmetic on those, so a folder of a thousand PNGs is
read from disk once and never again.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from PIL import Image

# The hash is a HASH_SIZE x HASH_SIZE grid of "is this pixel brighter than the
# one to its right", which needs one extra column to compare against.
HASH_SIZE = 8
HASH_BITS = HASH_SIZE * HASH_SIZE

# Sharpness and histograms are measured on a downscaled copy. Two reasons: a
# 4K frame is a hundred times the work for the same answer, and fixing the
# width keeps scores comparable between sources of different resolutions.
WORK_WIDTH = 512

HIST_BINS = 64


@dataclass(frozen=True)
class FrameStats:
    """One frame, measured."""

    path: Path
    index: int  # position in the folder, before any thinning
    hash: int  # 64-bit dhash
    sharpness: float  # variance of the Laplacian; bigger is crisper
    histogram: np.ndarray = field(compare=False)  # 3 x HIST_BINS, each summing to 1

    @property
    def hex(self) -> str:
        return format(self.hash, "016x")


def _work_image(image: Image.Image) -> Image.Image:
    """An RGB copy no wider than :data:`WORK_WIDTH`."""
    image = image.convert("RGB")
    if image.width > WORK_WIDTH:
        height = max(1, round(image.height * WORK_WIDTH / image.width))
        image = image.resize((WORK_WIDTH, height), Image.BILINEAR)
    return image


def dhash(image: Image.Image) -> int:
    """A 64-bit difference hash of ``image``.

    Resized down to a thumbnail first, so the hash tracks the broad shape of
    the picture and shrugs off compression noise, a slight exposure shift or a
    one-pixel camera drift.
    """
    small = image.convert("L").resize((HASH_SIZE + 1, HASH_SIZE), Image.BILINEAR)
    pixels = np.asarray(small, dtype=np.int16)
    bits = pixels[:, 1:] > pixels[:, :-1]

    value = 0
    for bit in bits.flatten():
        value = (value << 1) | int(bit)
    return value


def hamming(a: int, b: int) -> int:
    """How many of the 64 hash bits differ."""
    return (a ^ b).bit_count()


def sharpness(image: Image.Image) -> float:
    """Variance of the Laplacian: high for crisp edges, near zero for blur.

    The number has no absolute meaning, only a relative one. Comparing frames
    of the same scene is exactly what it is good for; comparing a close-up
    against a flat sky is not.
    """
    pixels = np.asarray(image.convert("L"), dtype=np.float32)
    if pixels.shape[0] < 3 or pixels.shape[1] < 3:
        return 0.0

    # A 3x3 Laplacian kernel, applied by slicing rather than dragging in scipy.
    laplacian = (
        4.0 * pixels[1:-1, 1:-1]
        - pixels[:-2, 1:-1]
        - pixels[2:, 1:-1]
        - pixels[1:-1, :-2]
        - pixels[1:-1, 2:]
    )
    return float(laplacian.var())


def histogram(image: Image.Image) -> np.ndarray:
    """A 3 x HIST_BINS colour histogram, each channel summing to 1."""
    pixels = np.asarray(image.convert("RGB"), dtype=np.uint8)
    channels = [
        np.histogram(pixels[:, :, c], bins=HIST_BINS, range=(0, 256))[0]
        for c in range(3)
    ]
    counts = np.asarray(channels, dtype=np.float64)
    total = max(1, pixels.shape[0] * pixels.shape[1])
    return counts / total


def hist_distance(a: np.ndarray, b: np.ndarray) -> float:
    """How far apart two histograms are, on a 0..1 scale.

    Each channel contributes an L1 distance of at most 2 (nothing in common),
    so dividing the three-channel sum by 6 lands 0 on identical frames and 1 on
    a cut to a completely different palette.
    """
    return float(np.abs(a - b).sum() / 6.0)


def stats_for(path: str | Path, index: int = 0) -> FrameStats:
    """Open one frame and measure it."""
    path = Path(path)
    with Image.open(path) as opened:
        opened.load()
        work = _work_image(opened)
        value = dhash(opened)

    return FrameStats(
        path=path,
        index=index,
        hash=value,
        sharpness=sharpness(work),
        histogram=histogram(work),
    )
