"""The library index behind the routes: reads, removals, recording.

One ``library.json`` in the workbench home, a flat list of kept-image entries.
Whether a file still exists is checked per read, never stored.
"""

from __future__ import annotations

import os
import threading
from pathlib import Path

from .. import gallery
from ..catalog import tag_rules
from ..marks import apply_marks, marks_of


class GalleryService:
    """The kept-image library, read fresh and written atomically."""

    def __init__(self, index_path: Path) -> None:
        self._rules = None
        self._index_path = index_path
        self._lock = threading.Lock()  # appends and removals read, edit, then write

    def annotated_entries(self, kind: str | None = None) -> list[dict]:
        """The entries, each told whether its file is still on disk.

        Entries saved before the build half existed have no kind and read as
        stills. `kind` keeps only entries of that kind.
        """
        entries = []
        for entry in gallery.load(self._index_path):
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
        found = set()
        for entry in gallery.load(self._index_path):
            try:
                found.add(os.path.normcase(str(Path(entry["file"]).resolve())))
            except (KeyError, OSError, TypeError):
                continue
        return frozenset(found)

    def entry(self, entry_id: str) -> dict | None:
        for entry in gallery.load(self._index_path):
            if entry["id"] == entry_id:
                return entry
        return None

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
        with self._lock:
            current = gallery.load(self._index_path)
            current.extend(entries)
            gallery.save(current, self._index_path)

    def mark(self, entry_ids: list[str], **change) -> list[dict]:
        """Star and tag entries (see ``marks.apply_marks``); a bad id changes nothing."""
        with self._lock:
            entries = gallery.load(self._index_path)
            held = {e["id"]: e for e in entries}
            missing = [i for i in entry_ids if i not in held]
            if missing:
                raise KeyError(missing[0])
            new = {i: apply_marks(held[i], **change) for i in entry_ids}
            for entry_id, marks in new.items():
                held[entry_id].update(marks)
            gallery.save(entries, self._index_path)
            return [dict(held[i]) for i in entry_ids]

    def apply_rules(self, rules: list[dict]) -> dict:
        """Put the auto-tag rules' tags on every entry they match; how many entries gained a tag."""
        with self._lock:
            entries = gallery.load(self._index_path)
            changed = sum(1 for entry in entries if tag_rules.apply_to(entry, rules))
            if changed:
                gallery.save(entries, self._index_path)
            return {"tagged": changed, "entries": len(entries)}

    def remove(self, entry_id: str) -> None:
        with self._lock:
            remaining = [e for e in gallery.load(self._index_path) if e["id"] != entry_id]
            gallery.save(remaining, self._index_path)
