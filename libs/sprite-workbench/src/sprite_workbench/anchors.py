"""Anchors: sprite-packer's ``anchors.json`` (pivot, hurtbox, hitbox, named points), said as the
workbench says a no.

The file, its checks and what the atlas carries live in ``sprite_packer.anchors``, so
``pack-sprites`` reads the same file the edit stage writes. Here a mark that does not fit is
an ``Invalid`` with the tool's code, so the page translates it like any other refusal.
"""

from __future__ import annotations

from sprite_packer.anchors import (
    BOX_SHAPES,
    BOXES,
    FILE,
    MAX_POINTS,
    MAX_VERTICES,
    POINT_NAME,
    VERSION,
    AnchorError,
    empty,
    frame_data,
    read,
    write,
)
from sprite_packer.anchors import clean as checked

from .refusals import invalid_from

__all__ = [
    "BOXES",
    "BOX_SHAPES",
    "FILE",
    "MAX_POINTS",
    "MAX_VERTICES",
    "POINT_NAME",
    "VERSION",
    "clean",
    "empty",
    "frame_data",
    "read",
    "write",
]


def clean(raw: object, sizes: dict[str, tuple[int, int]]) -> dict:
    """``sprite_packer.anchors.clean``, its complaint an ``Invalid`` with the same code."""
    try:
        return checked(raw, sizes)
    except AnchorError as error:
        raise invalid_from(error) from None
