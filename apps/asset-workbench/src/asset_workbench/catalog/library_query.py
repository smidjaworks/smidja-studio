"""The assets' search box: ``state:review tag:fox -tag:old pipeline:flux seed:40..60 walk``.

The same words-and-terms shape as the prompt library's (``prompt_query``), with the assets' own
keys. A term the box does not know, ``http://x``, is an ordinary word, so a prompt with a colon
in it can still be found; so is a known key with a value it cannot read (``seed:many``).
Collections are such strings kept under a name. The keys, and what each keeps:

- ``tag:`` / ``-tag:`` all of these tags, none of those; ``project:`` / ``-project:`` made in
  any of these projects (games) or none of those; ``label:`` in its name.
- ``kind:`` still, clip, track, sheet, animation (any of them).
- ``state:`` to review (``review``), kept, dropped (any of them); ``all`` is every state.
- ``pipeline:`` / ``-pipeline:`` made by a pipeline whose file name holds this; ``tab:`` from
  this generate tab (its id); ``run:`` from this run (its folder, ``run-20261031-080412``);
  ``job:`` made by this job of the render line (its id, ``rq-1a2b3c``; several with commas), which
  may span run folders (a retry makes a folder per image).
- ``seed:`` 42, or a range ``40..60``.
- ``starred:yes``, ``imported:yes`` (a file from the person's disk), ``missing:yes`` (its file is gone), ``busy:yes`` (its border is not one flat
  colour; pictures only).
- ``date:`` today, yesterday, week (the last seven days), 2026-10-30, or a range of days
  ``2026-10-01..2026-10-15`` (``10-01..10-15`` is this year); a day is the local one.
- ``size:`` square, tall, wide, or ``>=512`` (its longer side); ``w:`` and ``h:`` ``>=512``,
  ``<300``, ``=64`` against the width and height in px.
- ``bytes:`` ``>2mb``, ``<500kb``, ``>=1000`` against the file's size.
- ``used:`` catalog, frameset, level, board, or none (used by none of them).
- ``from:<id>`` made from that asset (its history); ``like:<id>`` in the same look group as that
  asset (the gallery's *by look*); ``character:<name>`` a picture of that catalog character.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, timedelta

from ..media import LIBRARY_KINDS
from .prompt_query import TERM

KINDS = LIBRARY_KINDS
STATES = ("to_review", "kept", "dropped")
YES = {"yes", "true", "1", "on"}
USES = ("catalog", "frameset", "level", "board", "none")
SHAPES = ("square", "tall", "wide")
# What ``state:`` reads, by what may be typed.
STATE_WORDS = {
    "to_review": "to_review",
    "to-review": "to_review",
    "to review": "to_review",
    "review": "to_review",
    "new": "to_review",
    "kept": "kept",
    "keep": "kept",
    "dropped": "dropped",
    "drop": "dropped",
}
_COMPARE = re.compile(r"^(>=|<=|>|<|=)?\s*(\d+(?:\.\d+)?)\s*([kmg]?b?)?$")
_UNITS = {"": 1, "b": 1, "k": 1024, "kb": 1024, "m": 1024**2, "mb": 1024**2, "g": 1024**3}
_UNITS["gb"] = 1024**3
_DAY = re.compile(r"^(?:(\d{4})-)?(\d{1,2})-(\d{1,2})$")


@dataclass
class LibraryQuery:
    # every one must appear in the prompt, label, a tag or the name of another game it came from
    words: list[str] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)  # all of them
    not_tags: list[str] = field(default_factory=list)
    projects: list[str] = field(default_factory=list)  # any of them
    not_projects: list[str] = field(default_factory=list)
    labels: list[str] = field(default_factory=list)  # each must appear in the label
    kinds: list[str] = field(default_factory=list)  # any of them
    starred: bool = False
    imported: bool = False  # brought in from the person's disk
    missing: bool = False
    # The review state: any of them; empty is "the caller's default" (``all_states`` says every).
    states: list[str] = field(default_factory=list)
    all_states: bool = False
    pipelines: list[str] = field(default_factory=list)  # any of them, as part of the file name
    not_pipelines: list[str] = field(default_factory=list)
    tabs: list[str] = field(default_factory=list)  # any of them
    runs: list[str] = field(default_factory=list)  # any of them
    jobs: list[str] = field(default_factory=list)  # render line job ids; any of them
    seed: tuple[int, int] | None = None  # from, to (both in)
    busy: bool = False
    days: tuple[str, str] | None = None  # the first and the last local day, YYYY-MM-DD
    shapes: list[str] = field(default_factory=list)  # all of them (two can never both hold)
    # (side, op, px): side is "long" (size:), "w" or "h".
    sizes: list[tuple[str, str, float]] = field(default_factory=list)
    bytes: list[tuple[str, float]] = field(default_factory=list)  # (op, bytes)
    used: list[str] = field(default_factory=list)  # any of them
    made_from: list[str] = field(default_factory=list)  # asset ids; each must hold
    like: list[str] = field(default_factory=list)  # asset ids; each must hold
    characters: list[str] = field(default_factory=list)  # names or ids; any of them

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
                self.imported,
                self.missing,
                self.states,
                self.all_states,
                self.pipelines,
                self.not_pipelines,
                self.tabs,
                self.runs,
                self.jobs,
                self.seed,
                self.busy,
                self.days,
                self.shapes,
                self.sizes,
                self.bytes,
                self.used,
                self.made_from,
                self.like,
                self.characters,
            )
        )

    def needs_disk(self) -> bool:
        """Does a term ask what only the disk or another file can answer (see ``features/gallery/assets``)?"""
        return bool(
            self.missing
            or self.busy
            or self.used
            or self.made_from
            or self.like
            or self.characters
            or self.jobs
        )


def _compare(text: str, *, units: bool = False) -> tuple[str, float] | None:
    """``>=512`` as (">=", 512.0); ``>2mb`` as (">", 2097152.0) when ``units``; None when unread."""
    match = _COMPARE.match(text.replace(" ", ""))
    if match is None:
        return None
    op, number, unit = match.group(1) or "=", float(match.group(2)), (match.group(3) or "")
    if unit and not units:
        return None
    if units:
        if unit not in _UNITS:
            return None
        number *= _UNITS[unit]
    return op, number


def _seed(text: str) -> tuple[int, int] | None:
    low, dots, high = text.partition("..")
    try:
        first = int(low)
        return (first, int(high)) if dots else (first, first)
    except ValueError:
        return None


def _day(text: str, today: date) -> date | None:
    match = _DAY.match(text)
    if match is None:
        return None
    year = int(match.group(1)) if match.group(1) else today.year
    try:
        return date(year, int(match.group(2)), int(match.group(3)))
    except ValueError:
        return None


def _days(text: str, today: date) -> tuple[str, str] | None:
    """The first and last local day ``date:`` names, or None when it names none."""
    if text == "today":
        first = last = today
    elif text == "yesterday":
        first = last = today - timedelta(days=1)
    elif text in ("week", "this week"):
        first, last = today - timedelta(days=6), today
    elif ".." in text:
        low, _, high = text.partition("..")
        first, last = _day(low, today), _day(high, today)
        if first is None or last is None:
            return None
    else:
        first = last = _day(text, today)
        if first is None:
            return None
    if last < first:
        first, last = last, first
    return first.isoformat(), last.isoformat()


def parse(text: str, *, today: date | None = None) -> LibraryQuery:
    """Read a search string; a malformed one still means something rather than raising."""
    today = today or date.today()
    query = LibraryQuery()
    for match in TERM.finditer(text or ""):
        minus, key, quoted, bare = match.groups()
        value = (quoted if quoted is not None else bare or "").strip()
        key = (key or "").lower()
        word = value.casefold()
        if _term(query, key, word, bool(minus), today):
            continue
        # not a term: the whole thing, key and dash included, is a word to find
        plain = (
            (quoted if quoted is not None and not key and not minus else match.group(0))
            .strip('"')
            .strip()
        )
        if plain:
            query.words.append(" ".join(plain.split()).casefold())
    return query


_NEGATABLE = {
    "tag": ("tags", "not_tags"),
    "project": ("projects", "not_projects"),
    "pipeline": ("pipelines", "not_pipelines"),
}
_APPENDED = {
    "label": "labels",
    "tab": "tabs",
    "run": "runs",
    "from": "made_from",
    "like": "like",
    "character": "characters",
}
_YES_FLAGS = ("starred", "imported", "missing", "busy")


def _term(query: LibraryQuery, key: str, word: str, minus: bool, today: date) -> bool:
    """Put one ``key:word`` term on ``query``; False when it is no term (so it is a word)."""
    if not key or not word:
        return False
    if key in _NEGATABLE:
        yes, no = _NEGATABLE[key]
        getattr(query, no if minus else yes).append(word)
        return True
    if minus:
        return False
    if key in _APPENDED:
        getattr(query, _APPENDED[key]).append(word)
        return True
    if key in _YES_FLAGS:
        setattr(query, key, word in YES)
        return True
    return _valued_term(query, key, word, today)


def _valued_term(query: LibraryQuery, key: str, word: str, today: date) -> bool:
    """The terms whose word must be understood (a kind, a state, a number, a date)."""
    if key == "kind" and word in KINDS:
        query.kinds.append(word)
    elif key == "state":
        return _state_term(query, word)
    elif key == "job":
        query.jobs.extend(one for one in word.split(",") if one)
    elif key == "seed" and (seed := _seed(word)) is not None:
        query.seed = seed
    elif key == "date" and (days := _days(word, today)) is not None:
        query.days = days
    elif key == "used" and word in USES:
        query.used.append(word)
    else:
        return _size_term(query, key, word)
    return True


def _state_term(query: LibraryQuery, word: str) -> bool:
    if word in ("all", "any"):
        query.all_states = True
    elif word in STATE_WORDS:
        query.states.append(STATE_WORDS[word])
    else:
        return False
    return True


def _size_term(query: LibraryQuery, key: str, word: str) -> bool:
    if key == "size" and word in SHAPES:
        query.shapes.append(word)
    elif key in ("size", "w", "h") and (found := _compare(word)) is not None:
        query.sizes.append(("long" if key == "size" else key, *found))
    elif key == "bytes" and (found := _compare(word, units=True)) is not None:
        query.bytes.append(found)
    else:
        return False
    return True
