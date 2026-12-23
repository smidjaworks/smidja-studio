"""Linux: programs from Flatpak, Steam, AppImages and the usual folders, and the file manager over
the session bus."""

from __future__ import annotations

import subprocess
from collections.abc import Mapping
from pathlib import Path, PurePath
from urllib.parse import quote

from . import Installed
from .posix import PosixProcesses, PosixPrograms, start

# How long the file manager may take to answer before its folder is opened instead.
ANSWER_SECONDS = 2


class LinuxPrograms(PosixPrograms):
    # A Flatpak program is started by a file named by its application id.
    known: Mapping[str, Installed] = {
        "aseprite": Installed(
            ("aseprite",), ("", "[Aa]seprite*", "[Aa]seprite*/bin"), steam=("Aseprite",)
        ),
        "gimp": Installed(
            ("gimp", "gimp-[0-9]*", "org.gimp.GIMP", "[Gg][Ii][Mm][Pp]*.[Aa]pp[Ii]mage"),
            ("", "[Gg][Ii][Mm][Pp]*/bin"),
        ),
        "krita": Installed(
            ("krita", "org.kde.krita", "[Kk]rita*.[Aa]pp[Ii]mage"),
            ("", "[Kk]rita*", "[Kk]rita*/bin"),
            steam=("Krita",),
        ),
    }

    def roots(self, env: Mapping[str, str]) -> list[Path]:
        home = _home(env)
        return [
            home / ".local" / "bin",
            home / "bin",
            home / "Applications",
            Path("/opt"),
            home / ".local" / "share" / "flatpak" / "exports" / "bin",
            Path("/var/lib/flatpak/exports/bin"),
        ]

    def steam(self, env: Mapping[str, str]) -> list[Path]:
        home = _home(env)
        flatpak = home / ".var" / "app" / "com.valvesoftware.Steam"
        return [
            home / ".local" / "share" / "Steam",
            home / ".steam" / "steam",
            flatpak / ".local" / "share" / "Steam",
        ]


def _home(env: Mapping[str, str]) -> Path:
    return Path(env["HOME"]) if env.get("HOME") else Path.home()


class LinuxProcesses(PosixProcesses):
    def open_folder(self, folder: Path) -> None:
        # The file manager itself, not webbrowser: a console browser there would hold the request.
        start(["xdg-open", str(folder)], own_session=True)

    def reveal(self, path: Path) -> None:
        if not _show_selected(path):
            self.open_folder(path.parent)


def show_items(path: PurePath) -> list[str]:
    """What asks the desktop's file manager (Nautilus, Dolphin, Nemo, Thunar) to show ``path``
    selected. dbus-send splits a list on commas, so the address has none of its own."""
    return [
        "dbus-send",
        "--session",
        "--print-reply",
        f"--reply-timeout={ANSWER_SECONDS * 1000}",
        "--dest=org.freedesktop.FileManager1",
        "/org/freedesktop/FileManager1",
        "org.freedesktop.FileManager1.ShowItems",
        f"array:string:file://{quote(path.as_posix(), safe='/')}",
        "string:",
    ]


def _show_selected(path: Path) -> bool:
    try:
        asked = subprocess.run(
            show_items(path), capture_output=True, timeout=ANSWER_SECONDS + 1, check=False
        )
    except (OSError, subprocess.TimeoutExpired):
        return False
    return asked.returncode == 0
