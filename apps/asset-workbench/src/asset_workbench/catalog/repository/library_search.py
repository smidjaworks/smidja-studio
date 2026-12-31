"""The assets searched, sorted, paged and counted, in the database.

``LibrarySearch`` turns a ``library_query.Query`` into SQL over ``library_entries``. What only
another file or table can answer (``OUTSIDE``: a file that is gone, a board that shows it, a look
group) is asked beforehand by whoever searches, as the ids each value stands for (``Held``).

A page is read from where the last one ended, not by how many rows came before, so a render that
lands meanwhile shifts nothing. ``best`` alone goes by number: how well a row fits is worked out
anew each time.
"""

from __future__ import annotations

import base64
import binascii
import json
import re
from collections import Counter
from collections.abc import Callable, Collection, Iterable, Mapping, Sequence
from datetime import UTC, date, datetime, time, timedelta
from typing import Literal, NotRequired, TypeAlias, TypedDict, cast

from sqlalchemy import (
    ColumnElement,
    Integer,
    and_,
    column,
    false,
    func,
    literal,
    literal_column,
    not_,
    or_,
    table,
    type_coerce,
)
from sqlalchemy.orm import aliased
from sqlmodel import Session, col, select

from sprite_workbench.web.errors import Invalid

from .. import library_query
from ..db import LibraryEntry, words
from ..library_query import Problem, Query, Term, Value
from .library import FILE_SIZE, KEPT, MADE_IN, PROJECT, PROJECT_PATH, LibraryRepository
from .library import json_at as _at
from .part import folded
from .tags import TagRepository, has_tag

Condition: TypeAlias = ColumnElement[bool]
Sort: TypeAlias = Literal["best", "newest", "oldest", "starred", "kept"]
# The ids each value of a term stands for, asked of what is not in the catalog's own rows.
Held: TypeAlias = Mapping[tuple[str, Value], Collection[str]]
# The keys ``Held`` answers.
OUTSIDE = ("missing", "sung", "used", "job", "from", "like", "character")
# The states kept when a search names none; None is every one.
States: TypeAlias = tuple[str, ...] | None

E = LibraryEntry
# An entry saved before the build half has no kind and reads as a still.
KIND = func.coalesce(E.kind, "still")
# What the search reads from ``extra``. A kept entry from before the assets has no tab or run.
TAB = _at("$.tab")
RUN = _at("$.run")
WORKFLOW = _at("$.params.workflow")
SEED = _at("$.seed")
WIDTH = func.coalesce(_at("$.width"), _at("$.params.width"))
HEIGHT = func.coalesce(_at("$.height"), _at("$.params.height"))
MADE_FROM_SET = _at("$.provenance.set")
# A file brought in from the person's disk: JSON true reads as 1.
IMPORTED = func.coalesce(_at("$.imported"), 0) == 1
# The first 19 characters of a stamp, which every way one was written agrees on.
CREATED = func.substr(func.coalesce(E.created, ""), 1, 19)
# What a name, a tag and a prompt weigh when the best fit comes first.
WEIGHTS = (8.0, 4.0, 1.0)
# How much of a run's prompt its count says.
PROMPT_SAID = 120
_RUN_DAY = re.compile(r"^run-(\d{4})(\d{2})(\d{2})-(\d{2})(\d{2})")
# The kinds that are a video or a sound; any other is a picture.
MEDIA_KINDS = {"video": ("clip",), "audio": ("track",)}

_OPS: dict[str, Callable[[ColumnElement[float], float], Condition]] = {
    ">=": lambda a, b: a >= b,
    "<=": lambda a, b: a <= b,
    ">": lambda a, b: a > b,
    "<": lambda a, b: a < b,
    "=": lambda a, b: a == b,
}


class Page(TypedDict):
    """A page of entries, how many fit in all, and where the next page starts (None: no more)."""

    entries: list[dict[str, object]]
    total: int
    next: str | None


class Found(Page):
    """A page, and what of the search could not be read."""

    problems: list[Problem]


class Counted(TypedDict):
    """One value of a group and how many carry it; a run says its tab, its newest and that one's
    prompt (its start) too."""

    value: str
    count: int
    tab: NotRequired[str | None]
    newest: NotRequired[str | None]
    prompt: NotRequired[str]


class Group(TypedDict):
    """A group's values, and how many more there are than were asked for."""

    items: list[Counted]
    more: int


class Counts(TypedDict):
    count: int
    groups: dict[str, Group]


# ---- a term as SQL ---------------------------------------------------------------------------


def _among(ids: Collection[str]) -> Condition:
    """The rows with one of ``ids``, however many: sent as one value."""
    asked = func.json_each(json.dumps(sorted(ids))).table_valued("value")
    return col(E.id).in_(select(asked.c.value))


def _local_day_stamps(first: str, last: str) -> tuple[str, str]:
    """The UTC stamps (to the second, as ``CREATED`` reads them) from the start of local day
    ``first`` to the start of the day after ``last``."""
    start = datetime.combine(date.fromisoformat(first), time()).astimezone(UTC)
    end = datetime.combine(date.fromisoformat(last) + timedelta(days=1), time()).astimezone(UTC)
    return (
        start.replace(tzinfo=None).isoformat(timespec="seconds"),
        end.replace(tzinfo=None).isoformat(timespec="seconds"),
    )


def _of_project(name: str) -> Condition:
    """The rows of the project ``name`` (folded): found among the projects there are, then by the
    index, whose ``lower`` alone would miss a capital outside ASCII."""
    other = aliased(LibraryEntry)
    key = func.lower(func.coalesce(other.project, literal_column("''")))
    return PROJECT.in_(select(key).where(folded(key) == name).distinct())


def is_indexed(word: str) -> bool:
    """Whether the word index finds ``word`` as a scan would: it needs three letters, and folds
    letters outside ASCII its own way."""
    return len(word) >= words.SHORTEST and word.isascii()


# ``library_words`` is no entity: its rowid, and the whole of it, which is what a search is of.
_WORDS = table(words.TABLE, column("rowid"))
_ROWID: ColumnElement[int] = _WORDS.c.rowid


def _matching(asked: str) -> Condition:
    """The rows of the word index that fit ``asked``, in its own query language."""
    return literal_column(words.TABLE).op("MATCH", is_comparison=True)(asked)


def _phrase(word: str) -> str:
    return '"' + word.replace('"', '""') + '"'


def _in_words(word: str) -> Condition:
    """The rows whose name, tags or prompt hold ``word``."""
    if is_indexed(word):
        return col(E.position).in_(select(_ROWID).where(_matching(_phrase(word))))
    return or_(
        folded(E.prompt).contains(word, autoescape=True),
        folded(E.label).contains(word, autoescape=True),
        has_tag("library", col(E.id), containing=word),
    )


def _created_in(value: Value) -> Condition:
    start, end = _local_day_stamps(*cast("tuple[str, str]", value))
    return and_(start <= CREATED, end > CREATED)


def _measures(side: Callable[[], ColumnElement[float]]) -> Callable[[Value], Condition]:
    """A comparison (``(">=", 512)``) of a side of the picture, one never measured left out."""

    def said(value: Value) -> Condition:
        op, pixels = cast("tuple[str, float]", value)
        return and_(WIDTH.is_not(None), HEIGHT.is_not(None), _OPS[op](side(), pixels))

    return said


def _size(value: Value) -> Condition:
    if not isinstance(value, str):
        return _measures(lambda: func.max(WIDTH, HEIGHT))(value)
    shape = {"square": WIDTH == HEIGHT, "tall": HEIGHT > WIDTH, "wide": WIDTH > HEIGHT}[value]
    return and_(WIDTH.is_not(None), HEIGHT.is_not(None), shape)


def _weighs(value: Value) -> Condition:
    op, size = cast("tuple[str, float]", value)
    return and_(FILE_SIZE.is_not(None), _OPS[op](FILE_SIZE, size))


def _state(value: Value) -> Condition:
    return literal(True) if value == "all" else col(E.state) == value


def _media(value: Value) -> Condition:
    if value in MEDIA_KINDS:
        return KIND.in_(MEDIA_KINDS[str(value)])
    return KIND.not_in([kind for kinds in MEDIA_KINDS.values() for kind in kinds])


# What each key asks of a row, for one of its values. ``OUTSIDE``'s and a word are the search's own.
_ASKS: dict[str, Callable[[Value], Condition]] = {
    "state": _state,
    "kind": lambda v: KIND.in_([v]),
    "media": _media,
    "tag": lambda v: has_tag("library", col(E.id), str(v)),
    "project": lambda v: _of_project(str(v)),
    "label": lambda v: folded(E.label).contains(str(v), autoescape=True),
    "set": lambda v: folded(func.coalesce(MADE_FROM_SET, "")) == v,
    "starred": lambda v: col(E.starred).is_(bool(v)),
    "imported": lambda v: IMPORTED if v else not_(IMPORTED),
    "busy": lambda v: col(E.busy).is_(bool(v)),
    "pipeline": lambda v: folded(func.coalesce(WORKFLOW, "")).contains(str(v), autoescape=True),
    "tab": lambda v: folded(func.coalesce(TAB, "")) == v,
    "run": lambda v: folded(func.coalesce(RUN, "")) == v,
    "seed": lambda v: SEED.between(*cast("tuple[int, int]", v)),
    "date": _created_in,
    "size": _size,
    "w": _measures(lambda: WIDTH),
    "h": _measures(lambda: HEIGHT),
    "bytes": _weighs,
    "id": lambda v: col(E.id) == v,
}


# ---- the order, and where a page starts ------------------------------------------------------

# Each sort's columns, the last of which no two rows share; ``True`` is downwards.
_ORDERS: dict[str, tuple[tuple[str, bool], ...]] = {
    "newest": (("created", True), ("position", True)),
    "oldest": (("created", False), ("position", False)),
    "starred": (("starred", True), ("created", True), ("position", True)),
    "kept": (("position", False),),
}


def order_of(sort: str) -> list[ColumnElement[object]]:
    """How ``sort`` puts the rows; a date ties on the order kept."""
    columns = [(col(getattr(E, name)), is_down) for name, is_down in _ORDERS[sort]]
    return [held.desc() if is_down else held.asc() for held, is_down in columns]


def _ordered_by(name: str) -> ColumnElement[int]:
    """The column ``name`` to compare with what a cursor holds; a yes or no is 1 or 0."""
    held = cast("ColumnElement[int]", col(getattr(E, name)))
    return type_coerce(held, Integer) if name == "starred" else held


def _past(name: str, is_down: bool, value: object) -> Condition:
    """The rows whose ``name`` comes after ``value``; none (NULL) is the least there is."""
    held = _ordered_by(name)
    if value is None:
        return false() if is_down else held.is_not(None)
    return or_(held < value, held.is_(None)) if is_down else held > value


def _after(sort: str, held: Sequence[object]) -> Condition:
    """The rows after the one whose sort columns are ``held``."""
    said: list[Condition] = []
    same: list[Condition] = []
    for (name, is_down), value in zip(_ORDERS[sort], held, strict=True):
        said.append(and_(*same, _past(name, is_down, value)))
        same.append(_ordered_by(name).is_not_distinct_from(value))
    return or_(*said)


def _cursor(sort: str, held: Sequence[object]) -> str:
    packed = json.dumps([sort, *held], separators=(",", ":")).encode()
    return base64.urlsafe_b64encode(packed).decode().rstrip("=")


def _bad_cursor() -> Invalid:
    return Invalid("search.bad_cursor", "that page is not one of this search's; start over")


def _held(cursor: str, sort: str) -> list[object]:
    """What ``cursor`` holds, which must be a page of the same ``sort``."""
    try:
        said = json.loads(base64.urlsafe_b64decode(cursor + "=" * (-len(cursor) % 4)))
    except (binascii.Error, ValueError):
        raise _bad_cursor() from None
    size = 1 if sort == "best" else len(_ORDERS[sort])
    if not isinstance(said, list) or len(said) != size + 1 or said[0] != sort:
        raise _bad_cursor()
    if not all(one is None or isinstance(one, str | int) for one in said):
        raise _bad_cursor()
    if not isinstance(said[-1], int) or said[-1] < 0:
        raise _bad_cursor()
    return [int(one) if isinstance(one, bool) else one for one in said[1:]]


# ---- the counts ------------------------------------------------------------------------------

# The groups counted from a row's own columns, the key each counts and the column. A group whose
# key widens when it is said twice is counted with its own terms left out: what choosing another
# of its values would find.
_COLUMNS: dict[str, tuple[str, ColumnElement[str]]] = {
    "states": ("state", cast("ColumnElement[str]", col(E.state))),
    "kinds": ("kind", KIND),
    "projects": ("project", cast("ColumnElement[str]", col(E.project))),
    "tabs": ("tab", TAB),
    "runs": ("run", RUN),
    "pipelines": ("pipeline", WORKFLOW),
}
_MARKS: dict[str, Condition] = {"starred": col(E.starred).is_(True), "imported": IMPORTED}
GROUPS = (*_COLUMNS, "characters", "tags", "marks")
# The groups of a few known values, said in their own order and never cut.
_KNOWN = {"states": library_query.STATES, "kinds": library_query.KINDS}


def _day_said(run: str) -> str:
    """The day and time a run's folder is named by, in the ways one may be typed."""
    match = _RUN_DAY.match(run)
    if match is None:
        return ""
    try:
        at = datetime.strptime("".join(match.groups()), "%Y%m%d%H%M")
    except ValueError:
        return ""
    return (
        f" {at:%Y-%m-%d} {at:%b} {at.day}, {at:%I:%M %p}"
        f" {at.day} {at:%b} {at.day}. {at.month}. {at:%H:%M}"
    ).casefold()


def _group(items: list[Counted], top: int, find: str) -> Group:
    """``items`` that hold ``find``, the first ``top`` of them, and how many more there are."""
    fit = [one for one in items if find in one["value"].casefold()] if find else items
    return {"items": fit[:top], "more": max(0, len(fit) - top)}


class LibrarySearch:
    """The searches of one session's catalog. ``held`` answers the terms of ``OUTSIDE``; one it
    does not answer finds nothing. ``characters`` answers their group."""

    def __init__(
        self,
        repo: LibraryRepository,
        held: Held | None = None,
        characters: Mapping[str, Collection[str]] | None = None,
    ) -> None:
        self._repo = repo
        self._held = held or {}
        # Every character's assets by its name, for counting them.
        self._characters = characters or {}
        # Every game's name there is, read once a search asks for a word.
        self._names: list[str] | None = None

    @property
    def _session(self) -> Session:
        return self._repo.session

    # ---- what fits -------------------------------------------------------------------------

    def conditions(self, q: Query, states: States = (KEPT,)) -> list[Condition]:
        """What a row must be to fit ``q``; every one must hold. ``states`` are the review states
        kept when ``q`` names none."""
        if q.is_unreadable:
            return [false()]
        found = [self._condition(term) for term in q.terms]
        if states is not None and not q.of("state"):
            found.append(col(E.state).in_(states))
        return found

    def _condition(self, term: Term) -> Condition:
        asked = or_(*(self._asks(term.key, value) for value in term.values))
        # A row that says nothing of it (NULL) is not it, either way it is asked.
        return not_(func.coalesce(asked, literal(False))) if term.negated else asked

    def _asks(self, key: str, value: Value) -> Condition:
        if key == "":
            return self._word(str(value))
        if key not in OUTSIDE:
            return _ASKS[key](value)
        if key == "used" and value == "none":
            uses = [self._held.get(("used", use), ()) for use in library_query.USES]
            return not_(_among({one for ids in uses for one in ids}))
        if isinstance(value, bool):
            found = _among(self._held.get((key, True), ()))
            return found if value else not_(found)
        return _among(self._held.get((key, value), ()))

    def _word(self, word: str) -> Condition:
        """The rows holding ``word``. It is looked for in the name of the game an entry came from
        too, but not in the names the catalog's own game goes by: nearly everything here has one,
        so the word would keep it all."""
        named = self._games_named(word)
        return or_(_in_words(word), PROJECT.in_(named)) if named else _in_words(word)

    def _games_named(self, word: str) -> list[str]:
        """The other games (as ``PROJECT`` keys them) whose name holds ``word``."""
        if self._names is None:
            self._names = [name for name in self._session.exec(select(PROJECT).distinct()) if name]
        return [n for n in self._names if word in n.casefold() and not self._is_own(n)]

    def _is_own(self, name: str) -> bool:
        """Whether ``name`` is one the catalog's own game goes by: an entry made here says it."""
        root = self._repo.root
        if root is None:
            return False
        made_in = func.coalesce(PROJECT_PATH, MADE_IN).in_(self._repo.games.forms(str(root)))
        found = select(E.id).where(PROJECT.in_([name]), made_in).limit(1)
        return self._session.exec(found).first() is not None

    # ---- a page ----------------------------------------------------------------------------

    def count(self, q: Query, states: States = (KEPT,)) -> int:
        fits = select(func.count()).select_from(E).where(*self.conditions(q, states))
        return self._session.exec(fits).one()

    def page(
        self,
        q: Query,
        *,
        sort: Sort = "newest",
        limit: int | None = None,
        after: str | None = None,
        states: States = (KEPT,),
    ) -> Page:
        """The entries that fit ``q`` in ``sort`` order, ``limit`` of them from where ``after``
        (another page's ``next``) says."""
        fits = self.conditions(q, states)
        found = [term.values[0] for term in q.of("") if not term.negated]
        scored = [str(word) for word in found if is_indexed(str(word))]
        rows, more = (
            self._best(fits, scored, limit, after)
            if sort == "best" and scored
            else self._sorted(fits, "newest" if sort == "best" else sort, limit, after)
        )
        total = self._session.exec(select(func.count()).select_from(E).where(*fits)).one()
        return {"entries": self._repo.as_dicts(rows), "total": total, "next": more}

    def _sorted(
        self, fits: list[Condition], sort: str, limit: int | None, after: str | None
    ) -> tuple[Sequence[LibraryEntry], str | None]:
        rest = [_after(sort, _held(after, sort))] if after else []
        found = select(E).where(*fits, *rest).order_by(*order_of(sort))
        if limit is None:
            return self._session.exec(found).all(), None
        rows = self._session.exec(found.limit(limit + 1)).all()
        if len(rows) <= limit:
            return rows, None
        last = rows[limit - 1]
        return rows[:limit], _cursor(sort, [getattr(last, name) for name, _ in _ORDERS[sort]])

    def _best(
        self, fits: list[Condition], asked: list[str], limit: int | None, after: str | None
    ) -> tuple[Sequence[LibraryEntry], str | None]:
        """The best fit first: a word in the name before one in a tag, that before the prompt."""
        score = func.bm25(literal_column(words.TABLE), *WEIGHTS).label("score")
        scores = (
            select(_ROWID.label("place"), score)
            .where(_matching(" OR ".join(_phrase(word) for word in asked)))
            .subquery()
        )
        start = cast("int", _held(after, "best")[0]) if after else 0
        found = (
            select(E)
            .outerjoin(scores, scores.c.place == col(E.position))
            .where(*fits)
            .order_by(
                func.coalesce(scores.c.score, 0), col(E.created).desc(), col(E.position).desc()
            )
            .offset(start)
            .limit(-1 if limit is None else limit + 1)
        )
        rows = self._session.exec(found).all()
        if limit is None or len(rows) <= limit:
            return rows, None
        return rows[:limit], _cursor("best", [start + limit])

    # ---- the counts ------------------------------------------------------------------------

    def counts(
        self,
        q: Query,
        groups: Iterable[str] = GROUPS,
        *,
        top: int = 50,
        find: str = "",
        states: States = (KEPT,),
    ) -> Counts:
        """How many fit ``q``, and of each of ``groups`` how many carry each value: the ``top``
        first, of those that hold ``find`` (a run by its day or a prompt too). A group is counted
        with its own key's terms left out of the search; tags and marks, which narrow further when another is chosen, within it."""
        asked = list(dict.fromkeys(groups))
        find = " ".join(find.split()).casefold()
        out: dict[str, Group] = {}
        for search, names in self._shared(q, [g for g in asked if g in _COLUMNS]):
            tallied = self._tally(self.conditions(search, states), names)
            for name, items in tallied.items():
                if name == "runs":
                    out[name] = _group(self._runs_said(items, find), top, "")
                    continue
                limit = len(items) if name in _KNOWN else top
                out[name] = _group(items, limit, "" if name in _KNOWN else find)
        fits = self.conditions(q, states)
        if "characters" in asked:
            out["characters"] = _group(self._drawn(q, states), top, find)
        if "tags" in asked:
            tags = TagRepository(self._session).tag_counts("library", fits, on=LibraryEntry)
            out["tags"] = _group([{"value": name, "count": n} for name, n in tags], top, find)
        if "marks" in asked:
            out["marks"] = {"items": self._marks(q, states), "more": 0}
        return {"count": self.count(q, states), "groups": {name: out[name] for name in asked}}

    @staticmethod
    def _shared(q: Query, groups: list[str]) -> list[tuple[Query, list[str]]]:
        """``groups`` by the search each is counted in, so those that share one are read at once:
        most have no term of their own in it."""
        plain = [name for name in groups if not q.of(_COLUMNS[name][0])]
        own = [name for name in groups if name not in plain]
        shared = [(q, plain)] if plain else []
        return shared + [(q.without(_COLUMNS[name][0]), [name]) for name in own]

    def _tally(self, fits: list[Condition], groups: list[str]) -> dict[str, list[Counted]]:
        """Each group's values, counted in one reading of the rows."""
        columns = [_COLUMNS[name][1] for name in groups]
        if "runs" in groups:
            columns += [func.substr(E.prompt, 1, PROMPT_SAID), col(E.created), TAB]
        rows = self._session.execute(select(*columns).where(*fits)).all()  # pyright: ignore[reportCallIssue, reportArgumentType] -- select's overloads name each column apart
        tallied: dict[str, list[Counted]] = {}
        for at, name in enumerate(groups):
            if name == "runs":
                tallied[name] = _runs((row[at], *row[-3:]) for row in rows)
                continue
            counted = Counter(str(row[at]) for row in rows if row[at] not in (None, ""))
            known = _KNOWN.get(name)
            values = known or sorted(counted, key=lambda value: (-counted[value], value))
            tallied[name] = [{"value": value, "count": counted[value]} for value in values]
        return tallied

    def _runs_said(self, runs: list[Counted], find: str) -> list[Counted]:
        """``runs`` whose name, day or one of whose prompts holds ``find``."""
        if not find:
            return runs
        holds = folded(E.prompt).contains(find, autoescape=True)
        said = set(self._session.exec(select(RUN).where(holds).distinct()).all())
        return [
            run
            for run in runs
            if run["value"] in said or find in run["value"].casefold() + _day_said(run["value"])
        ]

    def _drawn(self, q: Query, states: States) -> list[Counted]:
        """The characters, by how many of the assets are of them."""
        if not self._characters:
            return []
        fits = self.conditions(q.without("character"), states)
        ids = set(self._session.exec(select(E.id).where(*fits)).all())
        counted = {name: len(ids.intersection(of)) for name, of in self._characters.items()}
        order = sorted(counted, key=lambda name: (-counted[name], name))
        return [{"value": name, "count": counted[name]} for name in order if counted[name]]

    def _marks(self, q: Query, states: States) -> list[Counted]:
        marks: dict[str, Condition] = {
            **_MARKS,
            "missing": _among(self._held.get(("missing", True), ())),
        }
        return [
            {
                "value": name,
                "count": self._session.exec(
                    select(func.count())
                    .select_from(E)
                    .where(*self.conditions(q.without(name), states), is_so)
                ).one(),
            }
            for name, is_so in marks.items()
        ]

    # ---- what the facts outside the catalog are asked of -----------------------------------

    def files(self, q: Query, states: States = None) -> list[tuple[str, str]]:
        """``(id, file)`` of every entry that fits ``q``, for what only the disk can answer."""
        found = self._session.exec(select(E.id, E.file).where(*self.conditions(q, states))).all()
        return [(entry_id, self._repo.path_of(file)) for entry_id, file in found]

    def unmeasured(self, q: Query, states: States = None) -> list[tuple[str, str]]:
        """``(id, file)`` of the pictures fitting ``q`` whose background was never measured."""
        stills = [KIND == "still", col(E.busy).is_(None)]
        found = select(E.id, E.file).where(*self.conditions(q, states), *stills)
        return [(i, self._repo.path_of(file)) for i, file in self._session.exec(found).all()]

    def lyrics(self) -> list[tuple[str, str]]:
        """``(id, lyrics)`` of every entry that was made with some."""
        said = _at("$.lyrics")
        found = self._session.exec(select(E.id, said).where(said.is_not(None))).all()
        return [(entry_id, str(lyrics)) for entry_id, lyrics in found]


def _runs(rows: Iterable[tuple[str | None, ...]]) -> list[Counted]:
    """The runs of ``(run, prompt, created, tab)`` rows, the newest first, each with the prompt
    and the tab of its newest."""
    runs: dict[str, Counted] = {}
    for run, prompt, created, tab in rows:
        if not run:
            continue
        said: Counted = {"value": run, "count": 0, "tab": tab, "newest": created}
        held = runs.setdefault(run, {**said, "prompt": prompt or ""})
        held["count"] += 1
        if (created or "") > (held.get("newest") or ""):
            held.update({"newest": created, "tab": tab, "prompt": prompt or ""})
    for held in runs.values():
        held["prompt"] = " ".join(held.get("prompt", "").split())
    return sorted(runs.values(), key=lambda run: run.get("newest") or "", reverse=True)
