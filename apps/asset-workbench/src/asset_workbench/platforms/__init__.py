"""What the server asks of the operating system, behind one interface (ADR 0010).

Showing a folder or a file in the system's file manager, starting a program that outlives the
workbench, where programs are installed and what counts as one, and how the installed app is laid
out (the setup's bundled Python, the other copies running from its folder). Each operating system
answers them in its own module, ``windows`` or ``posix``; ``current()`` is the one this runs on.

Nothing outside this package asks which system it runs on (``sys.platform``, ``os.name``) or
calls a system's own API: ``tests/core/test_platforms_boundary.py`` holds that. A module that
needs one of these asks ``current()``; a test hands in the platform it means, so the Windows
answers are checked on Linux too, and the other way round.
"""

from __future__ import annotations

import subprocess
import sys
from collections.abc import Mapping
from functools import cache
from pathlib import Path
from typing import Protocol

# A command as its words, or (Windows only) one command line said as it is.
Command = list[str] | str


class Platform(Protocol):
    """One operating system's answers. ``name`` is its ``sys.platform``."""

    name: str

    def open_folder(self, folder: Path) -> None:
        """Show ``folder`` in the system's file manager, leaving the request free at once."""
        ...

    def reveal_command(self, path: Path) -> Command:
        """What shows ``path`` in the file manager: selected where the system can, else its folder."""
        ...

    def launch_detached(self, command: Command) -> None:
        """Start a program that keeps running whatever happens to the workbench and its window."""
        ...

    def run_unseen(
        self, command: list[str], *, cwd: Path, env: Mapping[str, str], timeout: float
    ) -> subprocess.CompletedProcess[str]:
        """Run ``command`` to its end with no window of its own, and answer what it printed.
        Past ``timeout`` seconds it is killed: ``subprocess.TimeoutExpired``."""
        ...

    def program_roots(self, env: Mapping[str, str]) -> list[Path]:
        """The folders programs are installed under, read from ``env`` (names upper-cased)."""
        ...

    def recorded_program(self, exe: str) -> Path | None:
        """Where the system recorded ``exe`` when it was installed, if it keeps such a record."""
        ...

    def is_program(self, path: Path) -> bool:
        """Whether an existing file ``path`` can be a program the user picked."""
        ...

    def is_setup_install(self, python: Path) -> bool:
        """Whether ``python`` is the interpreter the app's setup bundled."""
        ...

    def copies_running_from(self, folder: Path, besides: set[int]) -> list[int]:
        """The processes but ``besides`` running a program from ``folder``: another copy."""
        ...


def for_name(name: str) -> Platform:
    """The platform of a ``sys.platform`` name: ``win32`` is Windows, anything else POSIX."""
    if name == "win32":
        from .windows import Windows

        return Windows()
    from .posix import Posix

    return Posix(name)


@cache
def current() -> Platform:
    """The platform this runs on."""
    return for_name(sys.platform)
