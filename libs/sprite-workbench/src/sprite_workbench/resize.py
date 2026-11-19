"""Edit's resize: frame-sizer's resize (``frame_sizer.resize``), a refused size an ``Invalid``.

The set brought to one pixel-art size -- snapped, trimmed and fitted as one -- is the tool's work
(``size-frames --to``); here a setting it refuses carries the tool's code as an ``Invalid``.
"""

from __future__ import annotations

from frame_sizer import resize as sized
from frame_sizer.errors import SizeError
from frame_sizer.resize import ANCHORS, FITS, MAX_SIZE, RESAMPLES, ResizeSettings, resize_set

from .refusals import invalid_on

__all__ = [
    "ANCHORS",
    "FITS",
    "MAX_SIZE",
    "RESAMPLES",
    "ResizeSettings",
    "resize_set",
    "resize_settings",
]

resize_settings = invalid_on(SizeError)(sized.resize_settings)
