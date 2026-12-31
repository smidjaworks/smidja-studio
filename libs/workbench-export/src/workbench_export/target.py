"""A game's folder written into without losing what was made there.

The folder is the game's: its owner edits what was written into it (a scene opened and changed in
Godot), so every file written is recorded in a ledger, ``{"files": {path: sha256}}``, and each file
is planned before it is written as one of:

- *new*: nothing is there.
- *unchanged*: the same bytes are there.
- *update*: what is there is what was written last time, so it can be written over.
- *changed*: what is there was changed since, or was never written by the workbench
  (``recorded`` false).

A write leaves a *changed* file as it is or stops (``ask``), leaves it and writes the rest
(``keep``), or writes over it (``replace``). The ledger is a dot-file, which Godot and Unity both
skip. Paths are kept inside the folder: one that climbs out is held back, never written.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Literal, TypedDict, cast

from workbench_fs import read_text_shared, write_atomic_bytes

from .files import FileSet, data_of, size_of
from .names import inside

LEDGER = ".workbench.json"
STATES = ("new", "update", "unchanged", "changed")
CONFLICTS = ("ask", "keep", "replace")


State = Literal["new", "update", "unchanged", "changed"]


class Row(TypedDict):
    """One file of a plan: its path, its size (None when not compared), what writing does."""

    path: str
    size: int | None
    state: State
    recorded: bool


class Plan(TypedDict):
    """What a write would do: the folder, a row per file, how many of each state, what is held."""

    folder: str
    rows: list[Row]
    counts: dict[str, int]
    held: list[dict[str, str]]


class Wrote(Plan):
    """A plan carried out: the paths written, and whether a changed file stopped it."""

    written: list[str]
    stopped: bool


def _hash(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class GameFolder:
    """A folder to write a ``FileSet`` into. ``ledger`` is the ledger's path under the folder: a
    part of an export may keep one beside its files, so its history goes with it."""

    def __init__(self, root: str | Path, *, ledger: str = LEDGER):
        self.root = Path(root).expanduser()
        if not self.root.is_dir():
            raise ValueError(f"{self.root} is not a folder")
        inside_root = inside(self.root, ledger)
        if inside_root is None:
            raise ValueError(f"the ledger {ledger} is outside {self.root}")
        self.ledger: Path = inside_root

    def recorded(self) -> dict[str, str]:
        """The ledger: each path written, and the hash of what was written there. Empty when there
        is none or it is no ledger; one that cannot be read now raises, since what is answered here
        is written back."""
        try:
            found = json.loads(read_text_shared(self.ledger))
        except (FileNotFoundError, NotADirectoryError, ValueError):
            return {}
        files = cast("dict[str, object]", found).get("files") if isinstance(found, dict) else None
        if not isinstance(files, dict):
            return {}
        return {
            str(path): hashed
            for path, hashed in cast("dict[object, object]", files).items()
            if isinstance(hashed, str)
        }

    def plan(self, files: FileSet, *, compare: bool = True) -> Plan:
        """What a write would do to each file, without writing: ``folder``, ``rows`` (path, size,
        state, recorded), ``counts`` per state and ``held``. ``compare=False`` plans without reading
        the new bytes, for an export that makes them only when it writes: a file that is there is
        then an *update* or *changed*, never *unchanged*, and its ``size`` is None."""
        ledger = self.recorded()
        held = [{"name": h.name, "why": h.why} for h in files.held]
        rows: list[Row] = []
        for rel in sorted(files.files, key=lambda p: (p != files.primary, p)):
            target = inside(self.root, rel)
            if target is None:
                held.append({"name": rel, "why": "outside the folder"})
                continue
            content = files.files[rel]
            state: State
            if not target.is_file():
                state = "new"
            else:
                there = _hash(target.read_bytes())
                state = (
                    "unchanged"
                    if compare and there == _hash(data_of(content))
                    else "update"
                    if ledger.get(rel) == there
                    else "changed"
                )
            rows.append(
                {
                    "path": rel,
                    "size": size_of(content) if compare else None,
                    "state": state,
                    "recorded": rel in ledger,
                }
            )
        counts = {s: sum(1 for r in rows if r["state"] == s) for s in STATES}
        return {"folder": str(self.root), "rows": rows, "counts": counts, "held": held}

    def write(self, files: FileSet, conflicts: str = "ask") -> Wrote:
        """Write the files. A *changed* one stops the write (``ask``), is left as it is (``keep``) or
        is written over (``replace``). Answers the plan, ``written`` and ``stopped``."""
        if conflicts not in CONFLICTS:
            raise ValueError(f"conflicts is one of {', '.join(CONFLICTS)}")
        answer = self.plan(files)
        if conflicts == "ask" and answer["counts"]["changed"]:
            return {**answer, "written": [], "stopped": True}
        ledger = self.recorded()
        written: list[str] = []
        try:
            for row in answer["rows"]:
                data = data_of(files.files[row["path"]])
                if row["state"] == "unchanged" or (
                    row["state"] == "changed" and conflicts == "keep"
                ):
                    if row["state"] == "unchanged":
                        ledger[row["path"]] = _hash(data)
                    continue
                # As planned: root / path would follow a `..` through a link, out of the folder.
                target = inside(self.root, row["path"])
                if target is None:
                    continue
                write_atomic_bytes(target, data)
                ledger[row["path"]] = _hash(data)
                written.append(row["path"])
        finally:
            # Kept even when a file fails halfway: what was written is the workbench's, and the
            # next write sees it as an update, not as a file changed in the game.
            write_atomic_bytes(
                self.ledger, json.dumps({"files": ledger}, indent=1, sort_keys=True).encode()
            )
        return {**answer, "written": written, "stopped": False}
