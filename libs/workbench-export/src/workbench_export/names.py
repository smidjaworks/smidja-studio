"""Names an export gives its files: slugs, ids from a pattern, and a path kept inside its folder."""

from __future__ import annotations

import hashlib
import os
import re
import unicodedata
from collections.abc import Mapping
from pathlib import Path, PurePosixPath, PureWindowsPath

# What a file name made from a label or an id may not hold.
UNSAFE_IN_NAMES = re.compile(r"[^A-Za-z0-9._-]+")


# Lowercase letters that taking the accents off does not turn into ASCII, each spelled out: Latin
# ones, then the Cyrillic and the Greek alphabet.
_SPELLINGS = """
ß=ss æ=ae œ=oe ø=o ł=l đ=d ð=d þ=th ħ=h ı=i ŋ=ng ŧ=t ə=e
а=a б=b в=v г=g ґ=g д=d е=e є=ye ж=zh з=z и=i і=i к=k л=l м=m н=n о=o п=p р=r с=s т=t у=u ф=f
х=kh ц=ts ч=ch ш=sh щ=shch ъ= ы=y ь= э=e ю=yu я=ya ђ=dj ј=j љ=lj њ=nj ћ=c џ=dz
α=a β=v γ=g δ=d ε=e ζ=z η=i θ=th ι=i κ=k λ=l μ=m ν=n ξ=x ο=o π=p ρ=r σ=s ς=s τ=t υ=y φ=f χ=ch
ψ=ps ω=o
"""
_PAIRS = (pair.partition("=") for pair in _SPELLINGS.split())
_SPELLED = str.maketrans({letter: spelled for letter, _, spelled in _PAIRS})


def _folded(text: str) -> str:
    """``text`` in lowercase with its accents off and the letters of ``_SPELLINGS`` in ASCII."""
    apart = unicodedata.normalize("NFKD", text).lower()
    bare = "".join(c for c in apart if not unicodedata.combining(c))
    return bare.translate(_SPELLED)


def slug(text: str, fallback: str = "level") -> str:
    """Lowercase ASCII letters and digits joined by underscores: a file or node name Godot and the
    game export both take; ``fallback`` when nothing is left. An accent is taken off (``Liška`` is
    ``liska``). A name with letters that have no spelling here (Chinese, Arabic) ends in a mark made
    from the whole name, the same every time, so two such names never come out as one."""
    folded = _folded(str(text))
    kept = re.sub(r"[^a-z0-9]+", "_", folded).strip("_") or fallback
    if not any(c.isalnum() and not c.isascii() for c in folded):
        return kept
    whole = unicodedata.normalize("NFKC", str(text)).casefold().strip()
    return f"{kept}_{hashlib.sha256(whole.encode()).hexdigest()[:8]}".strip("_")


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
