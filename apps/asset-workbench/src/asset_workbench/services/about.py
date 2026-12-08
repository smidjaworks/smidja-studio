"""Settings › about: everything a bug report needs, read from this computer and sent nowhere.

The version and how it was installed (and the checkout's branch and commit when it runs from
one), the Python it runs on, the OS, the home and its log folder with their sizes, the open
game's catalog file, and what the workbench talks to (the ComfyUI host and the LLM connection in
use). Whether ComfyUI answers is the page's to say: it asks ``/comfy/health`` already.

``open_folder`` shows a folder in the system's file browser, for the section's *open the log
folder* and *open the data folder* and for the tray's *open the data folder* (desktop.py).
"""

from __future__ import annotations

import os
import platform
import subprocess
import sys
import time
from collections.abc import Mapping
from pathlib import Path
from typing import Literal, TypedDict
from urllib.parse import urlsplit, urlunsplit

from .. import providers, saved_connections
from . import updates

LOGS = "logs"
# The folders the page may ask to be shown, by name: never a path from a request.
Folder = Literal["home", "logs"]


class AboutPython(TypedDict):
    version: str
    # The Windows setup's own Python, not one installed on the computer.
    embedded: bool
    executable: str


class AboutServer(TypedDict):
    address: str
    # When this server started, in seconds since the epoch, and for how long it has run.
    started_at: float
    uptime_seconds: int


class AboutComfy(TypedDict):
    name: str
    url: str


class AboutLlm(TypedDict):
    name: str
    provider: str
    model: str


class AboutFile(TypedDict):
    path: str
    # Null while the file or folder is not there yet.
    bytes: int | None


class AboutAnswer(TypedDict):
    version: str
    install: str
    git: str | None
    python: AboutPython
    platform: str
    home: str
    server: AboutServer
    comfy: AboutComfy
    llm: AboutLlm
    catalog: AboutFile
    logs: AboutFile


class Opened(TypedDict):
    ok: bool


def logs_folder(home: Path) -> Path:
    return home / LOGS


def _git_dir(checkout: Path) -> Path:
    """The checkout's git folder; a worktree's ``.git`` is a file naming it."""
    dot_git = checkout / ".git"
    if dot_git.is_file():
        named = dot_git.read_text(encoding="utf-8").partition("gitdir:")[2].strip()
        return (checkout / named).resolve()
    return dot_git


def _ref_commit(git_dir: Path, ref: str) -> str:
    """The commit a ref names, from its file or the packed refs, in the shared folder too."""
    common = git_dir / "commondir"
    folders = [git_dir]
    if common.is_file():
        folders.append((git_dir / common.read_text(encoding="utf-8").strip()).resolve())
    for folder in folders:
        loose = folder / ref
        if loose.is_file():
            return loose.read_text(encoding="utf-8").strip()
        packed = folder / "packed-refs"
        if packed.is_file():
            for line in packed.read_text(encoding="utf-8").splitlines():
                if line.endswith(" " + ref):
                    return line.split(" ", 1)[0]
    return ""


def git_ref(checkout: Path | None) -> str | None:
    """``branch abc12345`` of the checkout this runs from (the commit alone when detached),
    read from its files, or None when it is not a checkout or cannot be read."""
    if checkout is None:
        return None
    try:
        git_dir = _git_dir(checkout)
        head = (git_dir / "HEAD").read_text(encoding="utf-8").strip()
        if not head.startswith("ref: "):
            return head[:8] or None
        ref = head[len("ref: ") :]
        commit = _ref_commit(git_dir, ref)[:8]
        return " ".join(part for part in (ref.removeprefix("refs/heads/"), commit) if part)
    except (OSError, UnicodeDecodeError):
        return None


def size_of(path: Path) -> int | None:
    """A file's size, or everything in a folder added up; None when it is not there."""
    try:
        if path.is_file():
            return path.stat().st_size
        if path.is_dir():
            return sum(each.stat().st_size for each in path.rglob("*") if each.is_file())
    except OSError:
        return None
    return None


def shareable_url(url: str) -> str:
    """``url`` fit for a bug report pasted in public: no user, password, query or fragment."""
    parts = urlsplit(url)
    host = parts.netloc.rpartition("@")[2]
    return urlunsplit((parts.scheme, host, parts.path, "", ""))


def catalog_size(catalog: Path) -> int | None:
    """The catalog with its write-ahead log: what was written since the last checkpoint is there."""
    size = size_of(catalog)
    if size is None:
        return None
    return size + sum(
        size_of(catalog.with_name(catalog.name + end)) or 0 for end in ("-wal", "-shm")
    )


def _comfy(settings: Mapping[str, object]) -> AboutComfy:
    url = shareable_url(str(settings["comfy_host"]))
    chosen = settings.get(saved_connections.HOST_IN_USE)
    found = next((h for h in saved_connections.hosts(settings) if h["id"] == chosen), None)
    return {"name": found["name"] if found else saved_connections.host_name(url), "url": url}


def _llm(settings: Mapping[str, object]) -> AboutLlm:
    provider = str(settings["llm_provider"])
    chosen = settings.get(saved_connections.CONNECTION_IN_USE)
    listed = saved_connections.connections(settings)
    found = next((c for c in listed if c["id"] == chosen), None)
    name = found["name"] if found else providers.label_of(provider) or provider
    return {"name": name, "provider": provider, "model": str(settings["llm_model"])}


def about(
    *,
    home: Path,
    settings: Mapping[str, object],
    catalog: Path,
    address: str,
    started_at: float,
) -> AboutAnswer:
    install = updates.install_kind()
    logs = logs_folder(home)
    return {
        "version": updates.current_version(),
        "install": install,
        "git": git_ref(updates.checkout()) if install == "source" else None,
        "python": {
            "version": platform.python_version(),
            "embedded": install == "setup",
            "executable": sys.executable,
        },
        "platform": platform.platform(),
        "home": str(home),
        "server": {
            "address": address,
            "started_at": started_at,
            "uptime_seconds": max(0, int(time.time() - started_at)),
        },
        "comfy": _comfy(settings),
        "llm": _llm(settings),
        "catalog": {"path": str(catalog), "bytes": catalog_size(catalog)},
        "logs": {"path": str(logs), "bytes": size_of(logs)},
    }


def open_folder(folder: Path) -> None:
    """Show ``folder`` in the system's file browser (made first, so a log folder not written yet
    still opens)."""
    folder.mkdir(parents=True, exist_ok=True)
    if hasattr(os, "startfile"):  # Windows
        os.startfile(folder)
        return
    # The file manager itself, not webbrowser: a console browser there would hold the request.
    opener = "open" if sys.platform == "darwin" else "xdg-open"
    subprocess.Popen(
        [opener, str(folder)],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
