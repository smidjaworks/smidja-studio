"""Build a GIF, APNG or animated WebP from a folder of frames."""

from .animate import (
    build_manifest,
    encode,
    resolve_format,
    shared_palette,
    to_palette,
    write_animation,
)
from .frames import (
    Frame,
    boomerang_frames,
    flatten,
    load,
    repeat_frames,
    resize_frames,
    reverse_frames,
    target_size,
)
from .images import find_images, natural_key, sort_paths
from .seam import loop_seam
from .timing import (
    Hold,
    Repeat,
    frame_durations,
    parse_durations,
    parse_hold,
    parse_repeat,
    quantize_gif,
    repeat_counts,
    timeline,
)

__all__ = [
    "Frame",
    "Hold",
    "Repeat",
    "boomerang_frames",
    "build_manifest",
    "encode",
    "find_images",
    "flatten",
    "frame_durations",
    "load",
    "loop_seam",
    "natural_key",
    "parse_durations",
    "parse_hold",
    "parse_repeat",
    "quantize_gif",
    "repeat_counts",
    "repeat_frames",
    "resolve_format",
    "reverse_frames",
    "shared_palette",
    "sort_paths",
    "target_size",
    "timeline",
    "to_palette",
    "write_animation",
]
