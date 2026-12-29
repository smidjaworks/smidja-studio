"""What a row of a game export's plan says of itself, a sheet's or a sound's: whether it goes, why
not, and how its files stand in the game's folder; and which rows' files a write wrote."""

from __future__ import annotations

from collections.abc import Collection, Iterable, Mapping
from typing import Literal, NotRequired, TypedDict

from workbench_export import FileSet, GameFolder, Wrote

# How bad a file's state is for its row: the row says its worst file's.
_WORST = ("new", "unchanged", "update", "changed")


class PathState(TypedDict):
    path: str
    state: str
    recorded: bool


class Said(TypedDict):
    """What a row's ``state`` and ``note`` say, for the page to put in its own words: a stable
    key each (a slot's status, or why the row is held back or warned of) and the values their
    English is built from."""

    state: str
    note: NotRequired[str]
    params: dict[str, str | int]


class ToldRow(TypedDict):
    """What every row says: its ``id`` (its path under the game's folder, no ending), whether it is
    ticked (``on``), whether it can be written at all, and why not."""

    id: str
    state: str
    tone: str
    on: bool
    exportable: bool
    note: NotRequired[str]
    said: Said
    paths: NotRequired[list[PathState]]
    write: NotRequired[str]


class Skipped(TypedDict):
    id: str
    why: str


class WrittenFiles(TypedDict):
    """The files written of the sheet, or the sound, ``id``."""

    id: str
    files: list[str]


def hold_back(row: ToldRow, key: str, state: str, **params: str | int) -> None:
    row.update({"state": state, "tone": "warn", "on": False, "exportable": False})
    say(row, "state", key, params)


def say(
    row: ToldRow, part: Literal["state", "note"], key: str, params: Mapping[str, str | int]
) -> None:
    """Which of the page's sentences the row's ``state`` or ``note`` is, and its values."""
    row["said"][part] = key
    row["said"]["params"].update(params)


def claim_id(row: ToldRow, taken: dict[str, str], label: str) -> None:
    """The row's id, unless an earlier row has it: then this one is held back."""
    if row["id"] not in taken:
        taken[row["id"]] = label
        return
    owner = taken[row["id"]]
    hold_back(row, "id_taken", "id taken", owner=owner)
    row["note"] = f"{owner} already has this id"
    say(row, "note", "id_taken", {})


def plan_files(target: GameFolder, row: ToldRow, files: Iterable[str]) -> None:
    """Each of the row's files as the game's folder has it, and a ticked row's state from its worst: planned
    without making them, so a file that is there is an update or changed, never unchanged."""
    planned = target.plan(FileSet(files=dict.fromkeys(files, b"")), compare=False)
    row["paths"] = [
        {"path": r["path"], "state": r["state"], "recorded": r["recorded"]} for r in planned["rows"]
    ]
    worst = max((r["state"] for r in planned["rows"]), key=_WORST.index, default="new")
    row["write"] = worst
    if worst == "changed" and row["on"]:  # a row held back keeps saying why it is
        foreign = not all(r["recorded"] for r in planned["rows"] if r["state"] == "changed")
        row.update(
            {
                "state": "not written here" if foreign else "changed in game",
                "tone": "warn",
                "note": "already in the game's folder, not written by the workbench"
                if foreign
                else "changed in the game's folder since it was exported",
            }
        )
        key = "not_written_here" if foreign else "changed_in_game"
        say(row, "state", key, {})
        say(row, "note", key, {})


def counted(rows: Collection[ToldRow]) -> dict[str, int]:
    """How many files of the rows that go are in each state."""
    states = [f["state"] for r in rows if r["exportable"] for f in r.get("paths") or []]
    return {state: states.count(state) for state in _WORST}


def written_of(
    done: Wrote, owners: Mapping[str, str], skipped: list[Skipped]
) -> list[WrittenFiles]:
    """What a write wrote of each row, whose files ``owners`` names (a path -> the row's id); a row
    the game's folder held back, or that wrote nothing, is said in ``skipped``."""
    for held in done["held"]:
        if held["name"] in owners:
            skipped.append({"id": owners[held["name"]], "why": held["why"]})
    written: dict[str, list[str]] = {}
    for path in done["written"]:
        if path in owners:
            written.setdefault(owners[path], []).append(path)
    changed = {owners.get(r["path"]) for r in done["rows"] if r["state"] == "changed"}
    for row_id in dict.fromkeys(owners.values()):
        if row_id not in written:
            why = "kept the game's copy" if row_id in changed else "unchanged"
            skipped.append({"id": row_id, "why": why})
    return [{"id": row_id, "files": files} for row_id, files in written.items()]
