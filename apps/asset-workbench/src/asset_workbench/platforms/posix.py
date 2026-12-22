"""Linux and macOS: the file manager through ``xdg-open`` or ``open``, programs on ``PATH``.

What the server did off Windows before this package, kept as it was: no install roots, no
record of installed programs, any file can be a program, and no installed copy of the app. The
Linux answers proper (Flatpak and Steam roots, the executable bit, the Linux install) come with
Linux support (ADR 0010).
"""

from __future__ import annotations

import subprocess
from collections.abc import Mapping
from pathlib import Path

from . import Command


class Posix:
    def __init__(self, name: str) -> None:
        self.name = name

    @property
    def _mac(self) -> bool:
        return self.name == "darwin"

    def open_folder(self, folder: Path) -> None:
        # The file manager itself, not webbrowser: a console browser there would hold the request.
        _start(["open" if self._mac else "xdg-open", str(folder)], own_session=True)

    def reveal_command(self, path: Path) -> Command:
        if self._mac:
            return ["open", "-R", str(path)]
        return ["xdg-open", str(path.parent)]

    def launch_detached(self, command: Command) -> None:
        _start(command, own_session=False)

    def run_unseen(
        self, command: list[str], *, cwd: Path, env: Mapping[str, str], timeout: float
    ) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            command,
            cwd=cwd,
            env=env,
            timeout=timeout,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )

    def program_roots(self, env: Mapping[str, str]) -> list[Path]:
        return []

    def recorded_program(self, exe: str) -> Path | None:
        return None

    def is_program(self, path: Path) -> bool:
        return True

    def is_setup_install(self, python: Path) -> bool:
        return False

    def copies_running_from(self, folder: Path, besides: set[int]) -> list[int]:
        return []


def _start(command: Command, *, own_session: bool) -> None:
    subprocess.Popen(
        command,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        close_fds=True,
        start_new_session=own_session,
    )
