"""Move a game made before into a Godot project (ADR 0006; canvas 2026-11-21, 5A).

A game listed before it lived in a Godot project keeps its work in its own folder. Moving it in
takes that work (``godot_project.MOVED``: renders, frames, out, pipelines and .asset-workbench)
into ``<project>/smidja/``, writes the .gdignore there, and points the game's entry at the
project: from then on it opens as a Godot game. The project may be the game's own folder, once
it holds a project.godot.

Paths the game kept to itself follow: every text in its catalog (frame-set links, the history,
the library's records, saved prompts) and in the JSON files moved that names the old work folder
names the new one; the home's catalog too (the activity it counts). Nothing outside the game is
touched: a footage folder, the library folder and another game's files stay where they are.
"""

from __future__ import annotations

import json
import re
import shutil
from collections.abc import Callable
from pathlib import Path
from typing import TypedDict

from sqlalchemy import Connection, text

from sprite_workbench.web.errors import Exists, Invalid, Missing
from workbench_core.jsonstore import write_atomic_bytes

from .. import godot_project, projects, settings
from ..projectdir import DIRNAME
from . import catalog_database, set_admin
from .registry import Registry


class Moving(TypedDict):
    """One folder that moves: its name, where it is and where it goes, and its size."""

    name: str
    path: str
    to: str
    bytes: int


class MovePlan(TypedDict):
    """What a move would do: the project, the work folder it moves into, each folder that moves."""

    project: str
    name: str | None
    version: str | None
    work: str
    moves: list[Moving]
    bytes: int


def _entry(registry: Registry, entry_id: str) -> dict[str, object]:
    entry = registry.entry(entry_id)
    if entry is None:
        raise Missing("project.missing", "no project {id}", id=entry_id)
    if projects.is_godot(entry):
        raise Invalid(
            "godot.already_in_project",
            "this game is in a Godot project already: {path}",
            path=entry["path"],
        )
    return entry


def _project(folder: str) -> Path:
    """The chosen folder, which must hold project.godot."""
    chosen = Path(folder.strip()).expanduser()
    if not folder.strip() or not godot_project.holds_project(chosen):
        raise Invalid(
            "export.not_engine_project",
            "{path} is not a {engine} project's folder",
            path=chosen,
            engine="Godot",
        )
    return chosen.resolve()


def _moves(old: Path, work: Path) -> list[Moving]:
    found: list[Moving] = []
    for name in godot_project.MOVED:
        path = old / name
        if path.exists():
            found.append(
                {
                    "name": name,
                    "path": str(path),
                    "to": str(work / name),
                    "bytes": set_admin.path_bytes(path),
                }
            )
    return found


def _check_free(work: Path, moves: list[Moving]) -> None:
    """Refuse a work folder that holds a game already, or anything a move would land on."""
    taken = (work / DIRNAME).exists() or any(Path(m["to"]).exists() for m in moves)
    if taken:
        raise Exists("godot.work_taken", "{path} holds a game already", path=work)


def plan(registry: Registry, entry_id: str, folder: str) -> MovePlan:
    """What moving the game into the project in ``folder`` would move. Moves nothing."""
    entry = _entry(registry, entry_id)
    project = _project(folder)
    old = projects.work_root(entry)
    work = project / godot_project.WORK_DIR
    moves = _moves(old, work)
    _check_free(work, moves)
    facts = godot_project.facts(project)
    return {
        "project": str(project),
        "name": facts["name"],
        "version": facts["version"],
        "work": str(work),
        "moves": moves,
        "bytes": sum(m["bytes"] for m in moves),
    }


def move(registry: Registry, entry_id: str, folder: str) -> dict[str, object]:
    """Move the game's work into the project's smidja/ and list it as a Godot game. Refused while
    a render or a job runs in it (``busy``), when the folder is no Godot project, and when its
    smidja/ holds a game already. The answer is the game's entry, to open again."""
    planned = plan(registry, entry_id, folder)
    entry = _entry(registry, entry_id)
    old = projects.work_root(entry)
    work = Path(planned["work"])
    output = Path(str(entry.get("output_root") or old / "out"))
    fields: dict[str, object] = {
        "path": planned["project"],
        "godot": True,
        "work_root": str(work),
        "output_root": str(work / "out") if _same(output, old / "out") else str(output),
    }

    def carry() -> None:
        catalog_database.release(old / DIRNAME / catalog_database.FILENAME)
        godot_project.prepare(work)
        for one in planned["moves"]:
            shutil.move(one["path"], one["to"])
        renamed = renamer(old, work)
        for name in ("frames", "out", DIRNAME):
            rewrite_files(work / name, renamed)
        for db in (
            catalog_database.for_project(work),
            catalog_database.shared(settings.home() / catalog_database.FILENAME),
        ):
            if db.exists():
                rewrite_catalog(db, renamed)

    return registry.relocate(entry_id, fields, carry)


def _same(a: Path, b: Path) -> bool:
    return a.expanduser().resolve() == b.expanduser().resolve()


def _forms(path: Path) -> list[str]:
    """The ways a path is written in the files: as it is, with forward slashes, JSON-escaped."""
    plain = str(path)
    return [plain, path.as_posix(), json.dumps(plain)[1:-1]]


def _written(text: str) -> list[str]:
    """A path's text as either system may have written it: with forward slashes, with
    backslashes, and that JSON-escaped (a game made on Windows, read on Linux, or the other way)."""
    forward = text.replace("\\", "/")
    back = forward.replace("/", "\\")
    return [forward, back, json.dumps(back)[1:-1]]


class Renamer:
    """``rename(text)``: every path under ``old`` in ``text`` under ``new``, in each way it is
    written; a longer folder name that begins the same (``knight-2``) is left. A form this system
    writes keeps its own form; one only another system writes (``old`` made elsewhere) becomes
    ``new`` with forward slashes, which every system reads. One pass, so a ``new`` inside ``old``
    is never renamed twice, and a path is matched only where it begins (never inside another
    path). ``count`` is how many paths it renamed so far."""

    def __init__(self, old: Path, new: Path) -> None:
        pairs = list(zip(_forms(old.resolve()), _forms(new.resolve()), strict=True))
        pairs += list(zip(_forms(old), _forms(new), strict=True))
        pairs += [(was, new.resolve().as_posix()) for was in _written(str(old))]
        self._to: dict[str, str] = {}
        for was, now in pairs:
            self._to.setdefault(was, now)
        longest = sorted(self._to, key=len, reverse=True)
        self._pattern = re.compile(
            r"(?<![\w.:\\/-])(" + "|".join(re.escape(was) for was in longest) + r")(?=[\\/\"']|$)"
        )
        self.count = 0

    def __call__(self, value: str) -> str:
        after, found = self._pattern.subn(lambda hit: self._to[hit.group(1)], value)
        self.count += found
        return after


def renamer(old: Path, new: Path) -> Renamer:
    """A ``Renamer`` from ``old`` to ``new``."""
    return Renamer(old, new)


def rewrite_files(folder: Path, rename: Callable[[str], str]) -> None:
    """Each JSON file under ``folder`` that names the old folder, written again."""
    for file in folder.rglob("*.json") if folder.is_dir() else []:
        try:
            before = file.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        after = rename(before)
        if after != before:
            write_atomic_bytes(file, after.encode("utf-8"))


def rewrite_catalog(db: catalog_database.CatalogDatabase, rename: Callable[[str], str]) -> int:
    """Every text in ``db`` that names the old work folder, renamed. Answers how many changed."""
    changed = 0
    with db.writing() as session:
        connection = session.connection()
        tables = connection.execute(
            text("SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'")
        ).all()
        for (table,) in tables:
            columns = connection.execute(text(f'PRAGMA table_info("{table}")')).all()
            for column in columns:
                kind = str(column[2]).upper()
                if not any(word in kind for word in ("CHAR", "TEXT", "CLOB", "JSON")):
                    continue
                changed += _rewrite_column(connection, str(table), str(column[1]), rename)
    return changed


def _rewrite_column(
    connection: Connection, table: str, column: str, rename: Callable[[str], str]
) -> int:
    rows = connection.execute(
        text(f'SELECT rowid, "{column}" FROM "{table}" WHERE "{column}" IS NOT NULL')
    ).all()
    changed = 0
    for rowid, value in rows:
        if not isinstance(value, str):
            continue
        after = rename(value)
        if after != value:
            connection.execute(
                text(f'UPDATE "{table}" SET "{column}" = :value WHERE rowid = :rowid'),
                {"value": after, "rowid": rowid},
            )
            changed += 1
    return changed
