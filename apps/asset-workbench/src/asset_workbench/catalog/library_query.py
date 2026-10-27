"""The library's search box: ``tag:fox -tag:old project:"fox girl" kind:sheet starred:yes missing:yes walk``.

The same words-and-terms shape as the prompt library's (``prompt_query``), with the library's
own keys. ``project``, ``tag`` and ``label`` work as there; ``kind`` keeps any of the kinds
listed, ``starred:yes`` the starred entries and ``missing:yes`` those whose file is gone. A
term the box does not know, ``http://x``, is an ordinary word, so a prompt with a colon in it
can still be found. Collections are such strings kept under a name.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .prompt_query import _TERM

KINDS = ("still", "clip", "track", "sheet", "animation")
YES = {"yes", "true", "1", "on"}


@dataclass
class LibraryQuery:
    words: list[str] = field(
        default_factory=list
    )  # every one must appear in the prompt, label, project or a tag
    tags: list[str] = field(default_factory=list)  # all of them
    not_tags: list[str] = field(default_factory=list)
    projects: list[str] = field(default_factory=list)  # any of them
    not_projects: list[str] = field(default_factory=list)
    labels: list[str] = field(default_factory=list)  # each must appear in the label
    kinds: list[str] = field(default_factory=list)  # any of them
    starred: bool = False
    missing: bool = False

    def is_empty(self) -> bool:
        return not any(
            (
                self.words,
                self.tags,
                self.not_tags,
                self.projects,
                self.not_projects,
                self.labels,
                self.kinds,
                self.starred,
                self.missing,
            )
        )


def parse(text: str) -> LibraryQuery:
    """Read a search string; a malformed one still means something rather than raising."""
    query = LibraryQuery()
    for match in _TERM.finditer(text or ""):
        minus, key, quoted, bare = match.groups()
        value = (quoted if quoted is not None else bare or "").strip()
        key = (key or "").lower()
        word = value.casefold()
        if key == "tag" and value:
            (query.not_tags if minus else query.tags).append(word)
        elif key == "project" and value:
            (query.not_projects if minus else query.projects).append(word)
        elif key == "label" and value and not minus:
            query.labels.append(word)
        elif key == "kind" and not minus and word in KINDS:
            query.kinds.append(word)
        elif key == "starred" and not minus and value:
            query.starred = word in YES
        elif key == "missing" and not minus and value:
            query.missing = word in YES
        else:
            # not a term: the whole thing, key and dash included, is a word to find
            plain = (
                (quoted if quoted is not None and not key and not minus else match.group(0))
                .strip('"')
                .strip()
            )
            if plain:
                query.words.append(" ".join(plain.split()).casefold())
    return query
