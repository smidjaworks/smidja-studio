"""Other programs an image can be opened in: which are installed, and starting one on a copy.

The three it knows (Aseprite, Clip Studio Paint, Photoshop) are looked for once when the
workbench starts and again on request. None of them is usually on ``PATH``, so the search is
the Windows registry's App Paths, ``PATH``, and the folders each installs into, Steam's
libraries included. A path the user sets by hand wins over what was found.

An image is opened as a *copy* in the workbench home, never the file itself: a render's file
and its cached thumbnail belong to the gallery, and a program saving over them would leave
both telling different stories. What is edited there is the user's to bring back.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import threading
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from workbench_core import write_atomic

# Copies kept in the home before the oldest are deleted.
KEEP_COPIES = 50


@dataclass(frozen=True)
class EditorSpec:
    id: str
    name: str
    exe: str
    # Globs under a Program Files style root, newest version last once sorted.
    globs: tuple[str, ...]
    # Folders under a Steam library's ``steamapps/common``.
    steam: tuple[str, ...] = ()


SPECS: tuple[EditorSpec, ...] = (
    EditorSpec(
        "aseprite", "Aseprite", "Aseprite.exe",
        ("Aseprite/Aseprite.exe", "Aseprite*/Aseprite.exe"), steam=("Aseprite",),
    ),
    EditorSpec(
        "clip-studio-paint", "Clip Studio Paint", "CLIPStudioPaint.exe",
        (
            "CELSYS/CLIP STUDIO*/CLIP STUDIO PAINT/CLIPStudioPaint.exe",
            "CELSYS/CLIP STUDIO PAINT/CLIPStudioPaint.exe",
            "CLIP STUDIO PAINT/CLIPStudioPaint.exe",
        ),
    ),
    EditorSpec(
        "photoshop", "Photoshop", "Photoshop.exe",
        ("Adobe/Adobe Photoshop*/Photoshop.exe", "Adobe/Photoshop*/Photoshop.exe"),
    ),
)
BY_ID = {spec.id: spec for spec in SPECS}

Finder = Callable[[], "dict[str, Path]"]
Launcher = Callable[[list[str]], None]


def _roots(env: dict) -> list[Path]:
    roots = []
    for name in ("ProgramFiles", "ProgramW6432", "ProgramFiles(x86)"):
        if env.get(name):
            roots.append(Path(env[name]))
    if env.get("LOCALAPPDATA"):
        roots.append(Path(env["LOCALAPPDATA"]) / "Programs")
    return roots


def _steam_commons(roots: list[Path]) -> list[Path]:
    """Every ``steamapps/common`` folder: the default install and the libraries it lists."""
    libraries: list[Path] = []
    for root in roots:
        steam = root / "Steam"
        libraries.append(steam)
        try:
            text = (steam / "steamapps" / "libraryfolders.vdf").read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for found in re.findall(r'"path"\s+"([^"]+)"', text):
            libraries.append(Path(found.replace("\\\\", "\\")))
    return [lib / "steamapps" / "common" for lib in libraries]


def _app_path(exe: str) -> Path | None:
    """The path Windows recorded for ``exe`` when it was installed, if it did."""
    if sys.platform != "win32":
        return None
    import winreg

    key = rf"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\{exe}"
    for hive in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
        try:
            with winreg.OpenKey(hive, key) as opened:
                value, _ = winreg.QueryValueEx(opened, "")
        except OSError:
            continue
        path = Path(str(value).strip('"'))
        if path.is_file():
            return path
    return None


def find(spec: EditorSpec, env: dict | None = None, which=shutil.which, app_path=_app_path) -> Path | None:
    """Where ``spec`` is installed, or ``None``."""
    env = dict(os.environ if env is None else env)
    recorded = app_path(spec.exe)
    if recorded is not None:
        return recorded
    roots = _roots(env)
    for root in roots:
        for pattern in spec.globs:
            hits = sorted(p for p in root.glob(pattern) if p.is_file())
            if hits:
                return hits[-1]
    for common in _steam_commons(roots):
        for folder in spec.steam:
            candidate = common / folder / spec.exe
            if candidate.is_file():
                return candidate
    on_path = which(spec.exe)
    return Path(on_path) if on_path else None


def find_all() -> dict[str, Path]:
    """Every known editor that is installed, by id."""
    found = {}
    for spec in SPECS:
        path = find(spec)
        if path is not None:
            found[spec.id] = path
    return found


def launch(argv: list[str]) -> None:
    """Start a program and leave it running on its own, whatever happens to the workbench."""
    flags = 0
    if sys.platform == "win32":
        flags = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
    subprocess.Popen(
        argv, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        close_fds=True, creationflags=flags,
    )


class EditorService:
    """The editors found at startup, the user's own choices about them, and opening an image."""

    def __init__(self, path: Path, *, finder: Finder = find_all, launcher: Launcher = launch) -> None:
        self.path = Path(path)
        self.copies = self.path.with_name("opened")
        self._finder = finder
        self._launcher = launcher
        self._lock = threading.Lock()
        self._found: dict[str, Path] = {}
        self.scan()

    # What the user chose: {"paths": {id: str}, "hidden": [id]}.
    def _state(self) -> dict:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            data = {}
        if not isinstance(data, dict):
            data = {}
        paths = data.get("paths")
        hidden = data.get("hidden")
        return {
            "paths": {k: v for k, v in (paths if isinstance(paths, dict) else {}).items()
                      if k in BY_ID and isinstance(v, str)},
            "hidden": [k for k in (hidden if isinstance(hidden, list) else []) if k in BY_ID],
        }

    def _write(self, state: dict) -> None:
        write_atomic(self.path, json.dumps(state, indent=2, sort_keys=True))

    def scan(self) -> list[dict]:
        """Look again for the installed editors."""
        found = self._finder()
        with self._lock:
            self._found = {k: Path(v) for k, v in found.items() if k in BY_ID}
        return self.listing()

    def scan_one(self, editor_id: str) -> list[dict]:
        """Look again for one editor, leaving what was found for the others as it was."""
        if editor_id not in BY_ID:
            raise ValueError(f"no such editor: {editor_id}")
        found = self._finder().get(editor_id)
        with self._lock:
            if found is None:
                self._found.pop(editor_id, None)
            else:
                self._found[editor_id] = Path(found)
        return self.listing()

    def _resolve(self, editor_id: str, state: dict) -> tuple[Path | None, str | None]:
        chosen = state["paths"].get(editor_id)
        if chosen and Path(chosen).is_file():
            return Path(chosen), "set"
        found = self._found.get(editor_id)
        if found is not None and found.is_file():
            return found, "found"
        return None, None

    def listing(self) -> list[dict]:
        """Every known editor, found or not, with where it is and whether it is shown."""
        with self._lock:
            state = self._state()
            rows = []
            for spec in SPECS:
                path, source = self._resolve(spec.id, state)
                rows.append({
                    "id": spec.id,
                    "name": spec.name,
                    "found": path is not None,
                    "path": str(path) if path else None,
                    "source": source,
                    "shown": spec.id not in state["hidden"],
                    # A path set by hand that has since gone, so the page can say so.
                    "set_path": state["paths"].get(spec.id),
                })
            return rows

    def set_path(self, editor_id: str, path: str | None) -> list[dict]:
        """Use ``path`` for an editor (``None`` goes back to the one found)."""
        if editor_id not in BY_ID:
            raise ValueError(f"no such editor: {editor_id}")
        with self._lock:
            state = self._state()
            if path is None or not path.strip():
                state["paths"].pop(editor_id, None)
            else:
                chosen = Path(path.strip().strip('"'))
                if not chosen.is_file():
                    raise ValueError(f"{chosen} is not a file")
                if sys.platform == "win32" and chosen.suffix.lower() != ".exe":
                    raise ValueError(f"{chosen.name} is not a program (.exe)")
                state["paths"][editor_id] = str(chosen)
            self._write(state)
        return self.listing()

    def set_shown(self, editor_id: str, shown: bool) -> list[dict]:
        if editor_id not in BY_ID:
            raise ValueError(f"no such editor: {editor_id}")
        with self._lock:
            state = self._state()
            hidden = [h for h in state["hidden"] if h != editor_id]
            if not shown:
                hidden.append(editor_id)
            state["hidden"] = hidden
            self._write(state)
        return self.listing()

    def open(self, editor_id: str, source: Path) -> dict:
        """Start an editor on a copy of ``source``; says which program and which copy."""
        spec = BY_ID.get(editor_id)
        if spec is None:
            raise ValueError(f"no such editor: {editor_id}")
        with self._lock:
            program, _ = self._resolve(editor_id, self._state())
        if program is None:
            raise ValueError(f"{spec.name} was not found; set its path in settings")
        source = Path(source)
        if not source.is_file():
            raise FileNotFoundError(str(source))
        self.copies.mkdir(parents=True, exist_ok=True)
        copy = self.copies / f"{source.stem}-{uuid.uuid4().hex[:8]}{source.suffix}"
        shutil.copy2(source, copy)
        try:
            self._launcher([str(program), str(copy)])
        except OSError as error:
            copy.unlink(missing_ok=True)
            raise OSError(f"could not start {spec.name}: {error}") from error
        self._prune()
        return {"editor": spec.name, "file": copy.name, "folder": str(self.copies)}

    def _prune(self) -> None:
        """Keep the newest copies; one an editor still holds open is left for next time."""
        try:
            copies = sorted((p for p in self.copies.iterdir() if p.is_file()), key=lambda p: p.stat().st_mtime)
        except OSError:
            return
        for old in copies[:-KEEP_COPIES]:
            try:
                old.unlink()
            except OSError:
                pass
