"""A game's sprite sheets by name (build places rethink canvas 2026-11-17).

A sheet is ``<output_root>/sheets/<name>.png`` with its atlas beside it. It is packed from one
set, its *owner* (whose stages pack it), and may carry others the pack joined in (the atlas's
``sets``). A set's own sheet has its name; a sheet of another name records its owner in
``sheets/sheets.json`` (``{sheet: set id}``), written when it is started, since a sheet not yet
packed has no atlas to say so. The owner is the set's catalog id (ADR 0007), so a set renamed
keeps its sheets and a new set of a removed one's name gets none of them; a file from before
names the set, and is read by name.
"""

from __future__ import annotations

import os
import threading
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import TypedDict, cast

from sprite_workbench.names import same_name
from sprite_workbench.web.errors import Exists
from workbench_core.jsonstore import JsonFile, JsonObject, read_json

from .. import frameset

OWNERS = "sheets.json"
# The owners file is read, changed and written under this lock, so two sheets started (or a sheet
# started while a set goes) at once do not lose one of the changes.
_OWNERS_LOCK = threading.Lock()


class SheetRow(TypedDict):
    """One sheet as the sheet place lists it: its name, the set it is packed from, every set
    on it, how many frames and animations it holds (0 before its first pack)."""

    name: str
    set: str
    sets: list[str]
    frames: int
    animations: int
    packed: bool
    # The names of its animations, in the atlas's order.
    animation_names: list[str]
    # The version of its set it was last packed from (``packed_version``); None when the atlas
    # does not say (not packed yet, or packed from a folder that is no version).
    version: int | None


def files_of(folder: Path, suffix: str) -> list[Path]:
    """The files of ``folder`` ending ``suffix`` in any case (a ``.PNG`` from Windows, which a
    glob misses where case is told apart), by name; none when it is not there."""
    if not folder.is_dir():
        return []
    found = (f for f in folder.iterdir() if f.suffix.lower() == suffix and f.is_file())
    return sorted(found, key=lambda f: f.name)


def owners(output_root: Path, ids: Mapping[str, str] | None = None) -> dict[str, str]:
    """The sheets started under a name of their own, each with the set it is packed from: by
    the set's name, an owner kept by id read through ``ids`` (``{set id: name}``, the live sets).
    A removed set's id stays an id, which names no set."""
    held = read_json(Path(output_root) / "sheets" / OWNERS)
    names = ids or {}
    return {str(k): names.get(v, v) for k, v in held.items() if isinstance(v, str)}


def _change_owners(output_root: Path, change: Callable[[JsonObject], JsonObject | None]) -> None:
    folder = Path(output_root) / "sheets"
    folder.mkdir(parents=True, exist_ok=True)
    with _OWNERS_LOCK:
        JsonFile(folder / OWNERS, sort_keys=True).update(change)


def record_owner(output_root: Path, sheet: str, set_ref: str) -> None:
    """The sheet ``sheet`` is packed from the set ``set_ref``: its id (a set with none yet: its
    name)."""

    def record(held: JsonObject) -> None:
        held[sheet] = set_ref

    _change_owners(output_root, record)


def atlas_file(output_root: Path, sheet: str) -> Path:
    """Where the sheet ``sheet``'s atlas is (or goes)."""
    return Path(output_root) / "sheets" / f"{sheet}.json"


def atlas(output_root: Path, sheet: str) -> JsonObject:
    """The sheet ``sheet``'s atlas; empty when it is not packed or its atlas cannot be read."""
    return read_json(atlas_file(output_root, sheet))


def joined_into(output_root: Path, set_name: str) -> list[str]:
    """The other sets' sheets that hold the set ``set_name``'s frames: pack joined it in, and the
    sheet's atlas says so (its ``sets``). Those sheets stay as packed, but cannot be packed again
    with it."""
    found = []
    for file in files_of(Path(output_root) / "sheets", ".json"):
        if file.stem == set_name or file.name == OWNERS:
            continue
        spans = read_json(file).get("sets")
        if isinstance(spans, list) and any(
            isinstance(span, dict) and span.get("set") == set_name
            for span in cast("list[object]", spans)
        ):
            found.append(file.stem)
    return found


def packed_version(sheets_folder: Path, atlas: Mapping[str, object]) -> int | None:
    """The version of its set a sheet was packed from. Pack reads the set's current version
    (versions.py): ``versions/<set>/<n>/``, or the set's own ``frames/<set>/`` for v1, and the
    atlas names that folder from the sheets' folder (sprite-packer's ``source.dir``). None when
    it names none, or a folder that is neither."""
    source = atlas.get("source")
    held = cast("Mapping[str, object]", source).get("dir") if isinstance(source, dict) else None
    if not isinstance(held, str) or not held:
        return None
    parts = Path(os.path.normpath(Path(sheets_folder) / held)).parts
    if len(parts) >= 3 and parts[-3] == "versions" and parts[-1].isdigit():
        return int(parts[-1])
    return 1 if len(parts) >= 2 and parts[-2] == "frames" else None


def _animation_names(atlas: Mapping[str, object]) -> list[str]:
    held = atlas.get("animations")
    listed = cast("list[object]", held) if isinstance(held, list) else []
    named = (cast("dict[str, object]", one).get("name") for one in listed if isinstance(one, dict))
    return [str(name) for name in named if name]


def _row(name: str, owner: str, atlas: dict, packed: bool, folder: Path) -> SheetRow:
    spans = [s for s in atlas.get("sets") or [] if isinstance(s, dict) and s.get("set")]
    sets = [str(s["set"]) for s in spans] or [owner]
    return {
        "name": name,
        "set": owner,
        "sets": sets if owner in sets else [owner, *sets],
        "frames": len(atlas.get("frames") or []),
        "animations": len(atlas.get("animations") or []),
        "packed": packed,
        "animation_names": _animation_names(atlas),
        "version": packed_version(folder, atlas) if packed else None,
    }


def list_sheets(
    output_root: Path, set_names: list[str], ids: Mapping[str, str] | None = None
) -> list[SheetRow]:
    """Every sheet of the game whose set is still there: the packed ones, and the ones started
    but not packed yet. By name; ``ids`` reads an owner kept by id (see ``owners``)."""
    folder = Path(output_root) / "sheets"
    started = owners(output_root, ids)
    known = set(set_names)
    rows: dict[str, SheetRow] = {}
    for picture in files_of(folder, ".png"):
        atlas_file = picture.with_suffix(".json")
        if not atlas_file.is_file():
            continue
        name = picture.stem
        owner = started.get(name) or (name if name in known else None)
        if owner in known:
            rows[name] = _row(name, owner, read_json(atlas_file), True, folder)
    for name, owner in started.items():
        if name not in rows and owner in known:
            rows[name] = _row(name, owner, {}, False, folder)
    return [rows[name] for name in sorted(rows)]


def owner_of(
    output_root: Path, sheet: str, set_names: list[str], ids: Mapping[str, str] | None = None
) -> str | None:
    """The set the sheet ``sheet`` is packed from, or None for no such sheet."""
    return next(
        (row["set"] for row in list_sheets(output_root, set_names, ids) if row["name"] == sheet),
        None,
    )


def free(output_root: Path, sheet: str) -> bool:
    """Whether no sheet has the name ``sheet`` yet, nor one that differs from it only by case
    (``sheets/Hero.png`` and ``sheets/hero.png`` are one file on Windows)."""
    name = frameset.clean_name(sheet)
    if (Path(output_root) / "sheets" / f"{name}.png").exists():
        return False
    return not any(same_name(name, held) for held in names(output_root))


def refuse_set_name(output_root: Path, name: str) -> None:
    """``frameset.sheet_exists`` when a sheet started under a name of its own is called ``name``
    (or so but for case): the set's own sheet would be that sheet's file."""
    clean = frameset.clean_name(name)
    taken = next((held for held in owners(output_root) if same_name(held, clean)), None)
    if taken is not None:
        raise Exists(
            "frameset.sheet_exists",
            "a sheet called {name} is there already, and a set's own sheet has the set's name",
            name=taken,
        )


def of_set(output_root: Path, set_name: str, set_id: str | None = None) -> list[str]:
    """The sheets the set ``set_name`` (whose id is ``set_id``) is packed from (whose owner it
    is): its own, named after it, once packed or started, then the sheets started under a name
    of their own from it."""
    folder = Path(output_root) / "sheets"
    started = owners(output_root)
    mine = {set_name, *([set_id] if set_id else [])}
    own = started.get(set_name, set_name) in mine and any(
        (folder / f"{set_name}{end}").exists() for end in (".png", ".json")
    )
    named = sorted(sheet for sheet, owner in started.items() if owner in mine)
    return [*([set_name] if own else []), *(sheet for sheet in named if sheet != set_name)]


def names(output_root: Path) -> set[str]:
    """Every sheet's name: the pictures in ``sheets/``, and the sheets started."""
    folder = Path(output_root) / "sheets"
    packed = {f.stem for f in files_of(folder, ".png")}
    return packed | set(owners(output_root))


def drop_owner(output_root: Path, set_name: str, set_id: str | None = None) -> None:
    """Forget the sheets started from the set ``set_name`` (by its name or its id ``set_id``):
    it is gone, and so are they."""
    mine = {set_name, *([set_id] if set_id else [])}
    if not mine & set(owners(output_root).values()):
        return

    def drop(held: JsonObject) -> JsonObject:
        return {sheet: owner for sheet, owner in held.items() if owner not in mine}

    _change_owners(output_root, drop)


def renamed_owners(output_root: Path, names: Mapping[str, str]) -> None:
    """The sheets started from a set renamed (``names``: ``{old: new}``) name it by its new name."""
    if not set(names) & set(owners(output_root).values()):
        return

    def rename(held: JsonObject) -> JsonObject:
        return {k: names.get(v, v) if isinstance(v, str) else v for k, v in held.items()}

    _change_owners(output_root, rename)
