"""Which folders are open right now, backed by the persisted projects list."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from frame_picker.images import find_images

from .. import projects
from ..chain import Progress, Workbench


class Registry:
    """Which folders are open right now, backed by the persisted projects list.

    Constructing a `Workbench` does real work -- it scans and hashes every
    frame -- so folders are only ever built on `open()`, and then kept alive
    for the life of the process rather than rebuilt each time they're
    revisited.
    """

    def __init__(self, projects_path: Path):
        self.projects_path = projects_path
        self._open: dict[str, Workbench] = {}
        self.active_id: str | None = None

    def bootstrap(self, workbench: Workbench, id: str = "cli") -> None:
        """Seed with a folder opened directly on the command line.

        Deliberately bypasses projects.json -- opening a folder from the CLI
        should not silently start persisting it to a file the user never
        asked to write to.
        """
        self._open[id] = workbench
        self.active_id = id

    def active(self) -> Workbench | None:
        if self.active_id is None:
            return None
        return self._open.get(self.active_id)

    def entries(self) -> list[dict]:
        entries = projects.load(self.projects_path)
        for entry in entries:
            entry["is_open"] = entry["id"] in self._open
            entry["is_active"] = entry["id"] == self.active_id
        return entries

    def add(
        self,
        folder: Path,
        *,
        output_root: Path | None = None,
        label: str | None = None,
    ) -> dict:
        if not folder.is_dir():
            raise ValueError(f"no such directory: {folder}")
        entries = projects.load(self.projects_path)
        entry = projects.make_entry(folder, output_root=output_root, label=label)
        entries.append(entry)
        projects.save(entries, self.projects_path)
        return entry

    def remove(self, entry_id: str) -> None:
        entries = [e for e in projects.load(self.projects_path) if e["id"] != entry_id]
        projects.save(entries, self.projects_path)
        self._open.pop(entry_id, None)
        if self.active_id == entry_id:
            self.active_id = None

    def open(self, entry_id: str, *, on_progress: Progress | None = None) -> Workbench:
        """Open the entry, building its workbench the first time.

        ``on_progress`` hears ``(measured, total)`` as the frames are scanned
        -- only on that first build; a folder already open is handed back as
        it is, with nothing to report.
        """
        entries = projects.load(self.projects_path)
        entry = next((e for e in entries if e["id"] == entry_id), None)
        if entry is None:
            raise KeyError(entry_id)
        if entry_id not in self._open:
            folder = Path(entry["path"])
            self._open[entry_id] = Workbench(
                folder,
                output_root=Path(entry["output_root"]),
                on_progress=_counting(folder, on_progress),
            )
        entry["last_opened"] = datetime.now(timezone.utc).isoformat()
        projects.save(entries, self.projects_path)
        self.active_id = entry_id
        return self._open[entry_id]

    def project_identity(self, folder_name: str) -> tuple[str | None, str]:
        """The active entry's id/label, or a fallback for an unlisted folder.

        A CLI-bootstrapped workbench (id "cli") never has a matching entry --
        its label falls back to the folder's own name rather than a
        fabricated project id.
        """
        matched = next(
            (e for e in projects.load(self.projects_path) if e["id"] == self.active_id),
            None,
        )
        if matched is None:
            return None, folder_name
        return matched["id"], matched["label"]


def _counting(folder: Path, on_progress: Progress | None) -> Progress | None:
    """The pick stage reports ``(measured, runs)``; the page wants
    ``(measured, total)``. Listing the folder first gives the total -- a
    directory read, cheap next to hashing every frame."""
    if on_progress is None:
        return None
    total = len(find_images(folder))

    def report(measured: int, _runs: int) -> None:
        on_progress(measured, total)

    return report
