"""What the server asks of the operating system about programs, behind three small interfaces
(ADR 0010, ADR 0011).

``current()`` is the platform this runs on, with one adapter per question it is asked:

- ``programs``: which picture programs there are, where they are installed and what counts as one;
- ``processes``: showing a folder or a file in the system's file manager, starting a program that
  outlives the workbench, running one unseen;
- ``install``: how the installed app is laid out (the setup's bundled Python, the other copies
  running from its folder).

Each system answers them in its own module: ``windows``, ``linux`` and ``mac``, the last two over
what they share in ``posix``. What systems differ in about files and paths is not here but in
workbench-fs, which the libs ask too.

Nothing outside this package asks which system it runs on (``sys.platform``, ``os.name``) or
calls a system's own API: ``tests/core/test_platforms.py`` holds that. A module that
needs one of these asks ``current()``; a test hands in the platform it means, so the Windows
answers are checked on Linux too, and the other way round.
"""

from __future__ import annotations

import subprocess
import sys
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from functools import cache
from pathlib import Path
from typing import Protocol

from .beside import Beside

# A command as its words, or (Windows only) one command line said as it is.
Command = list[str] | str


class Stopped(Exception):
    """A command killed because nobody waits for what it prints any more."""


def waited_for() -> bool:
    """That nobody has left: what a command runs by when its caller does not say."""
    return False


@dataclass(frozen=True)
class Installed:
    """How one program is installed on a system."""

    # Its file's names, the likeliest first; a glob may be one.
    names: tuple[str, ...]
    # Folder globs under a root, "" for the root itself; one that names a file (its ending is one
    # of ``Programs.endings``) is the program's whole path.
    folders: tuple[str, ...] = ()
    # Folders under a Steam library's ``steamapps/common``.
    steam: tuple[str, ...] = ()


@dataclass(frozen=True)
class Example:
    """A program and its folders as they would be here, for the starter ``editors.yaml``."""

    tools: str
    name: str
    file: str
    folder: str
    mark: str
    opens: tuple[str, ...] = field(default=("png", "jpg", "psd"))


class Programs(Protocol):
    """The programs installed on this system."""

    # The picture programs there are for this system, by the id the app knows them by
    # (features/core/editors.py says what each opens).
    known: Mapping[str, Installed]
    # What a program's file name ends in here, without the dot; none where it may be anything.
    endings: tuple[str, ...]
    # The command a shell here answers a program's path to, given its name.
    look_up: str
    example: Example

    def roots(self, env: Mapping[str, str]) -> list[Path]:
        """The folders programs are installed under, read from ``env`` (names upper-cased)."""
        ...

    def steam(self, env: Mapping[str, str]) -> list[Path]:
        """Where Steam may be installed, read from ``env`` as ``roots`` is."""
        ...

    def recorded(self, exe: str) -> Path | None:
        """Where the system recorded ``exe`` when it was installed, if it keeps such a record."""
        ...

    def is_program(self, path: Path) -> bool:
        """Whether an existing file ``path`` can be a program the user picked."""
        ...

    def can_start(self, path: Path) -> bool:
        """Whether the system would start the existing file ``path`` at all."""
        ...

    def python_in(self, environment: Path) -> Path:
        """Where the virtual environment in ``environment`` has its interpreter, there or not."""
        ...


class Processes(Protocol):
    """Programs started, the file manager among them."""

    def open_folder(self, folder: Path) -> None:
        """Show ``folder`` in the system's file manager, leaving the request free at once."""
        ...

    def reveal(self, path: Path) -> None:
        """Show ``path`` in the file manager: selected where the system can, else its folder."""
        ...

    def launch_detached(self, command: Command) -> None:
        """Start a program that keeps running whatever happens to the workbench and its window."""
        ...

    def run_unseen(
        self,
        command: list[str],
        *,
        cwd: Path,
        env: Mapping[str, str],
        timeout: float,
        left: Callable[[], bool] = waited_for,
    ) -> subprocess.CompletedProcess[str]:
        """Run ``command`` to its end with no window of its own, and answer what it printed.
        Past ``timeout`` seconds it is killed: ``subprocess.TimeoutExpired``; and so it is once
        ``left()`` says nobody waits for it any more: :class:`Stopped`."""
        ...

    def run_beside(
        self, command: list[str], *, cwd: Path, env: Mapping[str, str], says: Path
    ) -> Beside:
        """Start ``command`` with no window of its own and let it run until it is stopped; what
        it prints goes to the file ``says``, written anew."""
        ...


class Install(Protocol):
    """How the installed app is laid out."""

    def is_setup(self, python: Path) -> bool:
        """Whether ``python`` is the interpreter the app's setup bundled."""
        ...

    def copies_running_from(self, folder: Path, besides: set[int]) -> list[int]:
        """The processes but ``besides`` running a program from ``folder``: another copy."""
        ...


@dataclass(frozen=True)
class Platform:
    """One operating system's adapters. ``name`` is its ``sys.platform``."""

    name: str
    programs: Programs
    processes: Processes
    install: Install


def for_name(name: str) -> Platform:
    """The platform of a ``sys.platform`` name: ``win32`` is Windows, ``darwin`` macOS, anything
    else is answered as Linux."""
    if name == "win32":
        from .windows import WindowsInstall, WindowsProcesses, WindowsPrograms

        return Platform(name, WindowsPrograms(), WindowsProcesses(), WindowsInstall())
    from .posix import PosixInstall, PosixPrograms

    if name == "darwin":
        from .mac import MacProcesses

        return Platform(name, PosixPrograms(), MacProcesses(), PosixInstall())
    from .linux import LinuxProcesses, LinuxPrograms

    return Platform(name, LinuxPrograms(), LinuxProcesses(), PosixInstall())


@cache
def current() -> Platform:
    """The platform this runs on."""
    return for_name(sys.platform)
