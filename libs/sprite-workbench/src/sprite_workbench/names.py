"""Names that are files: what every system takes, so a game made on one opens on another.

Windows is the strictest of the systems a game moves between, so its rules are the rules
everywhere: none of ``<>:"/\\|?*`` or a control character, no device name (``CON``, ``PRN``,
``AUX``, ``NUL``, ``COM1``-``COM9``, ``LPT1``-``LPT9``, with or without an extension), no
trailing dot or space, at most 255 bytes in UTF-8. And two names that differ only by case are
one file on Windows and macOS, two on Linux: `same_name` says when they would collide.

`name_problem` says why a name is refused, for a caller that checks; `portable_part` and
`portable_name` mend one, for a caller that names a file from a label.
"""

from __future__ import annotations

import re
from typing import Literal

# What Windows refuses in a name; the control characters too.
_FORBIDDEN = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
DEVICE_NAMES = frozenset(
    {
        "CON",
        "PRN",
        "AUX",
        "NUL",
        *(f"COM{i}" for i in range(1, 10)),
        *(f"LPT{i}" for i in range(1, 10)),
    }
)
MAX_BYTES = 255

Problem = Literal["empty", "character", "device", "trailing", "length"]


def is_device(name: str) -> bool:
    """Whether Windows takes ``name`` for a device: ``nul``, ``Com1.txt``, ``aux .png``."""
    return name.split(".")[0].rstrip(" ").upper() in DEVICE_NAMES


def name_problem(name: str) -> Problem | None:
    """Why ``name`` is no file or folder name on every system, or None when it is one."""
    if not name:
        return "empty"
    if _FORBIDDEN.search(name):
        return "character"
    if is_device(name):
        return "device"
    if name.endswith((".", " ")):
        return "trailing"
    if len(name.encode("utf-8")) > MAX_BYTES:
        return "length"
    return None


def same_name(one: str, other: str) -> bool:
    """Whether two names are one file where case is not told apart (Windows, macOS)."""
    return one.casefold() == other.casefold()


def portable_part(text: str, fill: str = "_") -> str:
    """``text`` with every character no file name may hold as ``fill``: for a part of a name
    (a label a file is named with first), so nothing else changes."""
    return _FORBIDDEN.sub(fill, text)


def portable_name(name: str, fill: str = "_") -> str:
    """``name`` made a name every system takes: characters as `portable_part`, a trailing dot
    or space dropped, a device name given ``fill`` in front, cut to 255 bytes (whole
    characters). Empty when nothing is left."""
    mended = portable_part(name, fill).rstrip(". ")
    if mended and is_device(mended):
        mended = fill + mended if fill else ""
    data = mended.encode("utf-8")[:MAX_BYTES]
    return data.decode("utf-8", errors="ignore").rstrip(". ")
