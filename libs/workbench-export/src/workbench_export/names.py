"""Names an export gives its files: slugs, ids from a pattern, and a path kept inside its folder."""

from __future__ import annotations

import re
from pathlib import Path, PurePosixPath, PureWindowsPath

# What a file name made from a label or an id may not hold.
UNSAFE_IN_NAMES = re.compile(r"[^A-Za-z0-9._-]+")

# A variation's sheets go in a folder of their own under the character's; a character with no
# variations has an empty {variation}, and the empty part goes (``knight/walk_down``).
DEFAULT_PATTERN = "{character}/{variation}/{animation}_{direction}"
TOKENS = ("character", "variation", "animation", "direction")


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


def make_id(
    pattern: str, character: str, animation: str, direction: str, variation: str = ""
) -> str:
    """The id a pattern gives: its tokens filled with slugs, empty parts and separators tidied away
    (an empty ``{variation}`` leaves no folder).

    ValueError for a pattern with no token (every sheet would share one id) or an unknown ``{token}``.
    """
    used = re.findall(r"\{(\w*)\}", pattern)
    unknown = [t for t in used if t not in TOKENS]
    if unknown:
        raise ValueError(
            f"id pattern has no {{{unknown[0]}}}; use {', '.join('{' + t + '}' for t in TOKENS)}"
        )
    if not used:
        raise ValueError(
            f"id pattern needs at least one of {', '.join('{' + t + '}' for t in TOKENS)}"
        )
    filled = pattern.format(
        character=slug(character, ""),
        variation=slug(variation, ""),
        animation=slug(animation, ""),
        direction=slug(direction, ""),
    )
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
    """``root / rel`` when it stays inside ``root``; None for an absolute path or one that climbs out."""
    # Both spellings on every system: a `C:/...` from a Windows page is not a folder name on Linux.
    if not rel or PurePosixPath(rel).is_absolute() or PureWindowsPath(rel).anchor:
        return None
    base = root.resolve()
    target = (base / rel).resolve()
    return target if base in target.parents else None
