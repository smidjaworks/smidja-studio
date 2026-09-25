"""The library index behind the routes: reads, removals, recording, moves.

Where the index lives follows the settings: inside the library folder as
`library.json` when one is set, in the workbench home when it isn't.
`relocate` is what moves it when that changes -- called by the settings
route, and once at startup for a file edited by hand -- and never breaks an
entry or clobbers a file on the way (see `gallery.merged`).
"""

from __future__ import annotations

from pathlib import Path

from .. import gallery
from .settings_service import SettingsService


class GalleryService:
    """One library.json on disk, wherever the settings say it lives.

    Whether a file still exists is checked per read, never stored -- the
    disk, not the list, is the truth.
    """

    def __init__(self, settings: SettingsService, home_path: Path) -> None:
        self._settings = settings
        self._home_path = home_path

    def index_path(self) -> Path:
        """Where the index lives right now: in the library if there is one."""
        library = self._settings.library_root()
        if library is not None:
            return gallery.library_index_path(library)
        return self._home_path

    def relocate(self, old_library: str | None = None) -> None:
        """Move the index to wherever the settings now say it lives.

        `old_library` is where the settings route last saw the library
        folder; without it only the home location is considered, which is
        the best a hand-edited settings file allows -- and never fatal: a
        missing index reads as an empty library, and the stranded file is
        still on disk, untouched.

        Relative entries are written out against the root being left, so
        the move cannot orphan them, and an index already sitting at the
        destination is merged with rather than overwritten -- a library
        folder that travelled in from another machine keeps what it knows.
        """
        target = self.index_path()
        candidates = []
        if old_library:
            candidates.append(gallery.library_index_path(Path(old_library)))
        candidates.append(self._home_path)
        source = next(
            (
                candidate
                for candidate in candidates
                if candidate != target and candidate.is_file()
            ),
            None,
        )
        if source is None:
            return

        entries = gallery.load(source)
        # Only an index that lived in the old library can hold relative
        # paths; one leaving the workbench home is absolute already.
        if old_library and source == gallery.library_index_path(Path(old_library)):
            entries = [gallery.resolved(entry, Path(old_library)) for entry in entries]
        arrived = gallery.load(target)
        gallery.save(gallery.merged(arrived, entries), target)
        source.unlink()

    def annotated_entries(self) -> list[dict]:
        """The entries, each told whether its file is still on disk."""
        entries = []
        for entry in self._entries():
            resolved = self._resolved_entry(entry)
            resolved["exists"] = Path(resolved["file"]).is_file()
            entries.append(resolved)
        return entries

    def entry(self, entry_id: str) -> dict | None:
        for entry in self._entries():
            if entry["id"] == entry_id:
                return self._resolved_entry(entry)
        return None

    def append(self, entry: dict) -> None:
        entries = self._entries()
        entries.append(entry)
        gallery.save(entries, self.index_path())

    def remove(self, entry_id: str) -> None:
        entries = [e for e in self._entries() if e["id"] != entry_id]
        gallery.save(entries, self.index_path())

    def _entries(self) -> list[dict]:
        return gallery.load(self.index_path())

    def _resolved_entry(self, entry: dict) -> dict:
        library = self._settings.library_root()
        if library is None:
            return dict(entry)
        return gallery.resolved(entry, library)
