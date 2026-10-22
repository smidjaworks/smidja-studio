"""The library behind the routes: reads, removals, recording.

The kept images of every project live in the workbench catalog (``catalog.sqlite3`` in the
home), beside the prompt library, so a star or a tag writes one row and not the whole list.
Whether a file still exists is checked per read, never stored. Earlier versions kept them in
``library.json``; ``import_json`` brings that in once and leaves it alone.

The service is the app's, not a request's: each call opens its own session, so it must not
be called while the same request holds the catalog's writing session (writers go one at a time).
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path

from workbench_core.jsonstore import write_atomic

from .. import gallery
from ..catalog import tag_rules
from ..catalog.repository import LibraryRepository
from ..marks import apply_marks, marks_of
from .catalog_database import CatalogDatabase

MARKER = "library-imported-to-catalog.json"


class GalleryService:
    """The kept-image library, one row per entry in the catalog's file."""

    def __init__(self, db: CatalogDatabase) -> None:
        self._rules = None
        self._db = db

    def _entries(self) -> list[dict]:
        with self._db.reading() as session:
            return [] if session is None else LibraryRepository(session).entries()

    def annotated_entries(self, kind: str | None = None) -> list[dict]:
        """The entries, each told whether its file is still on disk.

        Entries saved before the build half existed have no kind and read as
        stills. `kind` keeps only entries of that kind.
        """
        entries = []
        for entry in self._entries():
            resolved = {**entry, **marks_of(entry)}
            resolved["kind"] = entry.get("kind", "still")
            if kind is not None and resolved["kind"] != kind:
                continue
            resolved["exists"] = Path(entry["file"]).is_file()
            entries.append(resolved)
        return entries

    def files(self) -> frozenset[str]:
        """The resolved files the library's entries point at, as `os.path.normcase` spells them.

        With no library folder an entry is the render's own file, so deleting the render
        must leave it be.
        """
        with self._db.reading() as session:
            files = [] if session is None else LibraryRepository(session).files()
        found = set()
        for file in files:
            try:
                found.add(os.path.normcase(str(Path(file).resolve())))
            except (OSError, TypeError):
                continue
        return frozenset(found)

    def entry(self, entry_id: str) -> dict | None:
        with self._db.reading() as session:
            return None if session is None else LibraryRepository(session).entry(entry_id)

    def use_rules(self, rules) -> None:
        """Where the catalog's auto-tag rules come from (a callable); entries recorded after this carry their tags."""
        self._rules = rules

    def append(self, entries: list[dict]) -> None:
        if self._rules is not None:
            try:
                rules = self._rules()
            except Exception:  # noqa: BLE001 -- an unreadable catalog must not stop a save
                rules = []
            for entry in entries:
                tag_rules.apply_to(entry, rules)
        with self._db.writing() as session:
            LibraryRepository(session).add(entries)

    def mark(self, entry_ids: list[str], **change) -> list[dict]:
        """Star and tag entries (see ``marks.apply_marks``); a bad id changes nothing."""
        with self._db.writing() as session:
            repo = LibraryRepository(session)
            held = {i: repo.entry(i) for i in entry_ids}
            missing = [i for i, entry in held.items() if entry is None]
            if missing:
                raise KeyError(missing[0])
            new = {i: apply_marks(held[i], **change) for i in entry_ids}
            for entry_id, marks in new.items():
                repo.set_marks(entry_id, marks)
                held[entry_id].update(marks)
            return [dict(held[i]) for i in entry_ids]

    def apply_rules(self, rules: list[dict]) -> dict:
        """Put the auto-tag rules' tags on every entry they match; how many entries gained a tag."""
        if not self._db.exists():
            return {"tagged": 0, "entries": 0}
        with self._db.writing() as session:
            repo = LibraryRepository(session)
            entries = repo.entries()
            changed = 0
            for entry in entries:
                if tag_rules.apply_to(entry, rules):
                    repo.set_marks(entry["id"], marks_of(entry))
                    changed += 1
            return {"tagged": changed, "entries": len(entries)}

    def remove(self, entry_id: str) -> None:
        if not self._db.exists():
            return
        with self._db.writing() as session:
            LibraryRepository(session).remove(entry_id)

    # ---- the JSON file of earlier versions ----------------------------------------------

    @staticmethod
    def has_import(home: Path) -> bool:
        """Is there an old ``library.json`` to bring in? Asked first so that no catalog is made for nothing."""
        return not (home / MARKER).exists() and bool(gallery.load(home / "library.json"))

    def import_json(self, home: Path) -> int | None:
        """Bring ``library.json`` into the catalog, once; how many entries came in.

        Nothing to import, or already done (the marker file), answers ``None``. The JSON file
        stays where it is; the marker is written only after the rows are committed, so an
        interrupted import runs again.
        """
        if not self.has_import(home):
            return None
        entries = gallery.load(home / "library.json")
        with self._db.writing() as session:
            count = LibraryRepository(session).import_entries(entries)
        write_atomic(
            home / MARKER,
            json.dumps({"at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "entries": count}, indent=2),
        )
        return count
