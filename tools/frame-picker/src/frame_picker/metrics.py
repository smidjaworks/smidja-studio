"""What one frame looks like, reduced to four numbers.

Each frame is opened exactly once and boiled down to a :class:`FrameStats`:
a perceptual hash for "is this the same picture again", a sharpness score for
"is this the one in focus", a blur score for "did motion smear this one", and a
colour histogram for "did the shot cut here".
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

# The copy poses are compared on: this many pixels a side, whatever the frame's own shape.
POSE_SIDE = 64
POSE_GROUND = (128, 128, 128, 255)  # what shows through a cutout, so transparency counts

# The blur score's own blur: a box this many pixels long, along the rows and then the columns.
BLUR_TAPS = 9


@dataclass(frozen=True)
class FrameStats:
    """One frame, measured."""

    path: Path
    index: int  # position in the folder, before any thinning
    hash: int  # 64-bit dhash
    sharpness: float  # variance of the Laplacian; bigger is crisper
    histogram: np.ndarray = field(compare=False)  # 3 x HIST_BINS, each summing to 1
    blur: float = 0.0  # 0 crisp .. 1 smeared, whatever the picture shows (see blur())
    # POSE_SIDE x POSE_SIDE x 3, what frame_picker.poses compares.
    pose: np.ndarray = field(
        default_factory=lambda: np.zeros((POSE_SIDE, POSE_SIDE, 3), dtype=np.uint8),
        compare=False,
        repr=False,
    )

    @property
    def hex(self) -> str:
        return format(self.hash, "016x")


def _work_image(image: Image.Image) -> Image.Image:
    """An RGB copy no wider than :data:`WORK_WIDTH`."""
    image = image.convert("RGB")
    if image.width > WORK_WIDTH:
        height = max(1, round(image.height * WORK_WIDTH / image.width))
        image = image.resize((WORK_WIDTH, height), Image.Resampling.BILINEAR)
    return image


def pose(image: Image.Image) -> np.ndarray:
    """The small copy of ``image`` poses are compared on, a cutout over plain grey."""
    # BOX averages every pixel in, so a sprite's hard edges do not shimmer between frames.
    small = image.convert("RGBA").resize((POSE_SIDE, POSE_SIDE), Image.Resampling.BOX)
    ground = Image.new("RGBA", small.size, POSE_GROUND)
    return np.asarray(Image.alpha_composite(ground, small).convert("RGB"), dtype=np.uint8)


def dhash(image: Image.Image) -> int:
    """A 64-bit difference hash of ``image``.

    Resized down to a thumbnail first, so the hash tracks the broad shape of
    the picture and shrugs off compression noise, a slight exposure shift or a
    one-pixel camera drift.
    """
    small = image.convert("L").resize((HASH_SIZE + 1, HASH_SIZE), Image.Resampling.BILINEAR)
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


def _box_along(pixels: np.ndarray, axis: int) -> np.ndarray:
    """``pixels`` averaged over BLUR_TAPS neighbours along one axis, the edges repeated."""
    half = BLUR_TAPS // 2
    pad = [(0, 0), (0, 0)]
    pad[axis] = (half, half)
    padded = np.pad(pixels, pad, mode="edge")
    length = pixels.shape[axis]
    taps = [np.take(padded, range(i, i + length), axis=axis) for i in range(BLUR_TAPS)]
    return np.mean(taps, axis=0)


def blur(image: Image.Image) -> float:
    """How smeared ``image`` is, 0 crisp .. 1 smeared, after Crete-Roffet et al. (2007).

    Blur the picture again and see how much of the difference between neighbouring pixels
    that takes away. A crisp edge loses most of it; an edge already smeared has little left
    to lose. The answer is that loss against the differences there were, so unlike
    :func:`sharpness` it does not grow with how many edges the picture holds: a small
    figure and a busy one, both in focus, score alike. Rows and columns are measured apart
    and the blurrier of the two counts, since motion smears along one direction.
    """
    pixels = np.asarray(image.convert("L"), dtype=np.float32)
    if pixels.shape[0] < 2 or pixels.shape[1] < 2:
        return 0.0
    scores = []
    for axis in (0, 1):
        before = np.abs(np.diff(pixels, axis=axis))
        after = np.abs(np.diff(_box_along(pixels, axis), axis=axis))
        total = float(before.sum())
        lost = float(np.maximum(0.0, before - after).sum())
        scores.append((total - lost) / total if total else 1.0)
    return max(scores)


def histogram(image: Image.Image) -> np.ndarray:
    """A 3 x HIST_BINS colour histogram, each channel summing to 1."""
    pixels = np.asarray(image.convert("RGB"), dtype=np.uint8)
    channels = [np.histogram(pixels[:, :, c], bins=HIST_BINS, range=(0, 256))[0] for c in range(3)]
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
        small = pose(opened)

    return FrameStats(
        path=path,
        index=index,
        hash=value,
        sharpness=sharpness(work),
        histogram=histogram(work),
        blur=blur(work),
        pose=small,
    )
