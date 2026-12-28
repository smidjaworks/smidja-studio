"""A game whose folder is a Godot project (ADR 0006): its work under ``<project>/smidja/``.

A folder holding ``project.godot`` is a Godot project. A game opened on one keeps everything
the workbench makes (renders, frames, the build output, its pipelines and ``.asset-workbench/``)
in ``smidja/`` inside it, with a ``.gdignore`` so Godot neither imports nor lists any of it;
what the game loads is written by sync into the project's art folder (``art/`` by default, read
in the game as ``res://art/``). Any other folder is the game's work root itself, as before.

Pure files in, files out: reading ``project.godot``'s name and version, writing ``.gdignore``
and the ``.gitignore`` lines. Which games are Godot games is the projects list's
(``projects.make_entry``).
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import TypedDict

from export_godot import PROJECT_FILE, is_project

from .projectdir import project_file

# The folder inside a Godot project that holds the game's work.
WORK_DIR = "smidja"
GDIGNORE = ".gdignore"
GITIGNORE = ".gitignore"
# What sync writes into the project by default, as a path under it.
ART_DEFAULT = "art"
# The work's big folders, kept out of git when the person ticks it on open.
GIT_IGNORED = (f"{WORK_DIR}/renders/", f"{WORK_DIR}/frames/", f"{WORK_DIR}/out/")
# What moves into smidja/ when a game made before goes into a Godot project, in this order.
MOVED = (
    "renders",
    "frames",
    "out",
    "pipelines",
    "references",
    "voices",
    "sound-takes",
    ".asset-workbench",
)

_NAME = re.compile(r'^\s*config/name\s*=\s*"((?:[^"\\]|\\.)*)"', re.MULTILINE)
_FEATURES = re.compile(r"^\s*config/features\s*=\s*PackedStringArray\(([^)]*)\)", re.MULTILINE)
_VERSION = re.compile(r'"(\d+\.\d+(?:\.\d+)?)"')
# An art folder: path parts of letters, digits, ``_``, ``-`` and ``.`` (not only dots).
_PART = re.compile(r"^(?!\.+$)[A-Za-z0-9_.-]+$")


class ProjectFacts(TypedDict):
    """What ``project.godot`` says of the project: its name and the Godot it was made with."""

    name: str | None
    version: str | None


def holds_project(folder: str | Path) -> bool:
    """Whether ``folder`` is a Godot project's folder (it holds ``project.godot``)."""
    return is_project(Path(folder))


def project_of(folder: str | Path) -> Path:
    """The folder a game is opened on: a project's ``smidja/`` opened by hand is its project."""
    here = Path(folder)
    if here.name == WORK_DIR and holds_project(here.parent):
        return here.parent
    return here


def work_root(folder: str | Path) -> Path:
    """Where a new game opened on ``folder`` keeps its work: ``smidja/`` in a Godot project."""
    here = Path(folder)
    return here / WORK_DIR if holds_project(here) else here


def facts(folder: str | Path) -> ProjectFacts:
    """The project's name (``config/name``) and Godot version (the first number of
    ``config/features``, ``4.3``), each None when ``project.godot`` does not say it."""
    try:
        text = (Path(folder) / PROJECT_FILE).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return {"name": None, "version": None}
    name = _NAME.search(text)
    features = _FEATURES.search(text)
    version = _VERSION.search(features.group(1)) if features else None
    return {
        "name": name.group(1).replace('\\"', '"') if name else None,
        "version": version.group(1) if version else None,
    }


def prepare(work: str | Path) -> None:
    """Make the work folder with its ``.gdignore``, so Godot skips everything under it."""
    folder = Path(work)
    folder.mkdir(parents=True, exist_ok=True)
    marker = folder / GDIGNORE
    if not marker.exists():
        marker.write_bytes(b"")


def git_missing(project: str | Path) -> list[str]:
    """The lines of ``GIT_IGNORED`` the project's ``.gitignore`` does not have yet."""
    try:
        text = (Path(project) / GITIGNORE).read_text(encoding="utf-8", errors="replace")
    except OSError:
        text = ""
    held = {line.strip() for line in text.splitlines()}
    return [line for line in GIT_IGNORED if line not in held and line.rstrip("/") not in held]


def ignore_in_git(project: str | Path) -> list[str]:
    """Add the missing ``GIT_IGNORED`` lines to the end of the project's ``.gitignore`` (made
    when there is none); nothing else in it is touched. Answers the lines added."""
    missing = git_missing(project)
    if not missing:
        return []
    path = Path(project) / GITIGNORE
    before = path.read_bytes() if path.is_file() else b""
    lead = b"\n" if before and not before.endswith(b"\n") else b""
    with path.open("ab") as out:
        out.write(lead + "".join(f"{line}\n" for line in missing).encode("utf-8"))
    return missing


def check_art(art: str) -> str | None:
    """The art folder as kept (``art``, ``assets/art``): parts joined by ``/``, none of them
    ``..``, not the work folder; None when ``art`` is not such a path."""
    text = art.strip().removeprefix("res://").strip("/").replace("\\", "/")
    parts = [p for p in text.split("/") if p]
    if not parts or not all(_PART.match(p) for p in parts) or parts[0] == WORK_DIR:
        return None
    return "/".join(parts)


def art_of(work: str | Path) -> str:
    """The game's art folder under its project, as kept in its ``godot.json`` (``art``)."""
    art = project_file(work, "godot").read().get("art")
    return (check_art(art) if isinstance(art, str) else None) or ART_DEFAULT


def reference(path: str) -> str:
    """How the game names a path under the project: ``res://`` and the path."""
    return "res://" + path.strip("/") + ("/" if path.endswith("/") else "")
