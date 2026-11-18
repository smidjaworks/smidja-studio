"""The game's one vocabulary of tags, and the one writer of what carries them.

A tag is a row of ``tags`` (revision 0029). What carries one points at it from a join table of
its own kind: an asset (``library_tags``), a saved prompt (``prompt_tags``), and the catalog's
characters, backgrounds and assets (``character_tags``, ``background_tags``, ``asset_tags``).
The auto-tag rules (``tag_rules``), the old spellings (``tag_aliases``) and the look-alikes that
are not the same (``tag_pairs``) point at it too, and every one of them goes with it. A render's
tags are its assets row's (``library_tags``, ``GenerateStage.retag``): ``images.json`` carries none.

``TagRepository`` is the only code that reads or writes a join table: ``resolve`` turns what was
typed into rows (``marks.clean_tags``, then the game's old spellings, then a row for a new tag),
so no caller can forget the aliases. Rename is one row, merge points the links at the kept tag,
remove deletes the row and the cascades do the rest. A tag nothing points at any more goes
unless it was made by hand (``prune``).

Same contract as the other repositories: one class over one ``Session``; the caller owns the
transaction.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from typing import Literal

import sqlalchemy as sa
from sqlalchemy import delete, func
from sqlalchemy.orm import aliased
from sqlmodel import Session, SQLModel, col, select

from sprite_workbench.web.errors import Invalid

from ...marks import MAX_TAGS, clean_tags
from ..db import (
    AssetTag,
    BackgroundTag,
    CharacterTag,
    LibraryTag,
    PromptTag,
    Tag,
    TagAlias,
    TagPair,
    TagRule,
)
from ..tag_words import pair

OwnerKind = Literal["library", "prompt", "character", "background", "asset"]
# Where a link came from: typed by a person, put by an auto-tag rule, or written by the app.
Source = Literal["hand", "rule", "app"]


@dataclass(frozen=True)
class Owner:
    """What carries tags: its kind (which join table) and its id."""

    kind: OwnerKind
    id: str


# Each kind of owner: its join table and the column naming the owner.
LINKS: dict[OwnerKind, tuple[type[SQLModel], str]] = {
    "library": (LibraryTag, "entry_id"),
    "prompt": (PromptTag, "prompt_id"),
    "character": (CharacterTag, "character_id"),
    "background": (BackgroundTag, "background_id"),
    "asset": (AssetTag, "asset_id"),
}
CATALOG_KINDS: tuple[OwnerKind, ...] = ("character", "background", "asset")
# The stores of the catalog file, as the tags tab names its columns, and the kinds each counts.
STORES: tuple[str, ...] = ("catalog", "assets", "prompts")
STORE_KINDS: dict[str, tuple[OwnerKind, ...]] = {
    "catalog": CATALOG_KINDS,
    "assets": ("library",),
    "prompts": ("prompt",),
}
# The words the app writes on what it makes (an edit, a rotation, moves, a recolour, a variant,
# a look's ``look-*``): an ``app`` tag when a writer does not say.
APP_WORDS = frozenset({"edited", "variant", "variation", "rotate", "moves", "recolour"})
# Everything that points at a tag, as ``(table, column)``: ``prune`` keeps a tag one of them names.
# A rule or a pair would go with its tag (the cascade), and an old spelling would be forgotten and
# typed back in as a tag of its own, so a tag only they name stays (no item counts it).
_USERS = (
    *((str(model.__tablename__), "tag_id") for model, _ in LINKS.values()),
    ("tag_rules", "tag_id"),
    ("tag_aliases", "tag_id"),
    ("tag_pairs", "a_id"),
    ("tag_pairs", "b_id"),
)
_UNUSED = " AND ".join(f"NOT EXISTS (SELECT 1 FROM {t} WHERE {t}.{c} = tags.id)" for t, c in _USERS)
_PRUNE_ALL = sa.text(f"DELETE FROM tags WHERE made = 0 AND {_UNUSED}")
_PRUNE_SOME = sa.text(f"DELETE FROM tags WHERE made = 0 AND id IN :ids AND {_UNUSED}").bindparams(
    sa.bindparam("ids", expanding=True)
)


def word_source(name: str) -> Source:
    """``app`` for a word the app writes, else ``hand``."""
    return "app" if name in APP_WORDS or name.startswith("look-") else "hand"


@dataclass(frozen=True)
class TagWrite:
    """What a write left on an owner: its tags in order, those it added, and those that did not
    fit under ``MAX_TAGS`` (reported, never cut silently)."""

    tags: list[str]
    added: list[str] = field(default_factory=list)
    cut: list[str] = field(default_factory=list)


def _table(kind: OwnerKind) -> tuple[sa.Table, sa.Column[str], sa.Column[str]]:
    model, owner = LINKS[kind]
    table = SQLModel.metadata.tables[str(model.__tablename__)]
    return table, table.c[owner], table.c["tag_id"]


def aliases_of(session: Session | None) -> dict[str, str]:
    """``{old spelling: the tag kept}``; none while the game has no catalog file."""
    if session is None:
        return {}
    rows = session.exec(
        select(TagAlias.alias, Tag.name)
        .select_from(TagAlias)
        .join(Tag, col(Tag.id) == col(TagAlias.tag_id))
    ).all()
    return dict(rows)


def _fit(items: list[tuple[str, str, str]]) -> tuple[list[int], list[int]]:
    """Which of ``(id, name, source)`` fit under ``MAX_TAGS`` and which are cut, by place: the
    ``hand`` tags first, then the rest in order, so the app never pushes out what was typed."""
    if len(items) <= MAX_TAGS:
        return list(range(len(items))), []
    order = [n for n, item in enumerate(items) if item[2] == "hand"]
    order += [n for n, item in enumerate(items) if item[2] != "hand"]
    return sorted(order[:MAX_TAGS]), sorted(order[MAX_TAGS:])


class TagRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    # ---- names and rows ----------------------------------------------------------------

    def ids_of(self, names: Iterable[str]) -> dict[str, str]:
        """``{name: id}`` of the tags there are among ``names``."""
        wanted = list(dict.fromkeys(names))
        if not wanted:
            return {}
        rows = self.session.exec(select(Tag.name, Tag.id).where(col(Tag.name).in_(wanted))).all()
        return dict(rows)

    def _rows_for(self, names: list[str]) -> list[tuple[str, str]]:
        """``(id, name)`` of each of ``names`` (clean already), a row made for a new one."""
        held = self.ids_of(names)
        for name in names:
            if name not in held:
                tag = Tag(name=name)
                self.session.add(tag)
                held[name] = tag.id
        self.session.flush()
        return [(held[name], name) for name in names]

    def clean(self, names: Iterable[str] | None, *, strict: bool = True) -> list[str]:
        """``names`` as ``marks.clean_tags`` keeps them, an old spelling read as the tag kept for
        it. ``strict`` refuses a tag too long or too many; otherwise a long one is cut, and the
        list is not: the writer decides what fits."""
        aliases = self.aliases()
        if strict:
            return clean_tags(names, aliases=aliases)
        seen: list[str] = []
        for name in names or ():
            for tag in clean_tags([name], strict=False, aliases=aliases):
                if tag not in seen:
                    seen.append(tag)
        return seen

    def resolve(self, names: Iterable[str] | None, *, strict: bool = True) -> list[str]:
        """The ids of ``names``: cleaned, an old spelling read as the tag kept for it, a row made
        for a tag the game does not have yet (see ``clean``)."""
        return [tag_id for tag_id, _ in self._rows_for(self.clean(names, strict=strict))]

    # ---- reading -----------------------------------------------------------------------

    def _links(self, owner: Owner) -> list[tuple[str, str, str]]:
        """``(tag id, name, source)`` of what ``owner`` carries, in order."""
        table, owner_col, tag_col = _table(owner.kind)
        rows = self.session.exec(
            select(tag_col, Tag.name, table.c["source"])
            .select_from(table)
            .join(Tag, col(Tag.id) == tag_col)
            .where(owner_col == owner.id)
            .order_by(table.c["ordinal"])
        ).all()
        return [(str(i), str(n), str(s)) for i, n, s in rows]

    def tags_of(self, kind: OwnerKind, ids: Iterable[str] | None = None) -> dict[str, list[str]]:
        """``{owner id: [names in their order]}`` for ``ids`` (every owner of ``kind`` with
        ``None``); an owner with no tags is left out."""
        table, owner_col, tag_col = _table(kind)
        query = (
            select(owner_col, Tag.name)
            .select_from(table)
            .join(Tag, col(Tag.id) == tag_col)
            .order_by(owner_col, table.c["ordinal"])
        )
        if ids is not None:
            wanted = list(ids)
            if not wanted:
                return {}
            query = query.where(owner_col.in_(wanted))
        found: dict[str, list[str]] = {}
        for owner_id, name in self.session.exec(query).all():
            found.setdefault(str(owner_id), []).append(str(name))
        return found

    def counts(self) -> dict[str, Counter[str]]:
        """How many items of each store carry each tag."""
        found: dict[str, Counter[str]] = {}
        for store, kinds in STORE_KINDS.items():
            total: Counter[str] = Counter()
            for kind in kinds:
                table, _, tag_col = _table(kind)
                rows = self.session.exec(
                    select(Tag.name, func.count())
                    .select_from(table)
                    .join(Tag, col(Tag.id) == tag_col)
                    .group_by(col(Tag.name))
                ).all()
                total.update(dict(rows))
            found[store] = total
        return found

    def made(self) -> list[str]:
        """The tags made by hand, by name."""
        return sorted(self.session.exec(select(Tag.name).where(col(Tag.made).is_(True))).all())

    def aliases(self) -> dict[str, str]:
        return aliases_of(self.session)

    def apart(self) -> list[tuple[str, str]]:
        """The pairs marked as not the same, by name."""
        a, b = aliased(Tag), aliased(Tag)
        rows = self.session.exec(
            select(a.name, b.name)
            .select_from(TagPair)
            .join(a, col(a.id) == col(TagPair.a_id))
            .join(b, col(b.id) == col(TagPair.b_id))
        ).all()
        return [pair(x, y) for x, y in rows]

    def rules_with(self, tag: str) -> int:
        return len(
            self.session.exec(
                select(TagRule.id)
                .select_from(TagRule)
                .join(Tag, col(Tag.id) == col(TagRule.tag_id))
                .where(col(Tag.name) == tag)
            ).all()
        )

    # ---- what an owner carries ---------------------------------------------------------

    def _insert(self, owner: Owner, links: list[tuple[str, str]], start: int = 0) -> None:
        """``(tag id, source)`` on ``owner``, in order from ordinal ``start``."""
        if not links:
            return
        table, owner_col, _ = _table(owner.kind)
        self.session.exec(
            sa.insert(table).values(
                [
                    {owner_col.name: owner.id, "tag_id": i, "ordinal": start + n, "source": s}
                    for n, (i, s) in enumerate(links)
                ]
            )
        )

    def set_tags(
        self,
        owner: Owner,
        names: Iterable[str] | None,
        source: Source | None = "hand",
        *,
        strict: bool = True,
    ) -> TagWrite:
        """``owner`` carries ``names`` and nothing else, in that order. A tag it carried already
        keeps where it came from; a new one is ``source`` (``None``: by the word, ``word_source``).
        ``strict`` refuses a list too long; otherwise the ``hand`` tags are kept first and the
        cut is reported."""
        before = {i: s for i, _, s in self._links(owner)}
        rows = self._rows_for(self.clean(names, strict=strict))
        items = [(i, n, before.get(i) or source or word_source(n)) for i, n in rows]
        kept, cut = _fit(items)
        table, owner_col, _ = _table(owner.kind)
        self.session.exec(delete(table).where(owner_col == owner.id))
        self._insert(owner, [(items[k][0], items[k][2]) for k in kept])
        self.prune([*before, *(items[c][0] for c in cut)])
        return TagWrite(
            tags=[items[k][1] for k in kept],
            added=[items[k][1] for k in kept if items[k][0] not in before],
            cut=[items[c][1] for c in cut],
        )

    def add_tags(
        self,
        owner: Owner,
        names: Iterable[str] | None,
        source: Source | None = "hand",
        *,
        strict: bool = True,
    ) -> TagWrite:
        """Put ``names`` on ``owner`` after what it carries. Nothing it carries is ever pushed
        out: past ``MAX_TAGS`` a ``hand`` add is refused when ``strict``, and anything else is
        cut and the cut reported."""
        listed = list(names or ())
        if strict:
            self.clean(listed)  # a tag too long, or too many at once, is refused as typed
        held = self._links(owner)
        have = {i for i, _, _ in held}
        rows = [r for r in self._rows_for(self.clean(listed, strict=False)) if r[0] not in have]
        room = max(0, MAX_TAGS - len(held))
        if strict and source == "hand" and len(rows) > room:
            raise Invalid("tag.too_many", "an image can have at most {max} tags", max=MAX_TAGS)
        added, cut = rows[:room], rows[room:]
        if added:
            table, owner_col, _ = _table(owner.kind)
            last = self.session.exec(
                select(func.max(table.c["ordinal"])).where(owner_col == owner.id)
            ).one()
            start = 0 if last is None else int(last) + 1
            self._insert(owner, [(i, source or word_source(n)) for i, n in added], start)
        self.prune([i for i, _ in cut])
        return TagWrite(
            tags=[n for _, n, _ in held] + [n for _, n in added],
            added=[n for _, n in added],
            cut=[n for _, n in cut],
        )

    def remove_tags(self, owner: Owner, names: Iterable[str] | None) -> list[str]:
        """Take ``names`` (as typed, or as the tag an old spelling is kept as) off ``owner``;
        the names taken off."""
        listed = list(names or ())
        gone = {*clean_tags(listed, strict=False), *self.clean(listed, strict=False)}
        held = [(i, n) for i, n, _ in self._links(owner) if n in gone]
        if held:
            table, owner_col, tag_col = _table(owner.kind)
            self.session.exec(
                delete(table).where(owner_col == owner.id, tag_col.in_([i for i, _ in held]))
            )
            self.prune([i for i, _ in held])
        return [n for _, n in held]

    # ---- the vocabulary ----------------------------------------------------------------

    def prune(self, ids: Iterable[str] | None = None) -> int:
        """Delete the tags (of ``ids``; every one with ``None``) nothing points at that were not
        made by hand. How many went."""
        self.session.flush()
        connection = self.session.connection()
        if ids is None:
            result = connection.execute(_PRUNE_ALL)
        else:
            wanted = list(dict.fromkeys(ids))
            if not wanted:
                return 0
            result = connection.execute(_PRUNE_SOME, {"ids": wanted})
        return result.rowcount

    def make(self, tag: str) -> None:
        """``tag`` is the game's though nothing carries it (*new tag…*)."""
        ((tag_id, _),) = self._rows_for(clean_tags([tag]))
        self.session.exec(sa.update(Tag).where(col(Tag.id) == tag_id).values(made=True))
        self.session.flush()

    def keep_apart(self, tags: list[str]) -> None:
        """Every two of ``tags`` are not the same."""
        ids = [i for i, _ in self._rows_for(clean_tags(tags, strict=False))]
        for n, a in enumerate(ids):
            for b in ids[n + 1 :]:
                first, second = (a, b) if a < b else (b, a)
                if a != b and self.session.get(TagPair, (first, second)) is None:
                    self.session.add(TagPair(a_id=first, b_id=second))
        self.session.flush()

    def _carried(self, tag_id: str) -> dict[str, int]:
        """How many items of each store carry the tag ``tag_id``."""
        found: dict[str, int] = dict.fromkeys(STORES, 0)
        for store, kinds in STORE_KINDS.items():
            for kind in kinds:
                table, _, tag_col = _table(kind)
                found[store] += self.session.exec(
                    select(func.count()).select_from(table).where(tag_col == tag_id)
                ).one()
        return found

    def _merge(self, old: str, new: str) -> None:
        """Everything that points at ``old`` points at ``new``, then ``old`` goes. An item that
        carries both keeps ``new`` once, where it had it."""
        self.session.flush()
        connection = self.session.connection()
        bound = {"old": old, "new": new}
        for model, owner in LINKS.values():
            name = model.__tablename__
            connection.execute(
                sa.text(
                    f"INSERT OR IGNORE INTO {name} ({owner}, tag_id, ordinal, source)"
                    f" SELECT {owner}, :new, ordinal, source FROM {name} WHERE tag_id = :old"
                ),
                bound,
            )
        for statement in (
            "UPDATE tag_rules SET tag_id = :new WHERE tag_id = :old",
            "UPDATE tag_aliases SET tag_id = :new WHERE tag_id = :old",
            "UPDATE tags SET made = 1 WHERE id = :new AND (SELECT made FROM tags WHERE id = :old)",
            "INSERT OR IGNORE INTO tag_pairs (a_id, b_id)"
            " SELECT min(:new, b_id), max(:new, b_id) FROM tag_pairs WHERE a_id = :old"
            " AND b_id != :new",
            "INSERT OR IGNORE INTO tag_pairs (a_id, b_id)"
            " SELECT min(:new, a_id), max(:new, a_id) FROM tag_pairs WHERE b_id = :old"
            " AND a_id != :new",
            "DELETE FROM tags WHERE id = :old",
        ):
            connection.execute(sa.text(statement), bound)

    def rewrite(self, mapping: Mapping[str, str | None]) -> dict[str, int]:
        """Give every item of every store the tag ``mapping`` names for each old one (``None``
        takes it off). Renaming to a name no tag has is one row; to a tag there is, a merge: an
        item that has both keeps it once, and the rules, old spellings, pairs and the made mark
        follow. Taking one off deletes its row, and the cascades take its links, its rules, its
        old spellings and its pairs. How many items of each store changed."""
        changed: dict[str, int] = dict.fromkeys(STORES, 0)
        for old, new in mapping.items():
            ids = self.ids_of([old] if new is None else [old, new])
            old_id = ids.get(old)
            if old_id is None:
                continue
            for store, count in self._carried(old_id).items():
                changed[store] += count
            if new is None:
                self.session.exec(delete(Tag).where(col(Tag.id) == old_id))
            elif new not in ids:
                self.session.exec(sa.update(Tag).where(col(Tag.id) == old_id).values(name=new))
                # A tag is no old spelling of anything.
                self.session.exec(delete(TagAlias).where(col(TagAlias.alias) == new))
            elif ids[new] != old_id:
                self._merge(old_id, ids[new])
        self.session.flush()
        self.session.expire_all()
        return changed

    def alias(self, spelling: str, tag: str) -> None:
        """Remember ``spelling`` as an old one of ``tag``; a tag is never its own alias."""
        if spelling == tag:
            return
        ((tag_id, _),) = self._rows_for([tag])
        held = self.session.get(TagAlias, spelling)
        if held is None:
            self.session.add(TagAlias(alias=spelling, tag_id=tag_id))
        else:
            held.tag_id = tag_id
            self.session.add(held)
        # The tag itself is no longer an alias of anything.
        self.session.exec(delete(TagAlias).where(col(TagAlias.alias) == tag))
        self.session.flush()
