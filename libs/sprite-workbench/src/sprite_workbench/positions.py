"""Frames are addressed by position, and a negative one must not wrap round."""

from __future__ import annotations

from collections.abc import Sequence
from typing import TypeVar

T = TypeVar("T")


def at(items: Sequence[T], index: int) -> T:
    """``items[index]``, or IndexError for any index outside the list.

    Python reads ``-1`` as the last item, so ``/edit/source/-1`` would have answered with
    the last frame; the pages treat an IndexError as "no such frame" (404).
    """
    if not 0 <= index < len(items):
        raise IndexError(index)
    return items[index]
