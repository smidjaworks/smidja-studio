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
    resize_frames,
    reverse_frames,
    target_size,
)
from .images import find_images, natural_key, sort_paths
from .timing import (
    Hold,
    frame_durations,
    parse_durations,
    parse_hold,
    quantize_gif,
    timeline,
)

__all__ = [
    "Frame",
    "Hold",
    "boomerang_frames",
    "build_manifest",
    "encode",
    "find_images",
    "flatten",
    "frame_durations",
    "load",
    "natural_key",
    "parse_durations",
    "parse_hold",
    "quantize_gif",
    "resize_frames",
    "resolve_format",
    "reverse_frames",
    "shared_palette",
    "sort_paths",
    "target_size",
    "timeline",
    "to_palette",
    "write_animation",
]
