"""An order of frames as text, and as the numbers it says.

``8,10,13,10`` is those four frames, in that order, frame 10 shown twice. ``7-51/2`` is every
second frame from 7 to 51, ``12-23`` every one of them, and a range that runs down (``23-12``)
plays backwards. Parts are put apart by commas or spaces and follow one another. Frames count
from 0, by their place in the folder's order, as ``pick-frames --range`` counts them.
"""

from __future__ import annotations

import re
from collections.abc import Sequence

from .errors import SequenceError

# The most frames one sequence may name: far above any animation, and low enough that a slip
# (0-99999999) is refused before it is written out.
MAX_LENGTH = 10_000

_PART = re.compile(r"(\d+)(?:-(\d+)(?:/(\d+))?)?")


def parse_sequence(text: str) -> list[int]:
    """The frames ``text`` names, in its order, repeats kept."""
    parts = [part for part in re.split(r"[,\s]+", text.strip()) if part]
    if not parts:
        raise SequenceError("sequence.empty", "name the frames, as 8,10,13,10 or 7-51/2")
    order: list[int] = []
    for part in parts:
        named = _frames_of(part)
        if len(order) + len(named) > MAX_LENGTH:
            raise SequenceError(
                "sequence.too_long", "a sequence has at most {max} frames", max=MAX_LENGTH
            )
        order += named
    return order


def _frames_of(part: str) -> range:
    """One part: a frame, or a range of them, up or down, its end taken when a step lands on it."""
    found = _PART.fullmatch(part)
    if found is None:
        raise SequenceError(
            "sequence.malformed",
            "{part!r} is not a frame or a range of them, as 8, 12-23 or 7-51/2",
            part=part,
        )
    first = int(found[1])
    if found[2] is None:
        return range(first, first + 1)
    last, step = int(found[2]), int(found[3] or 1)
    if step < 1:
        raise SequenceError("sequence.step", "the step in {part!r} must be at least 1", part=part)
    return range(first, last + 1, step) if last >= first else range(first, last - 1, -step)


def check_sequence(order: Sequence[int], count: int) -> list[int]:
    """``order`` when each of it is one of ``count`` frames, else the refusal that says which."""
    if not order:
        raise SequenceError("sequence.empty", "name the frames, as 8,10,13,10 or 7-51/2")
    for frame in order:
        if not 0 <= frame < count:
            raise SequenceError(
                "sequence.no_frame",
                "no frame {frame}: there are {count}, counted from 0",
                frame=frame,
                count=count,
            )
    return list(order)
