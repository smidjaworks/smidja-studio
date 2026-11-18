"""The assets: the open game's renders and kept files in one place, by review state.

A row of the catalog's ``library_entries`` is one asset. ``kept`` rows are the library;
``to_review`` and ``dropped`` rows mirror a render of the game's ``images.json`` (its words,
settings and marks, as the render has them), so one paged query finds all of them.

``sync`` keeps the rows in step with the renders, whenever the game's images.json changed since
it last looked: a render with no row gets one (``to_review``; a picture imported from disk is
kept at once), a row whose render is no longer held goes unless it is kept or its file is still
there (an asset kept once and sent back or dropped holds the library's copy, which outlives the
render: it stays an asset, so no file is orphaned and no catalog link is left pointing at
nothing), and a row that mirrors a render takes its marks and words again. The first sync of a game is its migration:
every library entry was kept by revision 0021, every render not in the library becomes to
review, and the kept ids of the gallery's ``kept.json`` (which held what *save kept* had not
saved yet) are kept, then the file is removed.

Keeping is saving: a render's row is copied into the library folder and becomes the library
entry (``SaveFlow.keep_rows``), keeping its id. Dropping keeps the file; *remove for good*
deletes a render as removing it from generate does, and forgets a kept file as the library did.
"""

from __future__ import annotations

import json
import os
import threading
import uuid
from collections.abc import Callable
from pathlib import Path
from typing import TypedDict

from sqlalchemy import text

from sprite_workbench.web.errors import Invalid, Missing
from workbench_events import Kept

from ... import gallery, lineage
from ...catalog import library_query, tag_rules
from ...catalog.repository import LibraryRepository
from ...marks import apply_marks
from ...projectdir import project_file
from ...services.gallery_service import GalleryService
from ...services.saves import Report, SaveFlow
from ...studio import Studio
from ..make.backgrounds import BackgroundCheck
from . import looks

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
    that show them, levels that place them, frame sets built from them."""

    catalog: int
    board: int
    level: int
    frameset: int


# The catalog's links to a library entry, as SQL over its tables: what ``used:catalog`` reads.
_CATALOG_LINKS = (
    "SELECT portrait_ref FROM characters WHERE portrait_kind = 'library'",
    "SELECT ref FROM character_refs WHERE kind = 'library'",
    "SELECT source_ref FROM animations WHERE source_kind = 'library'",
    "SELECT sheet_ref FROM animations WHERE sheet_ref IS NOT NULL",
    "SELECT anim_ref FROM animations WHERE anim_ref IS NOT NULL",
    "SELECT source_ref FROM assets WHERE source_kind = 'library'",
    "SELECT source_ref FROM backgrounds WHERE source_kind = 'library'",
    "SELECT source_ref FROM scenes WHERE source_kind = 'library'",
    "SELECT track_ref FROM scene_cues WHERE track_ref IS NOT NULL",
    "SELECT track_ref FROM character_sounds",
)


def _norm(file: str | Path) -> str:
    try:
        return os.path.normcase(str(Path(file).resolve()))
    except (OSError, TypeError, ValueError):
        return os.path.normcase(str(file))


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
        if for_folder is None:
            return self._db
        return for_folder(None if studio is None else studio.folder)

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
        kept_file = project_file(studio.folder, "kept")
        with self._lock:
            if self._seen.get(here) == stamp and not kept_file.path.exists():
                return
            self._mirror(studio, here)
            self._seen[here] = stamp
        self._migrate_kept(studio, kept_file)

    def _mirror(self, studio: Studio, here: str) -> None:
        """Bring the rows of this game's renders in line with its ``images.json``."""
        images = studio.generate.snapshot()
        label = self._label(studio.folder)
        with self._db_of(studio).writing() as session:
            repo = LibraryRepository(session)
            rows = repo.render_rows()
            matched = _match_renders(images, rows, here)
            added = [
                gallery.render_row(
                    image,
                    entry_id=row_id,
                    project_label=label,
                    project_path=studio.folder,
                    state=KEPT if image.get("imported") else TO_REVIEW,
                )
                for row_id, image in matched["new"]
            ]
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
            if added:
                repo.add(added)

    def _migrate_kept(self, studio: Studio, kept_file) -> None:
        """The gallery's ``kept.json`` of before: what it held is kept now, then it goes."""
        if not kept_file.path.exists():
            return
        ids = [i for i in kept_file.read() if isinstance(i, str)]
        try:
            kept_file.path.unlink()
        except OSError:
            return  # read again next time; keeping what is kept already changes nothing
        rows = [
            row_id
            for render_id in ids
            if (row_id := self._library_of(studio).row_of(render_id, studio.folder)) is not None
        ]
        if rows:
            self._set_state(studio, rows, KEPT)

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
            entry.setdefault("kind", "still")
            entry["exists"] = Path(entry["file"]).is_file()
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
        its id: a library entry by its id, a render by its folder and render id."""
        refs = {}
        for p in picked:
            refs[("library", "", p["id"])] = p["id"]
            if p["render_id"] and p["project_path"]:
                refs[("render", p["project_path"], p["render_id"])] = p["id"]
        return refs

    def _used(self, repo: LibraryRepository, picked: list[dict], studio) -> dict[str, set[str]]:
        ids = {p["id"] for p in picked}
        session = repo.session
        catalog: set[str] = set()
        for query in _CATALOG_LINKS:
            try:
                catalog |= {r[0] for r in session.execute(text(query)) if r[0]}
            except Exception:  # noqa: BLE001 -- a catalog from before a table counts as unused
                continue
        level: set[str] = set()
        try:
            for (doc,) in session.execute(text("SELECT doc FROM levels")):
                for prop in (json.loads(doc or "{}") or {}).get("props", []) or []:
                    if isinstance(prop, dict) and prop.get("picture"):
                        level.add(str(prop["picture"]))
        except Exception:  # noqa: BLE001 -- the same for levels
            pass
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
        rows = repo.rows([asset_id])
        if not rows:
            return set()
        row = rows[0]
        parents = [lineage.ref("library", None, row["id"])]
        if row.get("render_id") and row.get("project_path"):
            parents.append(lineage.ref("render", row["project_path"], row["render_id"]))
        children: set[tuple[str, str, str]] = set()
        for parent in parents:
            walked = repo.session.execute(
                text(
                    "SELECT c.kind, c.project, c.item_id FROM lineage_links l"
                    " JOIN lineage_items p ON p.id = l.parent_id"
                    " JOIN lineage_items c ON c.id = l.child_id"
                    " WHERE p.kind = :kind AND p.project = :project AND p.item_id = :item"
                ),
                {
                    "kind": parent["kind"],
                    "project": parent.get("project") or "",
                    "item": str(parent["id"]),
                },
            )
            children |= {(k, p or "", i) for k, p, i in walked}
        refs = self._refs(repo.picked(library_query.LibraryQuery(all_states=True), None))
        return {refs[c] for c in children if c in refs}

    def _look_alikes(self, repo: LibraryRepository, asset_id: str, studio) -> set[str]:
        """The rows in the same *by look* group as ``asset_id`` (``looks.py``), it among them."""
        rows = repo.rows([asset_id])
        if not rows or studio is None or not rows[0].get("render_id"):
            return set()
        held = {image["id"] for image in studio.generate.snapshot()}
        saved = looks.read(studio.folder, held) or {"groups": []}
        render_id = rows[0]["render_id"]
        group = next((g["ids"] for g in saved["groups"] if render_id in g["ids"]), [])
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
        found: set[str] = set()
        try:
            characters = list(repo.session.execute(text("SELECT id, name FROM characters")))
            pictures = list(
                repo.session.execute(
                    text(
                        "SELECT id, portrait_ref FROM characters WHERE portrait_kind = 'library'"
                        " UNION ALL SELECT character_id, ref FROM character_refs"
                        " WHERE kind = 'library'"
                    )
                )
            )
        except Exception:  # noqa: BLE001 -- a catalog with no characters has none to find
            return found
        wanted = {cid for cid, name in characters if cid in names or name.casefold() in names}
        for cid, ref in pictures:
            if cid in wanted and ref:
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
            try:
                rows = list(
                    session.execute(
                        text(
                            "SELECT id, name, standing_height, variant_of FROM characters"
                            " ORDER BY name"
                        )
                    )
                )
            except Exception:  # noqa: BLE001 -- a catalog with no characters has none to find
                return None
            own = {cid: height for cid, _name, height, _base in rows}
            for cid, name, height, base in rows:
                if library_id in self._of_characters(repo, [cid]):
                    return {"id": cid, "name": name, "standing": height or own.get(base)}
        return None

    # ---- writing ---------------------------------------------------------------------------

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
        if state == KEPT:
            held = {image["id"]: image for image in studio.generate.snapshot()}
            here = str(studio.folder.resolve())
            # A render's own file waiting here is copied out; anything else is only marked kept.
            copy = [
                (row["id"], held[row["render_id"]])
                for row in rows
                if row.get("render_id") in held
                and row.get("project_path") == here
                and _norm(row["file"]) == _norm(held[row["render_id"]]["file"])
            ]
            saved = self._flow.keep_rows(studio, copy, report)
            notes = saved["notes"]
            changed += saved["kept"]
            rest = [row["id"] for row in rows if row["id"] not in set(changed)]
            changed += self._flip(studio, rest, KEPT)
            if changed:
                studio.events.record(Kept(count=len(changed)))
        else:
            changed = self._flip(studio, [row["id"] for row in rows], state)
        if studio is not None:
            self._seen.pop(str(studio.folder.resolve()), None)
        return {"changed": changed, "notes": notes, "state": state}

    def _rows(self, studio: Studio | None, ids: list[str]) -> list[dict]:
        """The rows of ``ids`` in ``studio``'s game; an unknown one is refused before anything
        changes."""
        wanted = list(dict.fromkeys(ids))
        rows = self._library_of(studio).rows(wanted)
        if len(rows) != len(wanted):
            missing = set(wanted) - {row["id"] for row in rows}
            raise Missing("assets.unknown", "no asset {id}", id=sorted(missing)[0])
        return rows

    def _flip(self, studio: Studio | None, ids: list[str], state: str) -> list[str]:
        if not ids:
            return []
        with self._db_of(studio).writing() as session:
            repo = LibraryRepository(session)
            changed = repo.set_state(ids, state)
            if state == KEPT:
                rules = self._gallery.rules()
                for row in repo.rows(changed):
                    before = list(row["tags"])
                    if tag_rules.apply_to(row, rules) and row["tags"] != before:
                        repo.set_marks(row["id"], {"starred": row["starred"], "tags": row["tags"]})
        return changed

    def mark(self, studio: Studio | None, ids: list[str], **change) -> list[dict]:
        """Star and tag rows (``marks.apply_marks``). A row that mirrors a render held here marks
        the render too, so the two agree and the next sync changes nothing."""
        rows = self._rows(studio, ids)
        for row in rows:
            apply_marks(row, **change)  # every change is checked before any is made
        marked = self._library_of(studio).mark(ids, **change)
        if studio is not None:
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
                studio.generate.mark(renders, **change)
        return marked

    def uses(self, studio: Studio | None, ids: list[str]) -> Uses:
        """How many of the assets ``ids`` something still uses, by where (what ``used:`` finds):
        what a remove for good leaves without its picture. An unknown id is refused."""
        # A row leaves out what it has none of (a sheet is no render's); ``_used`` reads both.
        picked = [
            {
                "id": row["id"],
                "render_id": row.get("render_id"),
                "project_path": row.get("project_path"),
            }
            for row in self._rows(studio, ids)
        ]
        with self._db_of(studio).reading() as session:
            if session is None:
                return {"catalog": 0, "board": 0, "level": 0, "frameset": 0}
            used = self._used(LibraryRepository(session), picked, studio)
        return {
            "catalog": len(used["catalog"]),
            "board": len(used["board"]),
            "level": len(used["level"]),
            "frameset": len(used["frameset"]),
        }

    def remove(self, studio: Studio | None, ids: list[str]) -> dict:
        """Remove for good: each render held here is deleted (its file too, unless a kept entry
        still is that file), and every row is forgotten; a kept file other than a render's stays
        on disk, as the library's remove left it. The files that could not be deleted."""
        rows = self._rows(studio, ids)
        left: list[str] = []
        gone = {row["id"] for row in rows}
        if studio is not None:
            held = {image["id"] for image in studio.generate.snapshot()}
            here = str(studio.folder.resolve())
            renders = [
                row["render_id"]
                for row in rows
                if row.get("render_id") in held and row.get("project_path") == here
            ]
            if renders:
                kept = {
                    _norm(f)
                    for f in self._library_of(studio).files()
                    if _norm(f) not in {_norm(r["file"]) for r in rows}
                }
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


def _fresh(taken: set[str]) -> str:
    while True:
        candidate = uuid.uuid4().hex[:8]
        if candidate not in taken:
            return candidate


# What a mirrored row takes from its render when either changed: marks, words, settings.
_MIRRORED = ("prompt", "label", "seed", "params", "starred", "tags", "tab", "run", "file_size")


def _differs(row: dict, fresh: dict) -> bool:
    return any(row.get(key) != fresh.get(key) for key in _MIRRORED)


def _match_renders(images: list[dict], rows: list, here: str) -> dict:
    """Each render matched to its row, by render id here or else by file.

    ``seen``: the row ids matched; ``mirrored``: ``{row id: render}`` for the matched rows not
    kept; ``new``: ``[(row id, render)]`` for the renders with no row yet, each given its own
    id unless a row has it already.
    """
    by_render = {
        render_id: (row_id, state)
        for row_id, render_id, path, state, _ in rows
        if render_id and path in (here, None)
    }
    by_file = {_norm(file): (row_id, state) for row_id, _, _, state, file in rows}
    taken = {row_id for row_id, *_ in rows}
    matched: dict = {"seen": set(), "mirrored": {}, "new": []}
    for image in images:
        found = by_render.get(image["id"]) or by_file.get(_norm(image["file"]))
        if found is not None:
            matched["seen"].add(found[0])
            if found[1] != KEPT:
                matched["mirrored"][found[0]] = image
            continue
        row_id = image["id"] if image["id"] not in taken else _fresh(taken)
        taken.add(row_id)
        matched["new"].append((row_id, image))
    return matched


def _refresh_mirrored(repo, mirrored: dict[str, dict], label: str, folder) -> None:
    """Write each mirrored row again where its render changed."""
    for row in repo.rows(list(mirrored)):
        fresh = gallery.render_row(
            mirrored[row["id"]],
            entry_id=row["id"],
            project_label=label,
            project_path=folder,
            state=row["state"],
        )
        if _differs(row, fresh):
            repo.mirror(row["id"], {**fresh, "created": row.get("created")})
