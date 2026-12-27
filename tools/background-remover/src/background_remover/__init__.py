"""Remove a flat background colour from an image."""

from .color import (
    SAMPLE_FROM,
    border_flatness,
    border_pixels,
    is_busy,
    is_key_colour,
    median_background,
    parse_color,
    sample_background,
    sample_checker,
)
from .cutout import (
    METHODS,
    Cutout,
    cut_out,
    others_in,
    plan,
    remove_background,
    resolve_grid,
    sample_key,
)
from .grid import Grid, detect_grid, from_cells, grid_of_size, to_cells
from .images import find_images
from .mask import (
    background_mask,
    checker_mask,
    distance,
    edge_connected,
    outline_mask,
    restroke,
    unmix,
)

__all__ = [
    "METHODS",
    "SAMPLE_FROM",
    "Cutout",
    "Grid",
    "background_mask",
    "border_flatness",
    "border_pixels",
    "checker_mask",
    "cut_out",
    "detect_grid",
    "distance",
    "edge_connected",
    "find_images",
    "from_cells",
    "grid_of_size",
    "is_busy",
    "is_key_colour",
    "median_background",
    "others_in",
    "outline_mask",
    "parse_color",
    "plan",
    "remove_background",
    "resolve_grid",
    "restroke",
    "sample_background",
    "sample_checker",
    "sample_key",
    "to_cells",
    "unmix",
]
