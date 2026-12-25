"""The numbers a page's knobs carry, checked: what pack, animate and edit read alike.

JSON hands over ints, floats and booleans, and Python counts ``True`` as the int 1, so a knob
is a number only when it is an int or a float and not a bool. A complaint is an ``Invalid`` in
pack's words (``pack.not_whole``, ``pack.below_minimum``), which the stages have always used.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from typing import TypeGuard

from background_remover import parse_color

from .refusals import Invalid


def is_number(value: object) -> TypeGuard[int | float]:
    """Whether ``value`` is a finite JSON number (never a bool)."""
    return not isinstance(value, bool) and isinstance(value, (int, float)) and math.isfinite(value)


def whole(value: object, name: str, *, minimum: int) -> int:
    """A whole number of at least ``minimum`` out of JSON, or an ``Invalid`` naming ``name``."""
    if not is_number(value) or value != int(value):
        raise Invalid("pack.not_whole", "{field} must be a whole number", field=name)
    number = int(value)
    if number < minimum:
        raise Invalid("pack.below_minimum", "{field} must be >= {min}", field=name, min=minimum)
    return number


def key_colour(value: object) -> tuple[int, int, int] | None:
    """The background's colour a knob names (a hex code, a name or r,g,b), or None when it names
    none; an ``Invalid`` for words that are no colour."""
    if value in (None, ""):
        return None
    try:
        return parse_color(str(value))
    except ValueError:
        raise Invalid("pack.not_a_colour", "not a colour: {value!r}", value=value) from None


def maybe_whole(knobs: Mapping[str, object], name: str, *, minimum: int) -> int | None:
    """``whole`` of the knob ``name``, or None when it is not set (missing or empty)."""
    if knobs.get(name) in (None, ""):
        return None
    return whole(knobs[name], name, minimum=minimum)
