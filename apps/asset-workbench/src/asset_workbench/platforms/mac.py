"""macOS: the Finder through ``open``, which can select a file."""

from __future__ import annotations

from pathlib import Path

from .posix import PosixProcesses, start


class MacProcesses(PosixProcesses):
    def open_folder(self, folder: Path) -> None:
        start(["open", str(folder)], own_session=True)

    def reveal(self, path: Path) -> None:
        start(["open", "-R", str(path)], own_session=True)
