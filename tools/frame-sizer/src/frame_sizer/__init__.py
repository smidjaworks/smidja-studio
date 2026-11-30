"""Measure a set of frames, and bring them to one height or one size, or crop them to one box."""

from .crop import CropSettings, crop_set, crop_settings, find_boxes, found_box
from .errors import SizeError
from .folder import load_frames, size_folder, survey_folder
from .pixelsnap import detect_grid, detect_pixel_size, snap
from .resize import ResizeSettings, resize_set, resize_settings
from .size import (
    DEFAULT_FLAG,
    Measure,
    NormaliseSettings,
    Survey,
    alpha_of,
    anchor_line,
    is_cut,
    match_height,
    measure,
    median_height,
    normalise_set,
    normalise_settings,
    plan,
    reference_height,
    survey,
)

__all__ = [
    "DEFAULT_FLAG",
    "CropSettings",
    "Measure",
    "NormaliseSettings",
    "ResizeSettings",
    "SizeError",
    "Survey",
    "alpha_of",
    "anchor_line",
    "crop_set",
    "crop_settings",
    "detect_grid",
    "detect_pixel_size",
    "find_boxes",
    "found_box",
    "is_cut",
    "load_frames",
    "match_height",
    "measure",
    "median_height",
    "normalise_set",
    "normalise_settings",
    "plan",
    "reference_height",
    "resize_set",
    "resize_settings",
    "size_folder",
    "snap",
    "survey",
    "survey_folder",
]
