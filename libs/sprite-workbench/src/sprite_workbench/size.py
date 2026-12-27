"""Character size: frame-sizer's measure, survey and normalise, as the stages use them.

The work is the tool's (``frame_sizer.size``, the ``size-frames`` command). Two things differ
here: a frame not cut yet is measured as background-remover's cut would leave it (``silhouette``;
the tool measures the frame's own alpha), and a setting the tool refuses is an ``Invalid`` with
the tool's code, so the page translates it like any other refusal.
"""

from __future__ import annotations

from functools import partial

from PIL import Image

from background_remover import (
    SAMPLE_FROM,
    is_key_colour,
    median_background,
    remove_background,
    sample_background,
    sample_key,
)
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
    "told_apart",
]

# How far a magenta or green painted to be keyed strays from its main colour, a channel at most: a
# model shades it towards the corners. The page's copy is `BACKDROP_KEY` (stages/build/edit).
KEYED_TOLERANCE = 48
# A box this near every side of the canvas, as a share of it, is the canvas and no figure's.
_CANVAS_MARGIN = 0.01


def silhouette(image: Image.Image) -> Image.Image:
    """The frame's alpha: its own when it has a cut, otherwise what a cut would leave. A ground
    painted to be keyed (``is_key_colour``) goes by its median and ``KEYED_TOLERANCE``; any other,
    white and grey among them, by a default cut, so a pale figure keeps its edges."""
    rgba = image.convert("RGBA")
    if sized.is_cut(rgba):
        return rgba.getchannel("A")
    key = _ground_to_key(rgba)
    if key is not None:
        cut = remove_background(rgba, key, method="smooth", tolerance=KEYED_TOLERANCE)
    else:
        cut = remove_background(rgba, sample_key(rgba, "smooth"), method="smooth")
    return cut.image.getchannel("A")


def _ground_to_key(rgba: Image.Image) -> tuple[int, int, int] | None:
    """The magenta or green an uncut frame stands on; None on any other ground. Read along the top
    and the bottom, then the top alone: a figure drawn to the waist may fill the whole lower edge.
    The frame's edge there has to be of it too: a green figure across a small white frame is no
    green ground."""
    for edges in SAMPLE_FROM:
        ground = median_background([rgba], sample_from=edges)
        if ground is not None and is_key_colour(ground):
            edge = sample_background(rgba, sample_from=edges)
            strays = max(abs(a - b) for a, b in zip(edge, ground, strict=True))
            if strays <= KEYED_TOLERANCE:
                return ground
    return None


def told_apart(image: Image.Image, found: Measure) -> bool:
    """Whether ``found`` is a figure's box and not the canvas's: the box of a picture not cut yet
    that comes out as the whole canvas says its background was not found, not how tall it stands."""
    if found.box is None or sized.is_cut(image):
        return True
    left, top, right, bottom = found.box
    across, down = image.width * _CANVAS_MARGIN, image.height * _CANVAS_MARGIN
    return max(left, image.width - right) > across or max(top, image.height - bottom) > down


said = invalid_on(SizeError)

measure = partial(sized.measure, silhouette=silhouette)
survey = said(sized.survey)
normalise_settings = said(sized.normalise_settings)
reference_height = said(sized.reference_height)
plan = said(sized.plan)
normalise_set = said(partial(sized.normalise_set, silhouette=silhouette))
match_height = said(partial(sized.match_height, silhouette=silhouette))
