"""What Linux and macOS answer alike: programs on ``PATH`` only, started in the ordinary way.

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


class PosixPrograms:
    def roots(self, env: Mapping[str, str]) -> list[Path]:
        return []

    def recorded(self, exe: str) -> Path | None:
        return None

    def is_program(self, path: Path) -> bool:
        return True


class PosixProcesses:
    """All but the file manager, which each system has its own way to."""

    def launch_detached(self, command: Command) -> None:
        start(command, own_session=False)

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


class PosixInstall:
    def is_setup(self, python: Path) -> bool:
        return False

    def copies_running_from(self, folder: Path, besides: set[int]) -> list[int]:
        return []


def start(command: Command, *, own_session: bool) -> None:
    """Start ``command`` with nothing of the workbench's open in it."""
    subprocess.Popen(
        command,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        close_fds=True,
        start_new_session=own_session,
    )
