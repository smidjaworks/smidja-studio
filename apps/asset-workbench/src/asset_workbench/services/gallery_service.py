"""The library index behind the routes: reads, removals, recording.

One ``library.json`` in the workbench home, a flat list of kept-image entries.
Whether a file still exists is checked per read, never stored.
"""

from __future__ import annotations

import os
import threading
from pathlib import Path

from .. import gallery
from ..marks import apply_marks, marks_of


class GalleryService:
    """The kept-image library, read fresh and written atomically."""

    def __init__(self, index_path: Path) -> None:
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

    def append(self, entries: list[dict]) -> None:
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

    def remove(self, entry_id: str) -> None:
        with self._lock:
            remaining = [e for e in gallery.load(self._index_path) if e["id"] != entry_id]
            gallery.save(remaining, self._index_path)
