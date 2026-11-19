"""Character size: frame-sizer's measure, survey and normalise, as the stages use them.

The work is the tool's (``frame_sizer.size``, the ``size-frames`` command). Two things differ
here: a frame not cut yet is measured as background-remover's default cut would leave it (the
tool measures the frame's own alpha), and a setting the tool refuses is an ``Invalid`` with the
tool's code, so the page translates it like any other refusal.
"""

from __future__ import annotations

from functools import partial

from PIL import Image

from background_remover import remove_background, sample_key
from frame_sizer import size as sized
from frame_sizer.errors import SizeError
from frame_sizer.size import (
    ALPHA_FLOOR,
    ANCHORS,
    DEFAULT_FLAG,
    MAX_HEIGHT,
    RESAMPLES,
    Measure,
    NormaliseSettings,
    Survey,
    anchor_line,
    median_height,
)

from .refusals import invalid_on

__all__ = [
    "ALPHA_FLOOR",
    "ANCHORS",
    "DEFAULT_FLAG",
    "MAX_HEIGHT",
    "RESAMPLES",
    "Measure",
    "NormaliseSettings",
    "Survey",
    "anchor_line",
    "match_height",
    "measure",
    "median_height",
    "normalise_set",
    "normalise_settings",
    "plan",
    "reference_height",
    "silhouette",
    "survey",
]


def silhouette(image: Image.Image) -> Image.Image:
    """The frame's alpha: its own when it has a cut, otherwise what a default cut would leave."""
    rgba = image.convert("RGBA")
    if sized.is_cut(rgba):
        return rgba.getchannel("A")
    key = sample_key(rgba, "smooth")
    return remove_background(rgba, key, method="smooth").image.getchannel("A")


said = invalid_on(SizeError)

measure = partial(sized.measure, silhouette=silhouette)
survey = said(sized.survey)
normalise_settings = said(sized.normalise_settings)
reference_height = said(sized.reference_height)
plan = said(sized.plan)
normalise_set = said(partial(sized.normalise_set, silhouette=silhouette))
match_height = said(partial(sized.match_height, silhouette=silhouette))
