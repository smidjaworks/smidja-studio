"""How a frame set's size, box, cleaning and place in a room are said in words (``184x184``,
``0,383,544,575``), by the agent tools (``features/core/board_tools/sprites.py``) and the recipe steps
(``features/frames/recipe_steps.py``) alike, turned into the edit stage's knobs. What is left out
is left to the tool that does the work, which knows its own defaults."""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import cast

from sprite_workbench.web.errors import Invalid

# What a clean passes on to the edit stage's strays tab as it is.
CLEAN_KNOBS = (
    "leftover",
    "speck",
    "pinhole",
    "background",
    "tolerance",
    "speck_size",
    "hole_size",
    "leftover_size",
    "enclosed",
)
# A larger speck size clears every loose piece there is. Holes keep the cleaner's own size then,
# unless one is named, or the gap between an arm and the body would be filled too.
LARGEST_SPECK = 4096
SMALL_HOLE = 4
# What a crop finds by itself instead of a box.
FINDS = ("character", "everything")

_NUMBERS = re.compile(r"-?\d+(?:[x,]-?\d+)*\Z")
# What a warp takes as it is, as a size (parts of a tile too) and as four corners.
_WARP_PLAIN = ("wall", "wide", "high", "resample")
_WARP_SIZES = ("floor", "tile", "to")
_WARP_CORNERS = ("corners", "from")


def _numbers(value: object, between: str, count: int, form: str) -> list[int]:
    said = str(value).strip().lower()
    parts = said.split(between)
    if not _NUMBERS.match(said) or len(parts) != count or not all(_is_whole(p) for p in parts):
        raise Invalid(
            "sprites.numbers_malformed", "write it as {form}, not {given}", form=form, given=said
        )
    return [int(part) for part in parts]


def _is_whole(part: str) -> bool:
    return part.removeprefix("-").isdigit()


def size_of(value: object) -> tuple[int, int]:
    """``544x575`` as a width and a height."""
    width, height = _numbers(value, "x", 2, "WxH")
    return width, height


def place_of(value: object) -> tuple[int, int]:
    """``0,383`` as a corner."""
    x, y = _numbers(value, ",", 2, "X,Y")
    return x, y


def _pair_of(value: object, between: str, form: str) -> list[float]:
    """Two numbers with ``between`` them, parts of one too."""
    said = str(value).strip().lower()
    parts = [re.fullmatch(r"-?\d+(?:\.\d+)?", part) for part in said.split(between)]
    if len(parts) != 2 or None in parts:
        raise Invalid(
            "sprites.numbers_malformed", "write it as {form}, not {given}", form=form, given=said
        )
    return [float(part[0]) for part in parts if part]


def warp_knobs(args: Mapping[str, object]) -> dict[str, object]:
    """Where frames are laid (``floor`` ``3x2``, ``wall`` with ``wide``, ``corners`` or ``from``
    and ``to``, with the ``tile``) as frame-warper's knobs."""
    knobs = {knob: args[knob] for knob in _WARP_PLAIN if args.get(knob) is not None}
    for knob in _WARP_SIZES:
        if args.get(knob):
            knobs[knob] = _pair_of(args[knob], "x", "WxH")
    for knob in _WARP_CORNERS:
        if args.get(knob):
            corners = cast("list[object]", args[knob])
            knobs[knob] = [_pair_of(corner, ",", "X,Y") for corner in corners]
    return knobs


def clean_knobs(args: Mapping[str, object]) -> dict[str, object]:
    """The strays tab's knobs among ``args``; a speck size over :data:`LARGEST_SPECK` leaves the
    holes at their own size unless one is named."""
    knobs = {knob: args[knob] for knob in CLEAN_KNOBS if args.get(knob) is not None}
    specks = knobs.get("speck_size")
    if isinstance(specks, int) and specks > LARGEST_SPECK:
        knobs.setdefault("hole_size", SMALL_HOLE)
    return knobs


def resize_knobs(args: Mapping[str, object]) -> dict[str, object]:
    """``to`` (``WxH`` or ``art``) and what goes with it as the edit stage's resize knobs."""
    to = str(args["to"])
    if to == "art":
        size: dict[str, object] = {"art": True}
    else:
        width, height = size_of(to)
        size = {"width": width, "height": height}
    size["trim"] = not args.get("no_trim")
    return size | {knob: args[knob] for knob in ("fit", "anchor", "resample") if args.get(knob)}


def crop_knobs(args: Mapping[str, object]) -> dict[str, object]:
    """``crop`` (a box ``X,Y,W,H``, or what to find) and what goes with it as the edit stage's
    crop knobs."""
    crop = str(args["crop"])
    knobs: dict[str, object] = (
        {"find": crop} if crop in FINDS else {"box": _numbers(crop, ",", 4, "X,Y,W,H")}
    )
    return knobs | {
        knob: args[knob] for knob in ("after", "room", "resample") if args.get(knob) is not None
    }
