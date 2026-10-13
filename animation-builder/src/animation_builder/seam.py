"""Does the loop jump where it starts again?

A looping animation plays its last frame and then its first. When those two
are much further apart than the frames are from each other everywhere else,
the loop visibly jumps there -- a frame too many, or one from the wrong end of
the cycle. This measures every step the animation takes, the seam included,
and says whether the seam stands out.

The measure is the mean absolute difference of small copies of the frames
(64 px on the long side, composited over grey so transparency counts), on a
0..1 scale. Steps between copies of one frame (a repeat) are left out of the
comparison: they are zero by design, not smooth motion.
"""

from __future__ import annotations

from collections.abc import Sequence
from statistics import median

from PIL import Image, ImageChops, ImageStat

WORK_SIDE = 64

# The seam jumps when it is at least this many times the typical step...
JUMP_RATIO = 2.0
# ...and at least this big outright, so a near-still loop's noise is not a jump.
JUMP_FLOOR = 0.03


def small(image: Image.Image) -> Image.Image:
    """The copy steps are measured on: RGB, at most WORK_SIDE on a side."""
    image = image.convert("RGBA")
    scale = WORK_SIDE / max(image.size)
    if scale < 1:
        size = (max(1, round(image.width * scale)), max(1, round(image.height * scale)))
        image = image.resize(size, Image.Resampling.BILINEAR)
    ground = Image.new("RGBA", image.size, (128, 128, 128, 255))
    return Image.alpha_composite(ground, image).convert("RGB")


def difference(a: Image.Image, b: Image.Image) -> float:
    """How far apart two small copies are, 0 (the same) to 1 (inverted)."""
    if a.size != b.size:
        b = b.resize(a.size, Image.Resampling.BILINEAR)
    stat = ImageStat.Stat(ImageChops.difference(a, b))
    return sum(stat.mean) / (3 * 255)


def loop_seam(
    frames: Sequence[Image.Image], sources: Sequence[int] | None = None
) -> dict | None:
    """The seam between the last played frame and the first, measured.

    ``frames`` are the frames in played order (repeats and all); ``sources``
    says which source frame each one is (default: each its own). Returns None
    when there are too few distinct steps to judge, else the seam's
    difference, the typical (median) other step, and whether it ``jumps``.
    """
    count = len(frames)
    sources = list(sources) if sources is not None else list(range(count))
    if count < 3:
        return None
    copies = [small(frame) for frame in frames]
    steps = []
    for i in range(count - 1):
        if sources[i] != sources[i + 1]:
            steps.append(difference(copies[i], copies[i + 1]))
    if len(steps) < 2 or sources[-1] == sources[0]:
        return None
    seam = difference(copies[-1], copies[0])
    typical = median(steps)
    return {
        "from": sources[-1],
        "to": sources[0],
        "difference": round(seam, 4),
        "typical": round(typical, 4),
        "jumps": seam >= JUMP_FLOOR and seam >= JUMP_RATIO * typical,
    }
