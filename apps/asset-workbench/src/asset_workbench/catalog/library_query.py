"""The assets' search: ``state:review tag:fox -tag:old pipeline:flux seed:40..60 walk``.

A search is words and ``key:value`` terms, split on spaces. Every term follows the same rules:

- ``-`` in front means *not*, of a term or a word (``-tag:old``, ``-walk``);
- a comma between values means *any of* (``kind:still,sheet``);
- double quotes keep a value with spaces or commas together (``project:"fox girl"``), and ``\\"``
  is a quote inside one; a quoted phrase alone is one word to find;
- a term said twice must hold twice, or widens the first, as its key says (``Key.repeats``).

``KEYS`` is the one list of the terms: what each is called, what it takes, how it is read. The
reader, the SQL (``repository/library_search.py``) and what the API says of the language
(``GET /assets/search-keys``) all go by it.

Reading never raises. What cannot be read is said in ``Query.problems``, in the shape of an
error's own problems (docs/spec/errors.md) with the ``term`` as typed and where it stands (``at``).
A key there is none of (``tagg:fox``) is still a word to find, as ``12:30`` or ``area:`` is; a
value its key cannot take (``state:keptt``) keeps nothing, so a search never finds more than was
asked. A web address and quoted text are plain words and no problem.

Collections are such strings kept under a name.
"""

from __future__ import annotations

import difflib
import re
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Literal, NotRequired, TypeAlias, TypedDict

from ..media import LIBRARY_KINDS

KINDS = LIBRARY_KINDS
STATES = ("to_review", "kept", "dropped")
USES = ("catalog", "frameset", "board", "none")
SHAPES = ("square", "tall", "wide")
MEDIA = ("image", "video", "audio")
# The longest search read: some two hundred ids (``id:a1b2c3d4,...``).
MAX_TEXT = 2000
# What ``state:`` reads, by what may be typed. ``all`` is every state.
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
    "all": "all",
    "any": "all",
}
_YES_NO = {
    **dict.fromkeys(("yes", "true", "1", "on"), True),
    **dict.fromkeys(("no", "false", "0", "off"), False),
}
_COMPARE = re.compile(r"^(>=|<=|>|<|=)?(\d+(?:\.\d+)?)([kmg]?b?)?$")
_UNITS = {"": 1, "b": 1, "k": 1024, "kb": 1024, "m": 1024**2, "mb": 1024**2, "g": 1024**3}
_UNITS["gb"] = 1024**3
_DAY = re.compile(r"^(?:(\d{4})-)?(\d{1,2})-(\d{1,2})$")

# A value as read: a word or an id, yes or no, a range of seeds or days, a comparison.
Value: TypeAlias = str | bool | tuple[int, int] | tuple[str, str] | tuple[str, float]
Reader: TypeAlias = Callable[[str, date], Value | None]


class Problem(TypedDict):
    """One thing in a search that could not be read."""

    code: str
    message: str
    params: dict[str, object]
    term: str
    at: int


class KeySaid(TypedDict):
    """A key as the API describes it: ``values`` when it takes one of a few, else ``examples``."""

    key: str
    about: str
    repeats: Literal["any", "all"]
    values: NotRequired[list[str]]
    examples: NotRequired[list[str]]


@dataclass(frozen=True)
class Key:
    """One term of the language. ``read`` answers what a value means, None when it means nothing
    here. ``repeats`` is what the term said twice asks: ``any`` of them, or ``all``."""

    name: str
    about: str
    read: Reader
    takes: tuple[str, ...]
    is_fixed: bool = False
    repeats: Literal["any", "all"] = "any"

    def said(self) -> KeySaid:
        said: KeySaid = {"key": self.name, "about": self.about, "repeats": self.repeats}
        if self.is_fixed:
            return {**said, "values": list(self.takes)}
        return {**said, "examples": list(self.takes)}


@dataclass(frozen=True)
class Term:
    """``key`` (``""`` for a word to find) and its values, any of which will do; not, ``negated``."""

    key: str
    values: tuple[Value, ...]
    negated: bool = False


@dataclass
class Query:
    terms: list[Term] = field(default_factory=list)
    problems: list[Problem] = field(default_factory=list)
    # A term's value could not be read, so nothing fits.
    is_unreadable: bool = False

    def of(self, key: str) -> list[Term]:
        return [term for term in self.terms if term.key == key]

    def without(self, key: str) -> Query:
        """The search less its terms of ``key``: what a count of that key's values is taken in."""
        return Query([t for t in self.terms if t.key != key], self.problems, self.is_unreadable)

    def is_empty(self) -> bool:
        return not self.terms and not self.is_unreadable


# ---- reading a value -------------------------------------------------------------------------


def _fold(text: str) -> str:
    return " ".join(text.split()).casefold()


def _word(text: str, _today: date) -> str | None:
    return _fold(text) or None


def _as_is(text: str, _today: date) -> str | None:
    return text.strip() or None


def _yes_no(text: str, _today: date) -> bool | None:
    return _YES_NO.get(_fold(text))


def _one_of(allowed: tuple[str, ...]) -> Reader:
    return lambda text, _today: _fold(text) if _fold(text) in allowed else None


def _state(text: str, _today: date) -> str | None:
    return STATE_WORDS.get(_fold(text))


def _seed(text: str, _today: date) -> tuple[int, int] | None:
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
    named = {
        "today": (today, today),
        "yesterday": (today - timedelta(days=1), today - timedelta(days=1)),
        "week": (today - timedelta(days=6), today),
        "this week": (today - timedelta(days=6), today),
    }
    word = _fold(text)
    if word in named:
        first, last = named[word]
        return first.isoformat(), last.isoformat()
    low, dots, high = word.partition("..")
    start, end = _day(low, today), _day(high if dots else low, today)
    if start is None or end is None:
        return None
    first, last = sorted((start, end))
    return first.isoformat(), last.isoformat()


def _compare(text: str, *, units: bool = False) -> tuple[str, float] | None:
    """``>=512`` as (">=", 512.0); ``>2mb`` as (">", 2097152.0) when ``units``; None when unread."""
    match = _COMPARE.match(_fold(text).replace(" ", ""))
    if match is None:
        return None
    op, number, unit = match.group(1) or "=", float(match.group(2)), (match.group(3) or "")
    if not units:
        return None if unit else (op, number)
    return (op, number * _UNITS[unit]) if unit in _UNITS else None


def _pixels(text: str, _today: date) -> tuple[str, float] | None:
    return _compare(text)


def _bytes(text: str, _today: date) -> tuple[str, float] | None:
    return _compare(text, units=True)


def _shape_or_pixels(text: str, _today: date) -> str | tuple[str, float] | None:
    return _fold(text) if _fold(text) in SHAPES else _compare(text)


_YES = ("yes", "no")
_DAYS = ("today", "yesterday", "week", "2026-10-30", "2026-10-01..2026-10-15")
KEYS: dict[str, Key] = {
    key.name: key
    for key in (
        Key(
            "state",
            "waiting for review, kept, put aside, or every one",
            _state,
            ("review", "kept", "dropped", "all"),
            is_fixed=True,
        ),
        Key("kind", "what it is", _one_of(KINDS), tuple(KINDS), is_fixed=True),
        Key("media", "a picture, a video or a sound", _one_of(MEDIA), MEDIA, is_fixed=True),
        Key("tag", "carries the tag", _word, ("fox", '"red fox"'), repeats="all"),
        Key("project", "made in the project (game) of that name", _word, ('"fox girl"',)),
        Key("label", "its name holds this", _word, ("walk",), repeats="all"),
        Key("character", "a catalog character's picture, or made from one", _word, ("mira",)),
        Key("set", "a sheet or animation made from the frame set", _word, ("walk",)),
        Key("starred", "has a star", _yes_no, _YES, is_fixed=True),
        Key("imported", "brought in from the disk", _yes_no, _YES, is_fixed=True),
        Key("missing", "its file is gone", _yes_no, _YES, is_fixed=True),
        Key("busy", "its background is not one flat colour", _yes_no, _YES, is_fixed=True),
        Key("sung", "a track with words sung", _yes_no, _YES, is_fixed=True),
        Key("used", "in use there, or nowhere", _one_of(USES), USES, is_fixed=True),
        Key("pipeline", "made by a pipeline whose file name holds this", _word, ("flux",)),
        Key("tab", "made in the generate tab with this id", _word, ("1",)),
        Key("run", "made in the run of this folder", _word, ("run-20261031-080412",)),
        Key("job", "made by the render line's job with this id", _word, ("rq-1a2b3c",)),
        Key("seed", "made with the seed, or one in the range", _seed, ("42", "40..60")),
        Key("date", "made or kept on the day, or in the days", _days, _DAYS),
        Key(
            "size",
            "its shape, or its longer side in pixels",
            _shape_or_pixels,
            (*SHAPES, ">=512"),
            repeats="all",
        ),
        Key("w", "its width in pixels", _pixels, (">=512", "64"), repeats="all"),
        Key("h", "its height in pixels", _pixels, ("<300", "64"), repeats="all"),
        Key("bytes", "its file's size", _bytes, (">2mb", "<500kb"), repeats="all"),
        Key("from", "made from the asset with this id", _as_is, ("a1b2c3d4",), repeats="all"),
        Key("like", "in the same look group as the asset", _as_is, ("a1b2c3d4",), repeats="all"),
        Key("id", "the assets with these ids", _as_is, ("a1b2c3d4,e5f6a7b8",)),
    )
}


def described() -> list[KeySaid]:
    """Every key, for whoever writes a search without having read this file."""
    return [key.said() for key in KEYS.values()]


# ---- reading a search ------------------------------------------------------------------------

_QUOTED = r'"(?:\\"|[^"])*(?:"|$)'
_TOKEN = re.compile(rf'(-?)(?:([A-Za-z]+):)?((?:{_QUOTED}|[^\s"])*)')
_PART = re.compile(rf'(?:{_QUOTED}|[^,"])+')


@dataclass(frozen=True)
class _Token:
    """One piece of a search as typed (``raw``, at ``at``): its sign, key and what follows."""

    raw: str
    at: int
    negated: bool
    key: str
    body: str

    @property
    def is_quoted(self) -> bool:
        return not self.key and self.body.startswith('"')


def _tokens(text: str) -> Iterator[_Token]:
    for match in _TOKEN.finditer(text):
        minus, key, body = match.groups()
        if match.group(0):
            yield _Token(match.group(0), match.start(), bool(minus), (key or "").lower(), body)


def _unquoted(text: str) -> str:
    """``text`` as it was meant: its quotes taken off, each ``\\"`` a quote."""
    return re.sub(r'\\"|"', lambda found: '"' if found.group(0) == '\\"' else "", text)


def _values(body: str) -> list[str]:
    """What a term's comma keeps apart, a comma inside quotes left alone."""
    return [one for part in _PART.findall(body) if (one := _unquoted(part).strip())]


def _problem(token: _Token, code: str, message: str, **params: str) -> Problem:
    return {
        "code": code,
        "message": message.format(**params),
        "params": dict(params),
        "term": token.raw,
        "at": token.at,
    }


def _no_key(token: _Token) -> Problem | None:
    """What is wrong with a key there is none of; nothing when it only looks like one (a web
    address, a disk's letter, a word that ends in a colon)."""
    if len(token.key) < 2 or not token.body or token.body.startswith("//"):
        return None
    near = difflib.get_close_matches(token.key, KEYS, n=1, cutoff=0.6)
    if near:
        message = "there is no term {key}; did you mean {near}?"
        return _problem(token, "search.unknown_key_near", message, key=token.key, near=near[0])
    return _problem(token, "search.unknown_key", "there is no term {key}", key=token.key)


def _read_word(query: Query, token: _Token) -> None:
    """A word to find: what no key claims, key and all."""
    if token.key and (problem := _no_key(token)) is not None:
        query.problems.append(problem)
    said = token.raw[1:] if token.negated and len(token.raw) > 1 else token.raw
    word = _fold(_unquoted(said))
    if word:
        query.terms.append(Term("", (word,), token.negated and len(token.raw) > 1))


def _read_term(query: Query, token: _Token, key: Key, today: date) -> None:
    """A term of ``key``: the values it can read, any of which will do; the others are problems,
    and one with none left to go by keeps nothing."""
    asked = _values(token.body)
    read = [key.read(one, today) for one in asked]
    good = tuple(dict.fromkeys(value for value in read if value is not None))
    for one, value in zip(asked or [""], read or [None], strict=True):
        if value is None:
            message = "{key} does not take {value}; it takes {takes}"
            if not one:
                message = "{key} says nothing; it takes {takes}"
            code = "search.bad_value" if one else "search.no_value"
            takes = ", ".join(key.takes)
            said = {"value": one} if one else {}
            near = difflib.get_close_matches(_fold(one), key.takes, n=1) if key.is_fixed else []
            if near:
                message = "{key} does not take {value}; did you mean {near}? It takes {takes}"
                code, said = "search.bad_value_near", {**said, "near": near[0]}
            query.problems.append(_problem(token, code, message, key=key.name, takes=takes, **said))
    if good:
        query.terms.append(Term(key.name, good, token.negated))
    else:
        query.is_unreadable = True


def _joined(terms: list[Term]) -> list[Term]:
    """The terms, those of a key that widens when repeated made one."""
    out: list[Term] = []
    held: dict[str, int] = {}
    for term in terms:
        if term.negated or not term.key or KEYS[term.key].repeats == "all":
            out.append(term)
        elif term.key in held:
            at = held[term.key]
            values = tuple(dict.fromkeys((*out[at].values, *term.values)))
            out[at] = Term(term.key, values)
        else:
            held[term.key] = len(out)
            out.append(term)
    return out


def parse(text: str, *, today: date | None = None) -> Query:
    """Read a search; whatever it says, it means something, and what it cannot is told."""
    query = Query()
    for token in _tokens(text or ""):
        key = KEYS.get(token.key)
        if key is None:
            _read_word(query, token)
        else:
            _read_term(query, token, key, today or date.today())
    query.terms = _joined(query.terms)
    return query
