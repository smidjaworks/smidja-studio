"""Loading the frames, and the few things done to them before encoding.

The order is fixed -- resize, flatten, repeat, reverse, mirror -- and that is
the whole argument for keeping these apart from the encoder. Flattening
before mirroring means a frame that plays twice is composited once;
reversing after resizing costs nothing either way.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from PIL import Image

from .timing import Repeat, repeat_counts

RESAMPLES = ("nearest", "bilinear", "bicubic", "lanczos")

# Nearest is the default because these are usually sprites, and every other
# filter turns a hard pixel edge into a smear of half-tones.
_FILTERS = {
    "nearest": Image.Resampling.NEAREST,
    "bilinear": Image.Resampling.BILINEAR,
    "bicubic": Image.Resampling.BICUBIC,
    "lanczos": Image.Resampling.LANCZOS,
}


@dataclass
class Frame:
    """One image in the animation, and the file it came from."""

    path: Path
    image: Image.Image  # RGBA
    source_index: int  # where it sat in the sorted folder

    @property
    def name(self) -> str:
        return self.path.stem

    @property
    def size(self) -> tuple[int, int]:
        return self.image.size


def load(path: str | Path, source_index: int = 0) -> Frame:
    """Read one frame as RGBA."""
    path = Path(path)
    with Image.open(path) as opened:
        image = opened.convert("RGBA")
    return Frame(path=path, image=image, source_index=source_index)


def resample_filter(name: str) -> Image.Resampling:
    """Look up a Pillow resampling filter by its command line name."""
    try:
        return _FILTERS[name]
    except KeyError:
        raise ValueError(f"resample must be one of {', '.join(RESAMPLES)}") from None


def target_size(
    size: tuple[int, int],
    *,
    scale: float | None = None,
    resize: tuple[int, int] | None = None,
) -> tuple[int, int]:
    """What the frames should measure once ``--scale`` or ``--resize`` is applied."""
    if scale is not None and resize is not None:
        raise ValueError("--scale and --resize are mutually exclusive")

    if resize is not None:
        width, height = resize
        if width < 1 or height < 1:
            raise ValueError("resize must be at least 1x1")
        return width, height

    if scale is not None:
        if scale <= 0:
            raise ValueError("scale must be greater than 0")
        # A frame never disappears entirely, however hard the scale tries.
        return max(1, round(size[0] * scale)), max(1, round(size[1] * scale))

    return size


def resize_frames(
    frames: Sequence[Frame], size: tuple[int, int], *, resample: str = "nearest"
) -> list[Frame]:
    """Put every frame on the same canvas, at ``size``."""
    filter_ = resample_filter(resample)
    return [
        frame
        if frame.size == size
        else Frame(frame.path, frame.image.resize(size, filter_), frame.source_index)
        for frame in frames
    ]


def flatten(
    frames: Sequence[Frame], background: tuple[int, int, int, int]
) -> list[Frame]:
    """Composite every frame onto a solid colour."""
    flattened = []
    for frame in frames:
        plate = Image.new("RGBA", frame.size, background)
        plate.alpha_composite(frame.image)
        flattened.append(Frame(frame.path, plate, frame.source_index))
    return flattened


def reverse_frames(
    frames: Sequence[Frame], durations: Sequence[int]
) -> tuple[list[Frame], list[int]]:
    """Play the animation backwards, durations and all."""
    return list(reversed(frames)), list(reversed(durations))


def repeat_frames(
    frames: Sequence[Frame], durations: Sequence[int], repeats: Sequence[Repeat]
) -> tuple[list[Frame], list[int]]:
    """Play some frames more than once, durations and all.

    A repeated frame is the same Frame object standing in the list again --
    same path, same source index -- which is what the manifest should say:
    the folder held one such image and the animation plays it ``times`` over.
    """
    counts = repeat_counts(len(frames), repeats)
    return (
        [
            frame
            for frame, times in zip(frames, counts)
            for _ in range(times)
        ],
        [
            span
            for span, times in zip(durations, counts)
            for _ in range(times)
        ],
    )


def boomerang_frames(
    frames: Sequence[Frame], durations: Sequence[int]
) -> tuple[list[Frame], list[int]]:
    """Append the return leg, leaving out the two endpoints.

    Repeating the first and last frames would make the loop sit still for two
    frames at each turn, which reads as a stutter rather than a bounce. Under
    three frames there is no return leg to speak of, so nothing happens.
    """
    if len(frames) < 3:
        return list(frames), list(durations)
    return (
        list(frames) + list(frames[-2:0:-1]),
        list(durations) + list(durations[-2:0:-1]),
    )
