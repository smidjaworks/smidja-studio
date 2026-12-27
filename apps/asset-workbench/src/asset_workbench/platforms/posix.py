"""What Linux and macOS answer alike: programs on ``PATH`` only, started in the ordinary way.

No record of installed programs is kept here, a program is a file marked as one (the executable
bit), and there is no installed copy of the app yet (ADR 0010).
"""

from __future__ import annotations

import os
import subprocess
from collections.abc import Callable, Mapping
from pathlib import Path

from . import Command, Example, Installed, waited_for
from .beside import Beside, start_beside
from .unseen import run_to_end


class PosixPrograms:
    known: Mapping[str, Installed] = {
        "aseprite": Installed(("aseprite",)),
        "gimp": Installed(("gimp",)),
        "krita": Installed(("krita",)),
    }
    endings: tuple[str, ...] = ()
    look_up: str = "command -v"
    example: Example = Example(
        "~/Apps",
        "LibreSprite",
        "libresprite",
        "/opt/libresprite",
        "Ls",
        ("png", "gif", "ase", "aseprite"),
    )

    def roots(self, env: Mapping[str, str]) -> list[Path]:
        return []

    def steam(self, env: Mapping[str, str]) -> list[Path]:
        return []

    def recorded(self, exe: str) -> Path | None:
        return None

    def is_program(self, path: Path) -> bool:
        return self.can_start(path)

    def can_start(self, path: Path) -> bool:
        return os.access(path, os.X_OK)

    def python_in(self, environment: Path) -> Path:
        return environment / "bin" / "python"


class PosixProcesses:
    """All but the file manager, which each system has its own way to."""

    def launch_detached(self, command: Command) -> None:
        # A session of its own: the window ends the server's whole process group as it quits, and
        # an editor with unsaved work must not go with it.
        start(command, own_session=True)

    def run_unseen(
        self,
        command: list[str],
        *,
        cwd: Path,
        env: Mapping[str, str],
        timeout: float,
        left: Callable[[], bool] = waited_for,
    ) -> subprocess.CompletedProcess[str]:
        return run_to_end(command, cwd=cwd, env=env, timeout=timeout, left=left)

    def run_beside(
        self, command: list[str], *, cwd: Path, env: Mapping[str, str], says: Path
    ) -> Beside:
        return start_beside(command, cwd=cwd, env=env, says=says)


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
