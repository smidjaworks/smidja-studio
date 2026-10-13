"""Remove a flat background colour from an image."""

from .color import border_flatness, border_pixels, is_busy, parse_color, sample_background
from .cutout import Cutout, cut_out, find_images, plan, remove_background
from .mask import background_mask, distance, edge_connected, unmix

__all__ = [
    "Cutout",
    "background_mask",
    "border_flatness",
    "border_pixels",
    "cut_out",
    "distance",
    "edge_connected",
    "find_images",
    "is_busy",
    "parse_color",
    "plan",
    "remove_background",
    "sample_background",
    "unmix",
]
