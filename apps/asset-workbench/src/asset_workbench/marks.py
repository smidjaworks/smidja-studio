"""The marks a person puts on an image: a star and free-text tags.

Both the session's renders (kept in the project's ``renders/images.json``) and the
library's entries carry them, so the rules for what a tag may be live here once.
"""

from __future__ import annotations

from collections.abc import Mapping

from sprite_workbench.web.errors import Invalid

MAX_TAG_LENGTH = 24
MAX_TAGS = 12


def clean_tags(tags, *, strict: bool = True, aliases: Mapping[str, str] | None = None) -> list[str]:
    """Tags trimmed, lower-cased and de-duplicated in order; blanks are dropped.

    ``aliases`` maps an old spelling to the tag the game kept for it (the game place's tags
    tab, ``catalog/repository/tags.py``), so a tag typed as ``foxgirl`` saves as ``fox-girl``.

    Raises ``ValueError`` for a tag that is too long or a list that is too big,
    rather than cutting it silently: the person typed that tag. ``strict=False``
    is for reading what is already stored, where a refusal would make a project
    or the whole library unopenable over one bad entry: it cuts instead.
    """
    seen: list[str] = []
    for tag in tags or ():
        text = " ".join(str(tag).split()).lower()
        if aliases:
            text = aliases.get(text, text)
        if not text or text in seen:
            continue
        if len(text) > MAX_TAG_LENGTH:
            if strict:
                raise Invalid(
                    "tag.too_long",
                    "a tag can be at most {max} characters: {tag!r}",
                    max=MAX_TAG_LENGTH,
                    tag=text[:30],
                )
            text = text[:MAX_TAG_LENGTH].rstrip()
            if text in seen:
                continue
        seen.append(text)
    if len(seen) > MAX_TAGS:
        if strict:
            raise Invalid("tag.too_many", "an image can have at most {max} tags", max=MAX_TAGS)
        seen = seen[:MAX_TAGS]
    return seen


def marks_of(item: dict) -> dict:
    """An item's marks, with the defaults for one saved before marks existed."""
    return {
        "starred": bool(item.get("starred", False)),
        "tags": clean_tags(item.get("tags"), strict=False),
    }


def apply_marks(
    item: dict,
    *,
    starred: bool | None = None,
    tags: list[str] | None = None,
    add_tags: list[str] | None = None,
    remove_tags: list[str] | None = None,
    aliases: Mapping[str, str] | None = None,
) -> dict:
    """The new marks for ``item``: set the star, replace the tags, or add and remove some.
    A tag given under an old spelling (``aliases``) is the tag kept for it."""
    current = marks_of(item)
    new_tags = current["tags"] if tags is None else clean_tags(tags, aliases=aliases)
    if add_tags:
        new_tags = clean_tags([*new_tags, *add_tags], aliases=aliases)
    if remove_tags:
        gone = {*clean_tags(remove_tags), *clean_tags(remove_tags, aliases=aliases)}
        new_tags = [t for t in new_tags if t not in gone]
    return {
        "starred": current["starred"] if starred is None else bool(starred),
        "tags": new_tags,
    }
