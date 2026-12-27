"""Windows: Explorer, the registry's App Paths, Program Files, the setup's embeddable Python and
the desktop window's job.

The system calls (``winreg``, ``kernel32``) are imported where they are used, so this module
loads on any system and its pure answers are tested on Linux too.
"""

from __future__ import annotations

import ctypes
import os
import subprocess
from collections.abc import Callable, Mapping
from pathlib import Path

from . import Command, Example, Installed, waited_for
from .beside import Beside, start_beside
from .unseen import run_to_end

# Where Windows keeps the path a program's installer recorded for it.
APP_PATHS = r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths"


class WindowsPrograms:
    known: Mapping[str, Installed] = {
        "aseprite": Installed(("Aseprite.exe",), ("Aseprite", "Aseprite*"), steam=("Aseprite",)),
        "clip-studio-paint": Installed(
            ("CLIPStudioPaint.exe",),
            (
                "CELSYS/CLIP STUDIO*/CLIP STUDIO PAINT",
                "CELSYS/CLIP STUDIO PAINT",
                "CLIP STUDIO PAINT",
                "CELSYS/CLIP STUDIO*/CLIP STUDIO/CLIPStudio.exe",
            ),
        ),
        "photoshop": Installed(("Photoshop.exe",), ("Adobe/Adobe Photoshop*", "Adobe/Photoshop*")),
        "gimp": Installed(("gimp-*.exe",), ("GIMP*/bin", "GIMP*")),
        "krita": Installed(("krita.exe",), ("Krita*/bin", "Krita*"), steam=("Krita",)),
        "paint-net": Installed(("paintdotnet.exe",), ("paint.net", "Paint.NET*")),
    }
    endings: tuple[str, ...] = ("exe",)
    look_up: str = "where"
    example: Example = Example(
        "D:\\Tools",
        "Affinity Photo",
        "Photo.exe",
        "Affinity/Photo*",
        "Af",
        ("png", "jpg", "psd", "afphoto"),
    )

    def roots(self, env: Mapping[str, str]) -> list[Path]:
        roots = [
            Path(env[name])
            for name in ("PROGRAMFILES", "PROGRAMW6432", "PROGRAMFILES(X86)")
            if env.get(name)
        ]
        if env.get("LOCALAPPDATA"):
            roots.append(Path(env["LOCALAPPDATA"]) / "Programs")
        return roots

    def steam(self, env: Mapping[str, str]) -> list[Path]:
        return [root / "Steam" for root in self.roots(env)]

    def recorded(self, exe: str) -> Path | None:
        try:
            import winreg
        except ImportError:  # these answers asked for on another system, in a test
            return None

        for hive in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
            try:
                with winreg.OpenKey(hive, rf"{APP_PATHS}\{exe}") as opened:
                    value, _ = winreg.QueryValueEx(opened, "")
            except OSError:
                continue
            path = Path(str(value).strip('"'))
            if path.is_file():
                return path
        return None

    def is_program(self, path: Path) -> bool:
        return path.suffix.lower() == ".exe"

    def can_start(self, path: Path) -> bool:
        return True

    def python_in(self, environment: Path) -> Path:
        return environment / "Scripts" / "python.exe"


def explorer_line(path: Path) -> str:
    """What has Explorer show ``path`` selected: one command line said as it is. Explorer splits
    its own arguments on commas, so the path is always quoted (list2cmdline quotes only a space,
    and a,b.png would open Documents)."""
    return f'explorer /select,"{path}"'


class WindowsProcesses:
    def open_folder(self, folder: Path) -> None:
        os.startfile(folder)  # pyright: ignore[reportAttributeAccessIssue] -- Windows has it

    def reveal(self, path: Path) -> None:
        self.launch_detached(explorer_line(path))

    def launch_detached(self, command: Command) -> None:
        """Also out of the desktop window's job (CREATE_BREAKAWAY_FROM_JOB), so quitting the app
        does not kill an editor with unsaved work; a job that forbids leaving refuses that flag,
        and the program then starts inside it."""
        detached = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
        try:
            _start(command, detached | subprocess.CREATE_BREAKAWAY_FROM_JOB)
        except PermissionError:
            _start(command, detached)

    def run_unseen(
        self,
        command: list[str],
        *,
        cwd: Path,
        env: Mapping[str, str],
        timeout: float,
        left: Callable[[], bool] = waited_for,
    ) -> subprocess.CompletedProcess[str]:
        return run_to_end(
            command,
            cwd=cwd,
            env=env,
            timeout=timeout,
            left=left,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )

    def run_beside(
        self, command: list[str], *, cwd: Path, env: Mapping[str, str], says: Path
    ) -> Beside:
        flags = subprocess.CREATE_NO_WINDOW
        return start_beside(command, cwd=cwd, env=env, says=says, creationflags=flags)


class WindowsInstall:
    def is_setup(self, python: Path) -> bool:
        """The embeddable Python the setup bundles reads its whole path from a ``._pth``."""
        return any(python.parent.glob("python*._pth"))

    def copies_running_from(self, folder: Path, besides: set[int]) -> list[int]:
        """Every process whose exe is inside ``folder``; the setup cannot close a windowless
        pythonw, and gives up while one runs."""
        from ctypes import wintypes

        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        pids = (wintypes.DWORD * 4096)()
        got = wintypes.DWORD()
        if not kernel32.K32EnumProcesses(pids, ctypes.sizeof(pids), ctypes.byref(got)):
            return []
        inside = str(folder.resolve()).lower().rstrip("\\") + "\\"
        found = []
        for pid in pids[: got.value // ctypes.sizeof(wintypes.DWORD)]:
            if pid and pid not in besides and _image(kernel32, pid).lower().startswith(inside):
                found.append(pid)
        return found


def _image(kernel32: ctypes.WinDLL, pid: int) -> str:
    """The full path of process ``pid``'s exe, or "" when it cannot be read."""
    from ctypes import wintypes

    handle = kernel32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
    if not handle:
        return ""
    try:
        name = ctypes.create_unicode_buffer(1024)
        size = wintypes.DWORD(len(name))
        asked = kernel32.QueryFullProcessImageNameW(handle, 0, name, ctypes.byref(size))
        return name.value if asked else ""
    finally:
        kernel32.CloseHandle(handle)


def _start(command: Command, flags: int) -> None:
    subprocess.Popen(
        command,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        close_fds=True,
        creationflags=flags,
    )
