"""Names an export gives its files: slugs, ids from a pattern, and a path kept inside its folder."""

from __future__ import annotations

import os
import re
from collections.abc import Mapping
from pathlib import Path, PurePosixPath, PureWindowsPath

# What a file name made from a label or an id may not hold.
UNSAFE_IN_NAMES = re.compile(r"[^A-Za-z0-9._-]+")


def slug(text: str, fallback: str = "level") -> str:
    """Lowercase letters and digits joined by underscores: a file or node name Godot and the
    game export both take; ``fallback`` when nothing is left."""
    return re.sub(r"[^a-z0-9]+", "_", str(text).lower()).strip("_") or fallback


def unique(taken: set[str], wanted: str) -> str:
    """``wanted``, or ``wanted_2``, ``wanted_3``... when it is taken; the name given is then taken."""
    name, n = wanted, 2
    while name in taken:
        name, n = f"{wanted}_{n}", n + 1
    taken.add(name)
    return name


def make_id(pattern: str, tokens: Mapping[str, str]) -> str:
    """The id a pattern gives: each ``{token}`` filled with the slug of its value in ``tokens``
    (the host says which tokens there are, and what each is for one file), empty parts and
    separators tidied away (an empty token leaves no folder).

    ValueError for a pattern with no token (every file would share one id) or one ``tokens``
    does not have.
    """
    known = ", ".join("{" + t + "}" for t in tokens)
    used = re.findall(r"\{(\w*)\}", pattern)
    unknown = [t for t in used if t not in tokens]
    if unknown:
        raise ValueError(f"id pattern has no {{{unknown[0]}}}; use {known}")
    if not used:
        raise ValueError(f"id pattern needs at least one of {known}")
    filled = pattern.format(**{token: slug(value, "") for token, value in tokens.items()})
    parts: list[str] = []
    for part in filled.replace("\\", "/").split("/"):
        part = re.sub(r"[^a-z0-9_-]+", "", part.lower()).strip("_-")
        # A direction left empty (a one-direction character) leaves a dangling "walk_": tidy it.
        part = re.sub(r"_{2,}", "_", part)
        if part:
            parts.append(part)
    if not parts:
        raise ValueError("id pattern gives an empty id")
    return "/".join(parts)


def inside(root: Path, rel: str) -> Path | None:
    """``root / rel`` when it stays inside ``root``; None for an absolute path or one that climbs
    out. By the words of ``rel``: a folder of the game that is a link (its ``assets`` on another
    disk) is the game's own, and is written through."""
    # Both spellings on every system: a `C:/...` from a Windows page is not a folder name on Linux.
    if not rel or PurePosixPath(rel).is_absolute() or PureWindowsPath(rel).anchor:
        return None
    base = root.resolve()
    target = Path(os.path.normpath(base / rel))
    return target if base in target.parents else None
