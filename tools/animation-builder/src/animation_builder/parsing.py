"""Reading a resize out of words, and the complaint about words that do not read.

The command line's ``--resize`` and a library caller's knob read the same grammar, so it lives
here once. A complaint is a ``ParseError``: a ``ValueError`` whose message is the command line's,
carrying a code a caller can say in its own voice. ``timing`` raises it for holds, repeats and
durations.
"""

from __future__ import annotations

import re

_SIZE = re.compile(r"^(\d+)x(\d+)$", re.IGNORECASE)


class ParseError(ValueError):
    """Words that are not a size, or a timing the frames cannot take: ``ParseError("animate.resize_malformed", "...", value=...)``."""

    def __init__(self, code: str, template: str, **params: object) -> None:
        self.code = code
        self.template = template
        self.params = params
        self.message = template.format(**params) if params else template
        super().__init__(self.message)


def parse_size(value: str) -> tuple[int, int]:
    """A ``128x128`` resize as ``(width, height)``, 1x1 the floor."""
    match = _SIZE.match(value.strip())
    if not match:
        raise ParseError(
            "animate.resize_malformed", "resize must look like 128x128, not {value!r}", value=value
        )
    width, height = int(match.group(1)), int(match.group(2))
    if width < 1 or height < 1:
        raise ParseError("animate.resize_too_small", "resize must be at least 1x1")
    return width, height
