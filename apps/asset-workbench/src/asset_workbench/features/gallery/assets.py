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
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Literal, TypedDict

from sqlalchemy import text

from sprite_workbench.web.errors import Invalid
from workbench_events import Kept

from ... import gallery, game_keys, lineage
from ...catalog import library_query
from ...catalog.repository import LibraryRepository, library_uses
from ...services import tag_service
from ...services.gallery_service import GalleryService, no_entry, shown_elsewhere
from ...services.saves import Report, SaveFlow
from ...studio import Studio
from ..make.backgrounds import BackgroundCheck
from . import looks, picture_page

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
    that show them, levels that place them, frame sets built from them, other games that list
    their very file."""

    catalog: int
    board: int
    level: int
    frameset: int
    other_games: int


_norm = gallery.norm_file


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

    def search(
        self,
        text: str = "",
        *,
        studio: Studio | None = None,
        sort: str = "newest",
        limit: int | None = None,
        offset: int = 0,
    ) -> dict:
        """The rows fitting ``text`` (``library_query``; every state unless it names some), a
        page of them in ``sort`` order, and how many fit. Each says whether its file is there."""
        self.sync(studio)
        q = library_query.parse(text)
        with self._db_of(studio).reading() as session:
            if session is None:
                return {"entries": [], "total": 0}
            repo = LibraryRepository(session)
            ids = self._narrow(repo, q, studio)
            found = repo.search(q, sort=sort, limit=limit, offset=offset, ids=ids, states=None)
        for entry in found["entries"]:
            _shown(entry)
        return found

    def facets(self, text: str = "", *, studio: Studio | None = None) -> dict:
        """The counts the assets place shows (``LibraryRepository.facets`` over every state), and
        how many of the rows in ``text``'s states have lost their file."""
        self.sync(studio)
        q = library_query.parse(text)
        with self._db_of(studio).reading() as session:
            if session is None:
                return {
                    "total": 0,
                    "kinds": {},
                    "imported": 0,
                    "projects": [],
                    "tabs": [],
                    "runs": [],
                    "pipelines": [],
                    "tags": [],
                    "states": dict.fromkeys(STATES, 0),
                    "missing": 0,
                    "matched": {"count": 0, "starred": 0, "tags": []},
                }
            repo = LibraryRepository(session)
            ids = self._narrow(repo, q, studio)
            found = repo.facets(q, ids, states=None)
            scope = library_query.LibraryQuery(states=q.states, all_states=q.all_states)
            gone = [i for i, f in repo.files_for(scope, None) if not Path(f).is_file()]
        return {**found, "missing": len(gone)}

    def _narrow(self, repo: LibraryRepository, q, studio: Studio | None) -> list[str] | None:
        """The ids the terms only the disk or another file can answer leave, or None when ``q``
        has none of them."""
        if not q.needs_disk():
            return None
        picked = repo.picked(q, None)
        keep = {p["id"] for p in picked}
        if q.missing:
            keep &= {p["id"] for p in picked if not Path(p["file"]).is_file()}
        if q.busy:
            pictures = [
                {"id": p["id"], "file": p["file"], "media": "image"}
                for p in picked
                if p["kind"] == "still" and p["id"] in keep
            ]
            keep &= {i for i, r in self._backgrounds.check(pictures).items() if r.get("busy")}
        if q.used:
            used = self._used(repo, picked, studio)
            anything = set().union(*used.values())
            wanted: set[str] = set()
            for where in q.used:
                wanted |= ({p["id"] for p in picked} - anything) if where == "none" else used[where]
            keep &= wanted
        for asset_id in q.made_from:
            keep &= self._children(repo, asset_id)
        for asset_id in q.like:
            keep &= self._look_alikes(repo, asset_id, studio)
        if q.characters:
            keep &= self._of_characters(repo, q.characters)
        if q.jobs:
            keep &= self._of_jobs(picked, q.jobs, studio)
        return list(keep)

    # ---- what only another file says -------------------------------------------------------

    @staticmethod
    def _refs(picked: list[dict]) -> dict[tuple[str, str, str], str]:
        """Each row's history refs (``(kind, project, id)``, as ``lineage_items`` keys them) to
        its id: a library entry by its id, a render by its game's id and render id."""
        refs = {}
        games: dict[str, str] = {}
        for p in picked:
            refs[("library", "", p["id"])] = p["id"]
            if p["render_id"] and p["project_path"]:
                folder = p["project_path"]
                if folder not in games:
                    games[folder] = lineage.game_of(folder) or ""
                refs[("render", games[folder], p["render_id"])] = p["id"]
        return refs

    def _used(self, repo: LibraryRepository, picked: list[dict], studio) -> dict[str, set[str]]:
        ids = {p["id"] for p in picked}
        session = repo.session
        catalog = library_uses.catalog_links(session)
        level = library_uses.level_pictures(session)
        board = studio.boards.library_refs() if studio is not None else set()
        refs = self._refs(picked)
        frameset = {
            refs[(kind, project or "", item_id)]
            for kind, project, item_id in session.execute(
                text(
                    "SELECT p.kind, p.project, p.item_id FROM lineage_links l"
                    " JOIN lineage_items p ON p.id = l.parent_id"
                    " JOIN lineage_items c ON c.id = l.child_id WHERE c.kind = 'frameset'"
                )
            )
            if (kind, project or "", item_id) in refs
        }
        return {
            "catalog": catalog & ids,
            "level": level & ids,
            "board": board & ids,
            "frameset": frameset,
        }

    def _children(self, repo: LibraryRepository, asset_id: str) -> set[str]:
        """The rows made from the asset ``asset_id`` (one step of its history down)."""
        return self._kin(repo, asset_id, "down")

    def _kin(self, repo: LibraryRepository, asset_id: str, way: Literal["up", "down"]) -> set[str]:
        """The rows one step of the history away from ``asset_id``: ``down`` what was made from
        it, ``up`` what it was made from."""
        rows = repo.rows([asset_id])
        if not rows:
            return set()
        row = rows[0]
        own = [lineage.ref("library", None, row["id"])]
        if row.get("render_id") and row.get("project_path"):
            own.append(lineage.ref("render", row["project_path"], row["render_id"]))
        here, there = ("parent_id", "child_id") if way == "down" else ("child_id", "parent_id")
        found: set[tuple[str, str, str]] = set()
        for item in own:
            walked = repo.session.execute(
                text(
                    "SELECT o.kind, o.project, o.item_id FROM lineage_links l"
                    f" JOIN lineage_items i ON i.id = l.{here}"
                    f" JOIN lineage_items o ON o.id = l.{there}"
                    " WHERE i.kind = :kind AND i.project = :project AND i.item_id = :item"
                ),
                {
                    "kind": item["kind"],
                    "project": item.get("project") or "",
                    "item": str(item["id"]),
                },
            )
            found |= {(k, p or "", i) for k, p, i in walked}
        refs = self._refs(repo.picked(library_query.LibraryQuery(all_states=True), None))
        return {refs[ref] for ref in found if ref in refs}

    def _look_alikes(self, repo: LibraryRepository, asset_id: str, studio) -> set[str]:
        """The rows in the same *by look* group as ``asset_id`` (``looks.py``), it among them."""
        rows = repo.rows([asset_id])
        if not rows or studio is None or not rows[0].get("render_id"):
            return set()
        held = studio.generate.held_ids()
        render_id = rows[0]["render_id"]
        group = next((ids for ids in looks.members(studio.folder, held) if render_id in ids), [])
        here = str(studio.folder.resolve())
        return {
            p["id"]
            for p in repo.picked(library_query.LibraryQuery(all_states=True), None)
            if p["render_id"] in group and p["project_path"] in (here, None)
        }

    @staticmethod
    def _of_jobs(picked: list[dict], jobs: list[str], studio: Studio | None) -> set[str]:
        """The rows of the renders the render line's jobs ``jobs`` made in ``studio``'s game, as
        the line's own file keeps them (so after a restart too): a job's renders can sit in
        several run folders, so the job, not a folder, is the run."""
        if studio is None:
            return set()
        made = studio.renders.images_of(jobs)
        here = _norm(studio.folder)
        return {
            p["id"]
            for p in picked
            if p["render_id"] in made and p["project_path"] and _norm(p["project_path"]) == here
        }

    def _of_characters(self, repo: LibraryRepository, names: list[str]) -> set[str]:
        """The library pictures a catalog character is drawn from (its portrait and references),
        and what was made from them, for any of ``names`` (a name, any case, or an id)."""
        characters, pictures = library_uses.character_pictures(repo.session)
        wanted = {c[0] for c in characters if c[0] in names or c[1].casefold() in names}
        return self._drawn_from(repo, [ref for cid, ref in pictures if cid in wanted])

    def _drawn_from(self, repo: LibraryRepository, refs: list[str]) -> set[str]:
        """The pictures ``refs`` and what was made from them."""
        found: set[str] = set()
        for ref in refs:
            found.add(ref)
            found |= self._children(repo, ref)
        return found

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
            for cid, name, height, base in characters:
                refs = [ref for owner, ref in pictures if owner == cid]
                if library_id in self._drawn_from(repo, refs):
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
            page = picture_page.read(
                repo,
                library_id,
                made=lambda asset_id: self._children(repo, asset_id),
                from_=lambda asset_id: self._kin(repo, asset_id, "up"),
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
        # A row leaves out what it has none of (a sheet is no render's); ``_used`` reads both.
        picked = [
            {
                "id": row["id"],
                "render_id": row.get("render_id"),
                "project_path": row.get("project_path"),
            }
            for row in rows
        ]
        elsewhere = shown_elsewhere(studio.folder, [row["file"] for row in rows]) if studio else ()
        with self._db_of(studio).reading() as session:
            if session is None:
                return {"catalog": 0, "board": 0, "level": 0, "frameset": 0, "other_games": 0}
            used = self._used(LibraryRepository(session), picked, studio)
        return {
            "catalog": len(used["catalog"]),
            "board": len(used["board"]),
            "level": len(used["level"]),
            "frameset": len(used["frameset"]),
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
        return self.facets("state:review", studio=studio)["states"][TO_REVIEW]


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
