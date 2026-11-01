"""How tags are compared: which look alike, and where a word a model said belongs.

Pure and deterministic, no model asked: two tags look alike when they are the same once
spaces, hyphens and underscores are taken out and a simple plural is made singular
(``pixel-art``, ``pixelart`` and ``pixel art``; ``robe`` and ``robes``). The tags tab offers
those for a merge (``look_alike_groups``), and describe's tag suggestions sort the words the
vision model said into the game's tags, old spellings of them, and new ones (``sort_words``).
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping

from ..marks import MAX_TAG_LENGTH

_SEPARATORS = re.compile(r"[\s_\-]+")
# What a model wraps a word in: quotes, bullets, numbering, a full stop.
_TRIM = " \t\"'`*•.;:!?()[]{}#"


def look_key(tag: str) -> str:
    """What a tag reads as when spelling is set aside: no separators, a simple plural made
    singular (``-ies`` to ``-y``, ``-es`` after s, x, z, ch, sh, else a last ``-s``)."""
    key = _SEPARATORS.sub("", tag.lower())
    if len(key) > 4 and key.endswith("ies"):
        return key[:-3] + "y"
    if len(key) > 3 and key.endswith("es") and key[:-2].endswith(("s", "x", "z", "ch", "sh")):
        return key[:-2]
    if len(key) > 3 and key.endswith("s") and not key.endswith("ss"):
        return key[:-1]
    return key


def pair(a: str, b: str) -> tuple[str, str]:
    """Two tags in the order ``tag_pairs`` keeps them."""
    return (a, b) if a <= b else (b, a)


def look_alike_groups(
    totals: Mapping[str, int], apart: Iterable[tuple[str, str]] = ()
) -> list[dict]:
    """The tags that look alike, as ``[{tag, others}]``: ``tag`` the one to keep (the most used,
    then the one with a hyphen, then the first by name), ``others`` the ones that would merge into
    it. A pair marked as not the same (``apart``) is left out; a group left with none goes."""
    apart_pairs = {pair(a, b) for a, b in apart}
    by_key: dict[str, list[str]] = {}
    for tag in totals:
        by_key.setdefault(look_key(tag), []).append(tag)
    groups = []
    for tags in by_key.values():
        if len(tags) < 2:
            continue
        kept = sorted(tags, key=lambda t: (-totals[t], "-" not in t, t))[0]
        others = sorted(t for t in tags if t != kept and pair(kept, t) not in apart_pairs)
        if others:
            groups.append({"tag": kept, "others": others})
    return sorted(groups, key=lambda g: g["tag"])


def as_tag(word: str) -> str | None:
    """A word a model said as a tag would be written: lower case, words joined by hyphens,
    what wraps it trimmed; None when nothing is left or it is too long for a tag."""
    text = word.strip().strip(_TRIM).lower()
    text = re.sub(r"\s+", "-", text)
    text = re.sub(r"-{2,}", "-", text).strip("-")
    if not text or len(text) > MAX_TAG_LENGTH:
        return None
    return text


def sort_words(words: Iterable[str], vocabulary: Iterable[str], aliases: Mapping[str, str]) -> dict:
    """Where each word belongs: ``listed``, the game's tags it names (said as they are, as an
    old spelling, or as one that looks like a tag); ``said_as``, ``{word, tag}`` for each said
    another way; and ``new``, as tags would be written. Each once, in the order said."""
    known = list(dict.fromkeys(vocabulary))
    known_set = set(known)
    by_key: dict[str, str] = {}
    for tag in known:
        by_key.setdefault(look_key(tag), tag)
    listed: list[str] = []
    said_as: list[dict] = []
    new: list[str] = []
    for word in words:
        spoken = " ".join(str(word).split()).lower().strip(_TRIM)
        tag = as_tag(spoken)
        if tag is None:
            continue
        found = next(
            (
                kept
                for kept in (
                    spoken if spoken in known_set else None,
                    tag if tag in known_set else None,
                    aliases.get(spoken),
                    aliases.get(tag),
                    by_key.get(look_key(tag)),
                )
                if kept
            ),
            None,
        )
        if found is None:
            if tag not in new:
                new.append(tag)
            continue
        if found not in (spoken, tag) and found not in listed:
            said_as.append({"word": spoken, "tag": found})
        if found not in listed:
            listed.append(found)
    return {"listed": listed, "said_as": said_as, "new": [t for t in new if t not in listed]}
