"""The gallery behind the routes: reads, removals, and recording saves."""

from __future__ import annotations

from pathlib import Path

from .. import gallery


class GalleryService:
    """One gallery.json on disk, answered fresh on every call.

    Whether a file still exists is checked per read, never stored -- the
    disk, not the list, is the truth.
    """

    def __init__(self, path: Path) -> None:
        self.path = path

    def annotated_entries(self) -> list[dict]:
        """The entries, each told whether its file is still on disk."""
        entries = gallery.load(self.path)
        for entry in entries:
            entry["exists"] = Path(entry["file"]).is_file()
        return entries

    def entry(self, entry_id: str) -> dict | None:
        return next((e for e in gallery.load(self.path) if e["id"] == entry_id), None)

    def append(self, entry: dict) -> None:
        entries = gallery.load(self.path)
        entries.append(entry)
        gallery.save(entries, self.path)

    def remove(self, entry_id: str) -> None:
        entries = [e for e in gallery.load(self.path) if e["id"] != entry_id]
        gallery.save(entries, self.path)
