"""The settings behind the routes: reads, validated updates.

One settings.json on disk, answered fresh on every call -- the disk, not
memory, is the truth, so a file edited by hand between requests is
honoured without a restart.
"""

from __future__ import annotations

from pathlib import Path

from .. import settings


class SettingsService:
    """The workbench's settings, read fresh and written atomically."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def get(self) -> dict:
        return settings.load(self.path)

    def library_root(self) -> Path | None:
        """The library folder, or None when there isn't one."""
        library = self.get()["library_path"]
        return Path(library) if library else None

    def update(self, patch: dict) -> dict:
        """Fold `patch` into the settings and write the result.

        Only known keys, each validated, so a typo cannot become a setting
        nothing reads. A `ValueError` is the page's 400.
        """
        current = self.get()
        updated = dict(current)
        for key, value in patch.items():
            if key not in settings.DEFAULTS:
                raise ValueError(f"unknown setting: {key}")
            updated[key] = _validated(key, value)
        settings.save(updated, self.path)
        return updated


def _validated(key: str, value) -> object:
    if key == "library_path":
        # Empty unsets it; a path that does not exist yet is fine -- it is
        # created by the first save that copies into it -- but something
        # sitting there as a file can never be the library. Stored absolute,
        # so the index and the entries follow the folder rather than
        # wherever the server happened to be started from.
        if value is None or value == "":
            return None
        path = Path(value)
        if path.exists() and not path.is_dir():
            raise ValueError(f"library_path is not a directory: {value}")
        return str(path.resolve())
    if key == "default_output_root":
        if not isinstance(value, str) or not value.strip():
            raise ValueError("default_output_root must be a non-empty folder name")
        return value
    if key == "open_browser":
        if not isinstance(value, bool):
            raise ValueError("open_browser must be true or false")
        return value
    raise ValueError(f"unknown setting: {key}")
