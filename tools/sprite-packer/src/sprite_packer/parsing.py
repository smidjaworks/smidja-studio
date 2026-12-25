"""Reading a cell size and a background colour out of words.

The command line's ``--cell`` and ``--background`` and a library caller's knobs read the same
grammar, so it lives here once. A complaint is a ``ParseError``: a ``ValueError`` whose message
is the command line's, carrying a code a caller can say in its own voice. ``layout`` raises it for
a grid, a cell or a width the sprites do not fit.
"""

from __future__ import annotations

import re

from PIL import ImageColor

_CELL = re.compile(r"^(\d+)x(\d+)$", re.IGNORECASE)


class ParseError(ValueError):
    """Words that are not a cell or a colour, or a size the sprites do not fit:
    ``ParseError("pack.not_a_colour", "...", value=...)``."""

    def __init__(self, code: str, template: str, **params: object) -> None:
        self.code = code
        self.template = template
        self.params = params
        self.message = template.format(**params) if params else template
        super().__init__(self.message)


def parse_cell(value: str) -> tuple[int, int]:
    """A ``64x64`` cell size as ``(width, height)``, 1x1 the floor."""
    match = _CELL.match(value.strip())
    if not match:
        raise ParseError(
            "pack.cell_malformed", "cell must look like 64x64, not {value!r}", value=value
        )
    width, height = int(match.group(1)), int(match.group(2))
    if width < 1 or height < 1:
        raise ParseError("pack.cell_too_small", "cell must be at least 1x1")
    return width, height


def parse_color(value: str) -> tuple[int, int, int, int] | None:
    """A background colour as RGBA, or None for transparent (``none``, ``transparent`` or nothing).

    The grammar animation-builder's copy accepts too: a hex code, a colour name, or r,g,b[,a].
    """
    value = value.strip()
    if value.lower() in ("none", "transparent", ""):
        return None

    if "," in value:
        try:
            parts = [int(p) for p in value.split(",")]
        except ValueError:
            raise ParseError("pack.not_a_colour", "not a colour: {value!r}", value=value) from None
        if len(parts) == 3:
            parts.append(255)
        if len(parts) != 4 or not all(0 <= p <= 255 for p in parts):
            raise ParseError("pack.not_a_colour", "not a colour: {value!r}", value=value)
        red, green, blue, alpha = parts
        return red, green, blue, alpha

    try:
        return ImageColor.getcolor(value, "RGBA")  # type: ignore[return-value]
    except ValueError:
        raise ParseError("pack.not_a_colour", "not a colour: {value!r}", value=value) from None
