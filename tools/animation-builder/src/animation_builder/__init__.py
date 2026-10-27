"""Build a GIF, APNG or animated WebP from a folder of frames or a packed sheet."""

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
from .sheet import cut_frames, find_animation, is_sheet, read_atlas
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
    "cut_frames",
    "encode",
    "find_animation",
    "find_images",
    "flatten",
    "frame_durations",
    "is_sheet",
    "load",
    "loop_seam",
    "natural_key",
    "parse_durations",
    "parse_hold",
    "parse_repeat",
    "quantize_gif",
    "read_atlas",
    "repeat_counts",
    "repeat_frames",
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
