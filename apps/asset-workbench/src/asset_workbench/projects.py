"""The persisted projects list: the workspace folders the user has added.

Pure data in, data out, written atomically. A project is a folder its
generated prompts and renders live under; opening one is cheap, so the list
only remembers where they are, not their contents.

Its folders are kept as ``stored_paths`` keeps a path: the game's own folder absolute with forward
slashes, its work root from that folder and its output root (and the frames it was opened on) from
the work root when inside it. ``load`` answers them as this system's paths, ``save`` keeps them so.
"""

from __future__ import annotations

import uuid
from collections.abc import Mapping
from pathlib import Path

from workbench_core.jsonstore import JsonFile

from . import clock, godot_project
from .stored_paths import from_stored, to_stored


def default_path() -> Path:
    from . import settings

    return settings.home() / "projects.json"


def make_entry(
    folder: Path,
    *,
    label: str | None = None,
    output_root: Path | None = None,
) -> dict:
    folder = folder.resolve()
    # A Godot project keeps the game's work in smidja/ inside it (ADR 0006); any other folder
    # is its own work root. Decided once, when the game is listed: a game listed before keeps
    # its work where it is, even once its folder holds a project.
    work = godot_project.work_root(folder)
    entry = {
        "id": uuid.uuid4().hex[:8],
        "path": str(folder),
        # A drive root or trailing-slash path has no final segment, so
        # ``folder.name`` is empty; fall back to the path so a tab is never blank.
        "label": label or folder.name or str(folder),
        # Where the build half writes (picked, cutouts, sheets, anims); older
        # entries have none and read as <work root>/out.
        "output_root": str(output_root.resolve()) if output_root else str(work / "out"),
        "created": clock.now(),
        "last_opened": None,
    }
    if work != folder:
        entry["godot"] = True
        entry["work_root"] = str(work)
    return entry


def work_root(entry: Mapping[str, object]) -> Path:
    """Where a listed game keeps its work (renders, frames, out, pipelines, its state): its
    ``work_root`` in a Godot project, else its folder."""
    return Path(str(entry.get("work_root") or entry["path"]))


def is_godot(entry: Mapping[str, object]) -> bool:
    """Whether a listed game lives in a Godot project, its work in ``smidja/``."""
    return entry.get("godot") is True and bool(entry.get("work_root"))


def load(path: Path) -> list[dict]:
    data = JsonFile(path, list).read()
    # A hand-edited entry missing its id or path cannot be opened or listed;
    # skip it here rather than let every reader trip over it as a KeyError.
    return [
        _read_paths(e) for e in data if isinstance(e, dict) and _text(e, "id") and _text(e, "path")
    ]


def _text(entry: Mapping[str, object], key: str) -> bool:
    return isinstance(entry.get(key), str) and bool(entry[key])


def save(entries: list[dict], path: Path) -> None:
    JsonFile(path, list).write([_kept_paths(e) for e in entries])


# An entry's folders below its own, each with the field of the folder it is kept from.
_INNER = (("work_root", "path"), ("output_root", "work_root"), ("frames", "work_root"))


def _read_paths(entry: Mapping[str, object]) -> dict[str, object]:
    """``entry`` with its folders as this system's paths (an old entry's native ones too)."""
    found = {**entry, "path": str(from_stored(str(entry["path"])))}
    for field, base in _INNER:
        if _text(found, field):
            folder = from_stored(str(found[field]), str(found.get(base) or found["path"]))
            found[field] = str(folder)
    return found


def _kept_paths(entry: Mapping[str, object]) -> dict[str, object]:
    """``entry`` with its folders as the list keeps them (``stored_paths``)."""
    kept = {**entry, "path": to_stored(str(entry["path"]))}
    for field, base in _INNER:
        if _text(entry, field):
            kept[field] = to_stored(str(entry[field]), str(entry.get(base) or entry["path"]))
    return kept


def touch(entry: dict) -> dict:
    entry["last_opened"] = clock.now()
    return entry
