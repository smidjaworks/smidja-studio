"""The prompt library's search box: ``project:fox-girl tag:idle -tag:old "fox girl" walk``.

A query is words and a few ``key:value`` terms, split on spaces; double quotes keep a
phrase (or a value with spaces) together. Parsing is pure so the page and the tests can
agree on what a string means; the repository turns the result into SQL.

``key`` is one of ``project``, ``tag``, ``label``. A ``-`` in front negates a ``project``
or ``tag`` term. ``is:root``, ``is:variation`` and ``has:variations`` are flags on where a
prompt sits in a family of variations. Anything else, ``http://x`` or ``-ish``, is an ordinary word, so a prompt
containing a colon can still be found.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

KEYS = ("project", "tag", "label")
FLAGS = {"is": ("root", "variation"), "has": ("variations",)}  # key -> the values it takes

_TERM = re.compile(r'(-?)(?:([A-Za-z]+):)?(?:"([^"]*)"|(\S+))')


@dataclass
class Query:
    words: list[str] = field(
        default_factory=list
    )  # every one must appear in the prompt, label, project or a tag
    tags: list[str] = field(default_factory=list)  # all of them
    not_tags: list[str] = field(default_factory=list)
    projects: list[str] = field(default_factory=list)  # any of them
    not_projects: list[str] = field(default_factory=list)
    labels: list[str] = field(default_factory=list)  # each must appear in the label
    flags: list[str] = field(default_factory=list)  # "is:root", "is:variation", "has:variations"

    def is_empty(self) -> bool:
        return not any(
            (
                self.words,
                self.tags,
                self.not_tags,
                self.projects,
                self.not_projects,
                self.labels,
                self.flags,
            )
        )


def parse(text: str) -> Query:
    """Read a search string; a malformed one still means something rather than raising."""
    query = Query()
    for match in _TERM.finditer(text or ""):
        minus, key, quoted, bare = match.groups()
        value = (quoted if quoted is not None else bare or "").strip()
        key = (key or "").lower()
        if key in KEYS and value:
            target = {
                ("tag", False): query.tags,
                ("tag", True): query.not_tags,
                ("project", False): query.projects,
                ("project", True): query.not_projects,
                ("label", False): query.labels,
            }.get((key, bool(minus)))
            if target is not None:
                target.append(value.casefold())
                continue
        if key in FLAGS and not minus and value.casefold() in FLAGS[key]:
            query.flags.append(f"{key}:{value.casefold()}")
            continue
        # not a term: the whole thing, key and dash included, is a word to find
        word = (
            (quoted if quoted is not None and not key and not minus else match.group(0))
            .strip('"')
            .strip()
        )
        if word:
            query.words.append(" ".join(word.split()).casefold())
    return query
