"""The assets: the open game's renders and kept files in one place, by review state.

A row of the catalog's ``library_entries`` is one asset. ``kept`` rows are the library;
``to_review`` and ``dropped`` rows mirror a render of the game's ``images.json`` (its words,
settings and star, as the render has them), so one paged query finds all of them.

A render is given its row when it is held (``GenerateStage``), and its tags live on that row
alone: ``images.json`` carries none. ``sync`` keeps the rows in step with the renders, whenever
the game's images.json changed since it last looked: a render with no row yet (its hold could
not write one) gets one (``to_review``; a picture imported from disk is kept at once), with the
tags its hold kept waiting, once (``TagService.renders``); a row whose render is no longer held
goes unless it is kept or its file is still there (an asset kept once and sent back or dropped holds the library's copy, which outlives the
render: it stays an asset, so no file is orphaned and no catalog link is left pointing at
nothing), as does the row of one that only left ``images.json``, which holds the newest renders
alone: that row is the render from then on (``features/make/filed_renders.py``), and a row that
mirrors a render takes its star and words again, never its tags.

Keeping is saving: a render's row is copied into the library folder and becomes the library
entry (``SaveFlow.keep_rows``), keeping its id. Dropping keeps the file; *remove for good*
deletes a render as removing it from generate does, and forgets a kept file as the library did.
"""

from __future__ import annotations

import threading
from collections.abc import Callable, Iterable, Iterator, Mapping
from contextlib import contextmanager
from pathlib import Path
from typing import TypedDict

from sprite_workbench.web.errors import Invalid, sub_error
from workbench_events import Kept

from ... import gallery, game_keys
from ...catalog import library_query
from ...catalog.library_query import Query
from ...catalog.repository import LibraryRepository, library_uses
from ...catalog.repository.library_search import (
    GROUPS,
    Counts,
    Found,
    LibrarySearch,
    Sort,
    States,
)
from ...services import tag_service
from ...services.gallery_service import GalleryService, no_entry, shown_elsewhere
from ...services.saves import Report, SaveFlow
from ...studio import Studio
from ..make.backgrounds import BackgroundCheck
from . import picture_page
from .asset_facts import AssetFacts
from .missing_files import MissingFiles

STATES = library_query.STATES
TO_REVIEW, KEPT, DROPPED = STATES


class PictureCharacter(TypedDict):
    """The catalog character a picture is of, and the height it stands at (its own, else its
    base's; None when neither has one)."""

    id: str
    name: str
    standing: int | None


class Uses(TypedDict):
    """How many of some assets are used, by where: catalog entries that link to them, boards
    that show them, frame sets built from them, other games that list their very file."""

    catalog: int
    board: int
    frameset: int
    other_games: int


_norm = gallery.norm_file


def read(text: str, *, strict: bool = False) -> Query:
    """The search ``text`` as read; ``strict`` refuses one with a problem in it, the first said as
    the refusal's own and each beside it."""
    q = library_query.parse(text)
    if strict and q.problems:
        first = q.problems[0]
        errors = [sub_error(p["code"], p["message"], "q", p["params"]) for p in q.problems]
        refusal = Invalid(first["code"], first["message"], errors=errors)
        refusal.params = dict(first["params"])
        raise refusal
    return q


class AssetsService:
    """The assets place's reads and writes, over the library's table."""

    def __init__(
        self,
        gallery_service: GalleryService,
        db,
        flow: SaveFlow,
        backgrounds: BackgroundCheck,
        project_label: Callable[[Path], str],
    ) -> None:
        self._gallery = gallery_service
        self._db = db
        self._flow = flow
        self._backgrounds = backgrounds
        self._label = project_label
        self._lock = threading.Lock()
        # What sync last saw of each game's images.json: (its folder, mtime, size, renders held).
        self._seen: dict[str, tuple] = {}
        self._missing = MissingFiles()

    def _db_of(self, studio: Studio | None):
        """The catalog file of ``studio``'s game (the home's for none): the game the request
        or the work began on, whichever game is open by the time it writes."""
        for_folder = getattr(self._db, "for_folder", None)
        db = (
            self._db
            if for_folder is None
            else for_folder(None if studio is None else studio.folder)
        )
        # Rows kept before games had ids (the history's, the library's, the prompt pairings') name
        # their games by id first: the history is read here too (made from, used in a set).
        game_keys.upgrade_quietly(db)
        return db

    def _library_of(self, studio: Studio | None) -> GalleryService:
        """The library held to ``studio``'s game, as ``_db_of``."""
        return self._gallery.pinned(None if studio is None else studio.folder)

    # ---- keeping the rows in step with the renders -----------------------------------------

    def sync(self, studio: Studio | None) -> None:
        """Bring the open game's render rows up to date (see the module); cheap when its
        images.json has not changed since the last call."""
        if studio is None:
            return
        here = str(studio.folder.resolve())
        index = studio.generate.index_path
        try:
            stat = index.stat()
            stamp = (stat.st_mtime_ns, stat.st_size, studio.generate.count)
        except OSError:
            stamp = (None, None, studio.generate.count)
        # Tags waiting for a row (a hold's that could not be written)
        # are a reason to look again too.
        stamp = (*stamp, len(studio.generate.unseeded()))
        with self._lock:
            if self._seen.get(here) == stamp:
                return
            self._mirror(studio, here)
            self._seen[here] = stamp

    def _mirror(self, studio: Studio, here: str) -> None:
        """Bring the rows of this game's renders in line with its ``images.json``. A render has
        its row from when it was held (``GenerateStage``); one whose hold could not write it is
        given it here, with the tags kept waiting for it (``TagService.renders``)."""
        images = studio.generate.snapshot()
        label = self._label(studio.folder)
        held = {image["id"] for image in images}
        seed = {i: tags for i, tags in studio.generate.unseeded().items() if i in held}
        with self._db_of(studio).writing() as session:
            repo = LibraryRepository(session)
            rows = repo.render_rows()
            matched = gallery.match_renders(images, rows, here)
            # A row that waits for review mirrors its render; one whose render went goes too.
            # Not one that was kept once and sent back: its file is the library's copy, which
            # is still there, so the row stays an asset (with whatever the catalog links to it)
            # rather than leaving a file nothing lists and a link to nothing.
            for row_id, render_id, path, state, file in rows:
                if state == KEPT or not render_id or path != here or row_id in matched["seen"]:
                    continue
                if not Path(file).is_file():
                    repo.remove(row_id)
            _refresh_mirrored(repo, matched["mirrored"], label, studio.folder)
            tag_service.TagService(session).renders(
                images, folder=studio.folder, label=label, seed=seed
            )
        studio.generate.seeded(list(seed))

    # ---- reading ---------------------------------------------------------------------------

    @contextmanager
    def _searching(
        self, studio: Studio | None, q: Query, *, counts_missing: bool = False
    ) -> Iterator[LibrarySearch | None]:
        """A search of ``studio``'s game that can answer everything ``q`` asks; None while the
        game has no catalog."""
        self.sync(studio)
        if q.of("busy"):
            self._measure(studio, q)
        with self._db_of(studio).reading() as session:
            if session is None:
                yield None
                return
            repo = LibraryRepository(session)
            facts = AssetFacts(repo, studio, self._missing)
            yield LibrarySearch(repo, facts.held(q, counts_missing=counts_missing))

    def _measure(self, studio: Studio | None, q: Query) -> None:
        """Measure the background of the pictures ``q``'s other terms leave that never were, and
        keep it on their rows, so each is measured once."""
        rest = q.without("busy")
        db = self._db_of(studio)
        with db.reading() as session:
            if session is None:
                return
            repo = LibraryRepository(session)
            facts = AssetFacts(repo, studio, self._missing)
            files = LibrarySearch(repo, facts.held(rest)).unmeasured(rest)
        pictures = [{"id": i, "file": file, "media": "image"} for i, file in files]
        found = {i: bool(said["busy"]) for i, said in self._backgrounds.check(pictures).items()}
        if found:
            with db.writing() as session:
                LibraryRepository(session).set_busy(found)

    def search(
        self,
        text: str = "",
        *,
        studio: Studio | None = None,
        sort: Sort = "newest",
        limit: int | None = None,
        after: str | None = None,
        states: States = None,
        strict: bool = False,
    ) -> Found:
        """The rows fitting ``text`` (``library_query``) in ``sort`` order, ``limit`` of them from
        where ``after`` says, how many fit, where the next page starts, and what of ``text`` could
        not be read, which ``strict`` refuses. ``states`` are the review states kept when ``text``
        names none (None: every one). Each row says whether its file is there."""
        q = read(text, strict=strict)
        with self._searching(studio, q) as search:
            if search is None:
                return {"entries": [], "total": 0, "next": None, "problems": q.problems}
            found = search.page(q, sort=sort, limit=limit, after=after, states=states)
        for entry in found["entries"]:
            _shown(entry)
        return {**found, "problems": q.problems}

    def count(self, text: str, *, studio: Studio | None = None, states: States = None) -> int:
        """How many rows fit ``text``."""
        q = library_query.parse(text)
        with self._searching(studio, q) as search:
            return 0 if search is None else search.count(q, states)

    def counts(
        self,
        text: str = "",
        groups: Iterable[str] = GROUPS,
        *,
        studio: Studio | None = None,
        top: int = 50,
        find: str = "",
        states: States = None,
    ) -> Counts:
        """How many rows fit ``text``, and of each of ``groups`` how many carry each of its values
        (``LibrarySearch.counts``)."""
        q = library_query.parse(text)
        asked = list(groups)
        with self._searching(studio, q, counts_missing="marks" in asked) as search:
            if search is None:
                return {"count": 0, "groups": {name: {"items": [], "more": 0} for name in asked}}
            return search.counts(q, asked, top=top, find=find, states=states)

    def character_of(
        self, library_id: str, studio: Studio | None = None
    ) -> PictureCharacter | None:
        """The catalog character the picture ``library_id`` is of, as ``character:`` finds it (its
        portrait or one of its references, or made from one), with its standing height; None
        when it is of none. The first by name when several are."""
        with self._db_of(studio).reading() as session:
            if session is None:
                return None
            repo = LibraryRepository(session)
            characters, pictures = library_uses.character_pictures(session)
            own = {cid: height for cid, _name, height, _base in characters}
            # The pictures it is one of, or was made from: a character drawn from any is it.
            made_from = {
                library_id,
                *AssetFacts(repo, studio, self._missing).kin([library_id], "up"),
            }
            for cid, name, height, base in characters:
                if made_from & {ref for owner, ref in pictures if owner == cid}:
                    return {
                        "id": cid,
                        "name": name,
                        "standing": height or (own.get(base) if base else None),
                    }
        return None

    def picture_page(self, studio: Studio | None, library_id: str) -> picture_page.PicturePage:
        """What a picture's page shows (``picture_page``)."""
        self.sync(studio)
        with self._db_of(studio).reading() as session:
            if session is None:
                raise no_entry(library_id)
            repo = LibraryRepository(session)
            facts = AssetFacts(repo, studio, self._missing)
            page = picture_page.read(
                repo,
                library_id,
                made=lambda asset_id: facts.kin([asset_id], "down"),
                from_=lambda asset_id: facts.kin([asset_id], "up"),
            )
        for row in picture_page.rows_of(page):
            _shown(row)
        return page

    # ---- writing ---------------------------------------------------------------------------

    def choose_side(
        self, studio: Studio | None, library_id: str, side: picture_page.Side, take: str | None
    ) -> dict[str, str]:
        """``take`` shows the picture ``library_id`` from ``side``; None: nothing does."""
        with self._db_of(studio).writing() as session:
            return picture_page.choose(LibraryRepository(session), library_id, side, take)

    def set_state(
        self, studio: Studio, ids: list[str], state: str, report: Report | None = None
    ) -> dict:
        """Keep, drop or send back to review. Keeping saves: see the module. ``report`` hears
        each one kept. The ids that changed, and the save's notes."""
        if state not in STATES:
            raise Invalid("assets.bad_state", "an asset is to review, kept or dropped")
        self.sync(studio)
        return self._set_state(studio, ids, state, report)

    def _set_state(
        self, studio: Studio, ids: list[str], state: str, report: Report | None = None
    ) -> dict:
        rows = [row for row in self._rows(studio, ids) if row["state"] != state]
        notes: list[str] = []
        changed: list[str] = []
        failed: list[str] = []
        if state == KEPT:
            asked = [row["render_id"] for row in rows if row.get("render_id")]
            # A render's own file waiting here is copied out; anything else is only marked kept.
            held = {
                str(image["id"]): image
                for image in studio.generate.found(asked)
                if studio.generate.is_own_file(image)
            }
            here = str(studio.folder.resolve())
            copy = [
                (row["id"], held[row["render_id"]])
                for row in rows
                if row.get("render_id") in held
                and row.get("project_path") == here
                and _norm(row["file"]) == _norm(str(held[row["render_id"]]["file"]))
            ]
            saved = self._flow.keep_rows(studio, copy, report)
            notes = saved["notes"]
            changed += saved["kept"]
            # One that could not be copied stays as it was, so keeping it again copies it.
            failed = saved["failed"]
            rest = [row["id"] for row in rows if row["id"] not in {*changed, *failed}]
            changed += self._flip(studio, rest, KEPT)
            if changed:
                studio.events.record(Kept(count=len(changed)))
        else:
            changed = self._flip(studio, [row["id"] for row in rows], state)
        if studio is not None:
            self._seen.pop(str(studio.folder.resolve()), None)
        return {"changed": changed, "failed": failed, "notes": notes, "state": state}

    def _rows(self, studio: Studio | None, ids: list[str]) -> list[dict]:
        """The rows of ``ids`` in ``studio``'s game; an unknown one is refused before anything
        changes."""
        wanted = list(dict.fromkeys(ids))
        rows = self._library_of(studio).rows(wanted)
        if len(rows) != len(wanted):
            missing = set(wanted) - {row["id"] for row in rows}
            raise no_entry(sorted(missing)[0])
        return rows

    def _flip(self, studio: Studio | None, ids: list[str], state: str) -> list[str]:
        if not ids:
            return []
        with self._db_of(studio).writing() as session:
            repo = LibraryRepository(session)
            changed = repo.set_state(ids, state)
            if state == KEPT:
                rules = self._gallery.rules()
                tag_service.TagService(session).apply_rules(repo.rows(changed), rules)
        return changed

    def mark(self, studio: Studio | None, ids: list[str], **change) -> list[dict]:
        """Star and tag rows (``GalleryService.mark``: the tags through ``TagService``, all of
        them or none). The tags are the row's alone; a row that mirrors a render held here stars
        the render too, so the next sync changes nothing."""
        rows = self._rows(studio, ids)
        marked = self._library_of(studio).mark(ids, **change)
        starred = change.get("starred")
        if studio is not None and starred is not None:
            held = {image["id"] for image in studio.generate.snapshot()}
            here = str(studio.folder.resolve())
            renders = [
                row["render_id"]
                for row in rows
                if row["state"] != KEPT
                and row.get("render_id") in held
                and row.get("project_path") == here
            ]
            if renders:
                studio.generate.star(renders, bool(starred))
        return marked

    def uses(self, studio: Studio | None, ids: list[str]) -> Uses:
        """How many of the assets ``ids`` something still uses, by where (what ``used:`` finds):
        what a remove for good leaves without its picture, and how many another game lists,
        whose files it leaves be. An unknown id is refused."""
        rows = self._rows(studio, ids)
        elsewhere = shown_elsewhere(studio.folder, [row["file"] for row in rows]) if studio else ()
        with self._db_of(studio).reading() as session:
            if session is None:
                return {"catalog": 0, "board": 0, "frameset": 0, "other_games": 0}
            facts = AssetFacts(LibraryRepository(session), studio, self._missing)
            used, asked = facts.uses(), {row["id"] for row in rows}
        return {
            "catalog": len(used["catalog"] & asked),
            "board": len(used["board"] & asked),
            "frameset": len(used["frameset"] & asked),
            "other_games": len(elsewhere),
        }

    def remove(self, studio: Studio | None, ids: list[str]) -> dict:
        """Remove for good: each render held here is deleted (its file too, unless a kept entry
        still is that file, here or in another game), and every row is forgotten; a kept file other than a render's stays
        on disk, as the library's remove left it. The files that could not be deleted."""
        rows = self._rows(studio, ids)
        left: list[str] = []
        gone = {row["id"] for row in rows}
        if studio is not None:
            newest = {image["id"] for image in studio.generate.snapshot()}
            here = str(studio.folder.resolve())
            # A kept one that left images.json is a kept file alone: that stays on the disk.
            asked = [
                row["render_id"]
                for row in rows
                if row.get("render_id")
                and row.get("project_path") == here
                and (row["render_id"] in newest or row["state"] != KEPT)
            ]
            images = studio.generate.found(asked)
            renders = [str(image["id"]) for image in images]
            if renders:
                kept = {
                    _norm(f)
                    for f in self._library_of(studio).files()
                    if _norm(f) not in {_norm(r["file"]) for r in rows}
                }
                kept |= shown_elsewhere(studio.folder, [str(image["file"]) for image in images])
                left = studio.generate.delete(renders, keep_files=frozenset(kept))
        with self._db_of(studio).writing() as session:
            repo = LibraryRepository(session)
            for row_id in gone:
                repo.remove(row_id)
        if studio is not None:
            self._seen.pop(str(studio.folder.resolve()), None)
        return {"removed": sorted(gone), "left": left}

    def to_review(self, studio: Studio | None) -> int:
        """How many assets wait for review: the rail's badge."""
        return self.count("state:review", studio=studio)


# What a mirrored row takes from its render when either changed: its star, words, settings and
# the game's name. Never its tags: they live on the row (``GenerateStage.retag``).
_MIRRORED = ("prompt", "label", "seed", "params", "starred", "tab", "run", "file_size", "project")


def _shown(row: dict[str, object]) -> None:
    """A library row as it is answered: its ``kind`` (``still`` on an old entry) and whether its
    file is there."""
    row.setdefault("kind", "still")
    row["exists"] = Path(str(row["file"])).is_file()


def _differs(row: dict, fresh: dict) -> bool:
    return any(row.get(key) != fresh.get(key) for key in _MIRRORED)


def _refresh_mirrored(
    repo: LibraryRepository,
    mirrored: Mapping[str, Mapping[str, object]],
    label: str,
    folder: Path,
) -> None:
    """Write each mirrored row again where its render changed."""
    for row in repo.rows(list(mirrored)):
        fresh = gallery.render_row(
            dict(mirrored[row["id"]]),
            entry_id=row["id"],
            project_label=label,
            project_path=folder,
            state=row["state"],
        )
        if _differs(row, fresh):
            repo.mirror(row["id"], {**fresh, "created": row.get("created")})
