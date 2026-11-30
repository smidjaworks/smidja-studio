"""The one way into the game's tags: everything above the repositories that tags, reads tags or
changes the vocabulary goes through here.

``TagRepository`` (``catalog/repository/tags.py``) is the store: a tag is a row, what carries it
points at it from a join table of its own, and it is the only code that touches one. A repository
that saves an owner with its tags (an asset kept or imported, a prompt saved, a catalog item, a
dump restored) hands them to it in the same write. Everything else is here:

- ``tag`` puts tags on owners, takes them off or replaces them (cleaned, old spellings read as
  the tag kept for them, a full owner never losing what was typed to the app's words), and
  ``tags_of`` reads them. An owner is an ``Owner``: an asset or a render's row (``library``), a
  saved prompt, a catalog character, background or asset.
- ``renders`` finds (or makes) each held render's assets row, where its tags live.
- ``inherit`` gives a picture made from another (an edit, a variant, a rotation, moves) what its
  source carries by hand or by a rule, then the app's words for what was done to it.
- a *by look* group's tags (``looks``, ``set_look``, ``forget_looks``): its own tag, the ones it
  keeps and the ones struck, kept as rows, so renaming a tag needs no ``looks.json`` written.
- the vocabulary the game place's tags tab lists and changes: ``vocabulary``, ``new``,
  ``rename``, ``merge``, ``remove``, ``apart``.
- what was typed or stored, read as tags without a session (``words``, ``typed``, ``one``,
  ``carried``): ``marks.clean_tags`` is called from here and the repository only.

``tests/core/test_tag_boundary.py`` holds it: only the store imports ``Tag`` or a link model, only
here and the store clean tags, and nobody else writes a link.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from itertools import groupby
from pathlib import Path
from typing import TypedDict

from sqlmodel import Session

from sprite_workbench.web.errors import Exists, Invalid, Missing

from .. import gallery
from ..catalog import tag_rules
from ..catalog.repository import LibraryRepository
from ..catalog.repository.tags import (
    LookWords,
    Owner,
    OwnerKind,
    Source,
    TagRepository,
    TagWrite,
)
from ..catalog.tag_words import look_alike_groups
from ..marks import clean_tags
from .catalog_database import for_project

__all__ = [
    "Done",
    "LookWords",
    "Owner",
    "OwnerKind",
    "Source",
    "TagService",
    "TagWrite",
    "Vocabulary",
    "carried",
    "one",
    "reading",
    "typed",
    "vocabulary",
    "words",
    "writing",
]


class TagRow(TypedDict):
    """One tag of the game as the tags tab lists it: how many of each store carry it."""

    tag: str
    aliases: list[str]
    catalog: int
    assets: int
    prompts: int
    renders: int
    made: bool
    total: int


class Vocabulary(TypedDict):
    """Every tag of the game, most used first; the look-alike groups; the old spellings."""

    tags: list[TagRow]
    look_alike: list[dict[str, object]]
    aliases: dict[str, str]


class Done(TypedDict):
    """What a change of the vocabulary did: the tag it ends on, and how many items of each store
    changed."""

    tag: str
    changed: dict[str, int]


# ---- reading words, no session -------------------------------------------------------------


def words(names: Iterable[object] | None, *, most: int | None = None) -> list[str]:
    """``names`` as tags are kept, for what is stored or what a model said: trimmed, lower-cased,
    each once, a long one cut and never refused, at most ``MAX_TAGS`` (and ``most``). Old
    spellings are the game's: a write reads them (``TagService``)."""
    found = clean_tags(names, strict=False)
    return found if most is None else found[:most]


def typed(names: Iterable[object] | None) -> list[str]:
    """``names`` as a person typed them, checked: a tag too long, or too many, is refused."""
    return clean_tags(names)


def one(text: str) -> str | None:
    """One typed tag as it is kept; None when it is blank. Too long is refused."""
    found = clean_tags([text])
    return found[0] if found else None


def carried(source: Iterable[str], *made: str) -> list[str]:
    """What a picture made from another carries: its source's tags, then the app's words for what
    was done to it (``rotate``, ``recolour``), cut at ``MAX_TAGS`` and never refused."""
    return clean_tags([*source, *made], strict=False)


def one_required(text: str) -> str:
    """One tag named in the tags tab or a look's head; a blank one is refused."""
    tag = one(text)
    if tag is None:
        raise Invalid("tags.blank", "a tag cannot be blank")
    return tag


# ---- a game's catalog, opened for its tags ---------------------------------------------------


@contextmanager
def reading(folder: Path) -> Iterator[TagService | None]:
    """The tags of the game in ``folder``, to read; None while it has no catalog file."""
    with for_project(folder).reading() as session:
        yield None if session is None else TagService(session)


@contextmanager
def writing(folder: Path) -> Iterator[TagService]:
    """The tags of the game in ``folder``, to change, as one transaction."""
    with for_project(folder).writing() as session:
        yield TagService(session)


def vocabulary(session: Session | None, folder: Path) -> Vocabulary:
    """``TagService.vocabulary``; an empty one while the game has no catalog file."""
    if session is None:
        return {"tags": [], "look_alike": look_alike_groups({}), "aliases": {}}
    return TagService(session).vocabulary(folder)


def _came(link: tuple[str, Source]) -> Source:
    """Where a carried tag came from."""
    return link[1]


class TagService:
    """Tags over one ``Session``; the caller owns the transaction."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self._repo = TagRepository(session)

    @property
    def session(self) -> Session:
        """The session it works over (read-only): what else shares its unit of work, a test
        reading the rows it wrote."""
        return self._session

    # ---- owners --------------------------------------------------------------------------

    def tag(
        self,
        owners: Iterable[Owner],
        *,
        set: Iterable[str] | None = None,  # replaces what it carries
        add: Iterable[str] | None = None,
        remove: Iterable[str] | None = None,
        source: Source = "hand",
        strict: bool = True,
    ) -> dict[Owner, TagWrite]:
        """Tag each of ``owners``: replace its tags with ``set``, then take ``remove`` off, then
        put ``add`` on after what it has (so a tag taken off makes room first). ``strict``
        refuses a tag too long or too many for any owner, and the caller's transaction then
        changes nothing; otherwise what does not fit is cut and reported, never a typed tag for
        the app's. ``{owner: what it carries now, what was added and what was cut}``."""
        replace = None if set is None else list(set)
        adding, removing = list(add or ()), list(remove or ())
        done: dict[Owner, TagWrite] = {}
        for owner in dict.fromkeys(owners):
            added: list[str] = []
            cut: list[str] = []
            if replace is not None:
                write = self._repo.set_tags(owner, replace, source, strict=strict)
                added, cut = write.added, write.cut
            if removing:
                self._repo.remove_tags(owner, removing)
            if adding:
                write = self._repo.add_tags(owner, adding, source, strict=strict)
                added, cut = [*added, *write.added], [*cut, *write.cut]
            now = self._repo.tags_of(owner.kind, [owner.id]).get(owner.id, [])
            done[owner] = TagWrite(tags=now, added=added, cut=cut)
        return done

    def tags_of(self, owners: Iterable[Owner]) -> dict[Owner, list[str]]:
        """``{owner: its tags in order}``; an owner with none is left out. The read API: what
        sits above the repositories asks an owner's tags here, never of ``TagRepository``."""
        by_kind: dict[OwnerKind, list[str]] = {}
        for owner in owners:
            by_kind.setdefault(owner.kind, []).append(owner.id)
        found: dict[Owner, list[str]] = {}
        for kind, ids in by_kind.items():
            for owner_id, names in self._repo.tags_of(kind, ids).items():
                found[Owner(kind, owner_id)] = names
        return found

    def carrying(
        self, names: Iterable[str], kinds: Iterable[OwnerKind], *, every: bool = True
    ) -> dict[Owner, list[str]]:
        """``{owner: its tags}`` of the owners of ``kinds`` that carry every one of ``names``
        (any one, ``every=False``); an old spelling is read as the tag kept for it."""
        wanted = set(self._repo.clean(names, strict=False))
        if not wanted:
            return {}
        found: dict[Owner, list[str]] = {}
        for kind in dict.fromkeys(kinds):
            for owner_id, tags in self._repo.tags_of(kind).items():
                if wanted.issubset(tags) if every else wanted.intersection(tags):
                    found[Owner(kind, owner_id)] = tags
        return found

    # ---- the catalog's auto-tag rules ----------------------------------------------------

    def apply_rules(
        self, rows: Iterable[Mapping[str, object]], rules: Sequence[Mapping[str, object]]
    ) -> dict[str, TagWrite]:
        """The auto-tag ``rules``' tags on each library row of ``rows`` they match and it does not
        carry yet, as the rules' (never pushing out what was typed: what does not fit is cut).
        ``{row id: what it carries now}`` for each row a rule matched."""
        held = [dict(rule) for rule in rules]
        done: dict[str, TagWrite] = {}
        for row in rows:
            added = tag_rules.tags_for(dict(row), held)
            if added:
                owner = Owner("library", str(row["id"]))
                done[owner.id] = self.tag([owner], add=added, source="rule", strict=False)[owner]
        return done

    # ---- renders: their tags live on their assets rows -----------------------------------

    def renders(
        self,
        images: Sequence[Mapping[str, object]],
        *,
        folder: Path,
        label: str,
        seed: Mapping[str, list[str]] | None = None,
    ) -> dict[str, Owner]:
        """``{render id: its assets row}`` for the held renders ``images`` of the game in
        ``folder``, a row made now for one that has none (``gallery.render_rows_of``). ``seed`` is
        the tags a render carried in ``images.json`` before they lived on its row (or an edit's):
        a row that has no tags takes them, once."""
        rows = gallery.render_rows_of(
            LibraryRepository(self._session), images, folder=folder, label=label, seed=seed
        )
        waiting = {rows[i]: tags for i, tags in (seed or {}).items() if tags and i in rows}
        if waiting:
            have = self._repo.tags_of("library", list(waiting))
            for row_id, tags in waiting.items():
                if not have.get(row_id):
                    self._repo.set_tags(Owner("library", row_id), tags, None, strict=False)
        return {render_id: Owner("library", row_id) for render_id, row_id in rows.items()}

    def render_tags(self, render_ids: Iterable[str], folder: Path) -> dict[str, list[str]]:
        """``{render id: tags}`` of the renders of the game in ``folder`` that have a row and
        carry any, in one query."""
        rows = LibraryRepository(self._session).rows_of_renders(
            list(render_ids), str(Path(folder).resolve())
        )
        have = self._repo.tags_of("library", list(rows.values()))
        return {render_id: have[row_id] for render_id, row_id in rows.items() if row_id in have}

    def row_of(self, render_id: str, folder: Path) -> Owner | None:
        """The assets row of the render ``render_id`` of the game in ``folder``; None when it has
        none (a render no longer held, never filed)."""
        rows = LibraryRepository(self._session).rows_of_renders(
            [render_id], str(Path(folder).resolve())
        )
        return Owner("library", rows[render_id]) if render_id in rows else None

    # ---- a picture made from another ----------------------------------------------------

    def inherit(self, owner: Owner, source: Owner | None, words: Iterable[str]) -> TagWrite:
        """``owner``, a picture made from ``source`` (an edit, a variant, a rotation, moves),
        carries what ``source`` carries by hand or by a rule, each as it came there, and then
        ``words``, the app's for what was done to it. The source's own app words (``edited``, a
        look's) stay behind. Never refused: what does not fit is cut (the app's words before
        anything typed), and a word too long to be a tag (a long character name) is left off
        rather than cut short; both are reported in ``cut``."""
        carried: list[tuple[str, Source]] = [] if source is None else self._repo.sourced(source)
        added: list[str] = []
        cut: list[str] = []
        for came, run in groupby((c for c in carried if c[1] != "app"), key=_came):
            write = self._repo.add_tags(owner, [name for name, _ in run], came, strict=False)
            added, cut = [*added, *write.added], [*cut, *write.cut]
        fitting, too_long = self._short(words)
        write = self._repo.add_tags(owner, fitting, "app", strict=False)
        now = self._repo.tags_of(owner.kind, [owner.id]).get(owner.id, [])
        return TagWrite(tags=now, added=[*added, *write.added], cut=[*cut, *write.cut, *too_long])

    def _short(self, words: Iterable[str]) -> tuple[list[str], list[str]]:
        """``(the words that are tags, the ones too long to be one)``, as given."""
        short: list[str] = []
        long: list[str] = []
        for word in words:
            try:
                self._repo.clean([word])
            except Invalid:
                long.append(word)
            else:
                short.append(word)
        return short, long

    # ---- a look group's tags ------------------------------------------------------------

    def looks(self, ids: Iterable[str]) -> dict[str, LookWords]:
        """``{group id: its own tag, the ones it keeps, the ones struck}``; none for a group with
        no tags."""
        return self._repo.looks_of(ids)

    def set_look(self, look_id: str, look: LookWords) -> LookWords:
        """A look group carries ``look`` and nothing else (``TagRepository.set_look``)."""
        return self._repo.set_look(look_id, look)

    def forget_looks(self, ids: Iterable[str]) -> None:
        """The look groups ``ids`` are gone, and their tags with them."""
        self._repo.forget_looks(ids)

    # ---- the vocabulary -----------------------------------------------------------------

    def _rows_of_renders(self, folder: Path) -> dict[str, list[str]]:
        """``{row id: tags}`` of the rows of the renders of the game in ``folder`` that carry any."""
        here = str(Path(folder).resolve())
        ids = [
            r[0]
            for r in LibraryRepository(self._session).render_rows()
            if r[1] and r[2] in (here, None)
        ]
        return self._repo.tags_of("library", ids)

    def vocabulary(self, folder: Path) -> Vocabulary:
        """Every tag of the game, most used first, with its counts per store and its old
        spellings, and the look-alike groups (``{tag, others}``) not marked as not the same.

        A render's tags live on its assets row, so the renders column counts the rows of this
        game's renders that carry a tag, and a tag's total counts them once, among the assets. A
        look group's tags are no store of their own: they are on its renders."""
        counts = self._repo.counts()
        renders: dict[str, int] = {}
        for tags in self._rows_of_renders(folder).values():
            for tag in tags:
                renders[tag] = renders.get(tag, 0) + 1
        made = self._repo.made()
        aliases = self._repo.aliases()
        names = {*made, *renders, *(tag for store in counts.values() for tag in store)}
        spelled: dict[str, list[str]] = {}
        for alias, tag in sorted(aliases.items()):
            spelled.setdefault(tag, []).append(alias)
        rows: list[TagRow] = []
        for tag in names:
            catalog, assets = counts["catalog"].get(tag, 0), counts["assets"].get(tag, 0)
            prompts = counts["prompts"].get(tag, 0)
            rows.append(
                {
                    "tag": tag,
                    "aliases": spelled.get(tag, []),
                    "catalog": catalog,
                    "assets": assets,
                    "prompts": prompts,
                    "renders": renders.get(tag, 0),
                    "made": tag in made,
                    "total": catalog + prompts + assets,
                }
            )
        rows.sort(key=lambda r: (-r["total"], r["tag"]))
        groups = look_alike_groups({r["tag"]: r["total"] for r in rows}, self._repo.apart())
        return {"tags": rows, "look_alike": groups, "aliases": aliases}

    def _held(self, folder: Path) -> set[str]:
        return {row["tag"] for row in self.vocabulary(folder)["tags"]}

    def _rewrite(self, folder: Path, mapping: Mapping[str, str | None]) -> dict[str, int]:
        """The tags rewritten in every store (a look group's with them: its links are rows); how
        many items of each changed, the renders among the assets counted apart as the tab lists
        them."""
        renders = sum(
            any(tag in mapping for tag in tags) for tags in self._rows_of_renders(folder).values()
        )
        changed = self._repo.rewrite(mapping)
        changed["renders"] = renders
        return changed

    def new(self, folder: Path, text: str) -> Done:
        """A tag of the game before anything carries it (*new tag…*)."""
        tag = one_required(text)
        if tag in self._held(folder):
            raise Exists("tags.exists", "{tag} is a tag of this game already", tag=tag)
        aliases = self._repo.aliases()
        if tag in aliases:
            raise Exists(
                "tags.is_alias",
                "{tag} is written as {kept} in this game",
                tag=tag,
                kept=aliases[tag],
            )
        self._repo.make(tag)
        return {"tag": tag, "changed": {}}

    def rename(self, folder: Path, old: str, to: str) -> Done:
        """``old`` is ``to`` everywhere, and ``old`` an old spelling of it. A name another tag has
        already is refused: that is a merge."""
        old, new = one_required(old), one_required(to)
        held = self._held(folder)
        if old not in held:
            raise Missing("tags.missing", "this game has no tag {tag}", tag=old)
        if new == old:
            raise Invalid("tags.same_name", "{tag} is already called that", tag=old)
        if new in held:
            raise Exists(
                "tags.name_taken", "{tag} is a tag already; merge into it instead", tag=new
            )
        changed = self._rewrite(folder, {old: new})
        self._repo.alias(old, new)
        return {"tag": new, "changed": changed}

    def merge(self, folder: Path, tags: list[str], into: str) -> Done:
        """Each of ``tags`` is ``into`` everywhere, and an old spelling of it."""
        kept = one_required(into)
        gone = [t for t in dict.fromkeys(one_required(t) for t in tags) if t != kept]
        held = self._held(folder)
        for tag in [kept, *gone]:
            if tag not in held:
                raise Missing("tags.missing", "this game has no tag {tag}", tag=tag)
        if not gone:
            raise Invalid("tags.merge_nothing", "choose a tag to merge into {tag}", tag=kept)
        changed = self._rewrite(folder, dict.fromkeys(gone, kept))
        for tag in gone:
            self._repo.alias(tag, kept)
        return {"tag": kept, "changed": changed}

    def remove(self, folder: Path, text: str) -> Done:
        """``text`` off every item of the game; its old spellings and the auto-tag rules that add
        it go."""
        tag = one_required(text)
        if tag not in self._held(folder):
            raise Missing("tags.missing", "this game has no tag {tag}", tag=tag)
        return {"tag": tag, "changed": self._rewrite(folder, {tag: None})}

    def apart(self, folder: Path, tags: list[str]) -> Done:
        """These tags look alike but are not the same: no longer offered for a merge."""
        named = list(dict.fromkeys(one_required(t) for t in tags))
        if len(named) < 2:
            raise Invalid("tags.apart_one", "name at least two tags that are not the same")
        held = self._held(folder)
        for tag in named:
            if tag not in held:
                raise Missing("tags.missing", "this game has no tag {tag}", tag=tag)
        self._repo.keep_apart(named)
        return {"tag": named[0], "changed": {}}
