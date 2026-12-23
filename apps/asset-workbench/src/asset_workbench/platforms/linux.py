"""Linux: the file manager through ``xdg-open``, which shows a file's folder, not the file."""

from __future__ import annotations

from pathlib import Path

from . import Command
from .posix import PosixProcesses, start


class LinuxProcesses(PosixProcesses):
    def open_folder(self, folder: Path) -> None:
        # The file manager itself, not webbrowser: a console browser there would hold the request.
        start(["xdg-open", str(folder)], own_session=True)

    def reveal_command(self, path: Path) -> Command:
        return ["xdg-open", str(path.parent)]
