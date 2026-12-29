"""Sync a game that lives in a Godot project into it: the sheets, the sounds and every level, in one
go.

A game opened on a Godot project keeps its work in ``smidja/`` (ADR 0006, ``godot_project.py``);
what the game loads goes to the project's art folder (``art/`` by default, kept per game in
``.asset-workbench/godot.json`` with when it was last synced). Sync is the two exports at once,
each through its own ``workbench_export.GameFolder`` so either export run by hand into the same
place plans the same files:

    <project>/<art>/<id>.png, .json, .tres   the game export's sheets (``game.py``), the .tres
                                             naming its png as ``res://<art>/<id>.png``
    <project>/<art>/assets.json             their manifest, merged into what is there
    <project>/<art>/.workbench.json         the sheets' ledger
    <project>/<art>/sounds/, voices/         the sounds and the lines (``sounds.py``), a .tres
                                             naming its takes by their ``res://`` paths
    <project>/<art>/sounds.json             their list, merged into what is there
    <project>/<art>/levels/<level>/...      each saved level (``level.py``), its ledger beside it

The sheets are written with the options the game export was last run with in this game (its
``export.game`` preference: pattern, which, variations, whether a height that drifts is held back,
whether the sounds go, which they do until it says no; never its folder or engine). A sheet or a sound left out is said in ``held``, with why. A file
changed in Godot since it was synced is kept, and said; nothing is ever written outside the
project's art folder. The plan packs the sheets as sync would, so a file whose bytes are the
same is *unchanged*, and reads nothing it would not write.
"""

from __future__ import annotations

import tempfile
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import NotRequired, TypedDict, cast

from sprite_workbench.web.errors import Invalid
from workbench_export import FileSet, GameFolder
from workbench_export.files import data_of
from workbench_export.target import LEDGER, Plan, Row, State

from .... import clock, game_ids, game_keys, godot_project, sources
from ....catalog.rows import Snapshot
from ....projectdir import project_file
from ....services.registry import Registry
from ....studio import Studio
from ..catalog_service import SoundsRead
from . import game as game_export
from . import level as level_export
from . import made_by, marks, told
from .families import families
from .sounds import SoundExportRow
from .sounds_found import VOICE_FOLDER, source_of
from .sounds_json import SOUNDS


class GodotGame(TypedDict):
    """A Godot game as its tab shows it: the project's name and Godot version, its folder, the
    work folder, the art folder (as kept and as the game names it) and the last sync."""

    name: str | None
    version: str | None
    folder: str
    work: str
    art: str
    art_folder: str
    art_ref: str
    work_ref: str
    synced: str | None
    written: int | None
    # The sounds and the lines go with a sync.
    sounds: bool


class SyncRow(TypedDict):
    """One file sync writes: its path as the game names it, what it is, what writing does, and
    what in the game made it (None for the manifest, and for what was removed since)."""

    path: str
    what: str
    state: State
    recorded: bool
    made_by: made_by.Hit | None


class Held(TypedDict):
    """A sheet, a sound or a level's picture that does not go, and why; ``said`` is a sheet's or a
    sound's reason as its export row says it, for the page's own words. A line has its ``words``,
    who says it (``speaker``, a full name) and the name of its ``dialog``."""

    name: str
    why: str
    said: NotRequired[told.Said]
    words: NotRequired[str]
    speaker: NotRequired[str]
    dialog: NotRequired[str]


class SyncPlan(TypedDict):
    """What sync would do: a row per file, the counts per state, what is held back and why."""

    folder: str
    art: str
    rows: list[SyncRow]
    counts: dict[str, int]
    held: list[Held]
    synced: str | None


class Synced(SyncPlan):
    """A sync done: the files written and those changed in Godot, kept as they are."""

    written: list[str]
    kept: list[str]


Found = dict[str, object]


@dataclass(frozen=True)
class Catalog:
    """What sync reads of the game: the catalog's rows (the sheets), its snapshot, each saved
    level by its area, how a link's picture, a library entry and a library sheet's atlas are
    found, and the sounds and lines, read when they go or a file is asked about."""

    rows: Snapshot
    snapshot: Found
    level_of: Callable[[str], Found]
    registry: Registry
    picture_of: Callable[[Found | None], Path | None]
    entry_of: Callable[[str], Found | None]
    atlas_of: Callable[[str], Found | None]
    sounds: Callable[[], SoundsRead]

    def names(self) -> made_by.Names:
        """What a file's marks are looked up in."""
        return made_by.Names(self.snapshot, self.entry_of, self.registry, self.sounds)

    def level_areas(self) -> list[str]:
        """The areas whose level was saved, in the catalog's order."""
        saved = self.snapshot.get("levels")
        found = cast("list[Found]", saved) if isinstance(saved, list) else []
        return [str(level["area_id"]) for level in found]


@dataclass
class _Part:
    """One GameFolder's share of a sync: its root, ledger, files, the root's path under the
    project, whether a file changed there is written over (a merged manifest), and what each file
    is of where the file cannot say it (a sound's take)."""

    root: Path
    ledger: str
    files: FileSet
    under: str
    replace: bool = False
    origins: Mapping[str, marks.Marks] = field(default_factory=dict[str, marks.Marks])


# The game export's options a sync takes from the last export run by hand.
_CARRIED = (
    "pattern",
    "which",
    "variations",
    "write_followed",
    "frame_data",
    "manifest",
    "hold_drift",
)


def require(studio: Studio) -> Path:
    """The open game's Godot project; ``export.not_engine_project`` for any other game."""
    if not studio.godot or not godot_project.holds_project(studio.game_folder):
        raise Invalid(
            "export.not_engine_project",
            "{path} is not a {engine} project's folder",
            path=studio.game_folder,
            engine="Godot",
        )
    return studio.game_folder


def game_id(studio: Studio | None) -> str | None:
    """The id its exported files name the game by (``marks.py``), written into it the first time;
    None when no game is open or its folder cannot keep one (never a path)."""
    key = game_keys.key_of(studio.folder) if studio is not None else None
    return None if key is None or game_ids.is_path(key) else key


def _kept(studio: Studio) -> dict[str, object]:
    return cast("dict[str, object]", project_file(studio.folder, "godot").read())


def art_of(studio: Studio) -> str:
    """The game's art folder under its project, as kept (``art``)."""
    return godot_project.art_of(studio.folder)


def info(studio: Studio) -> GodotGame:
    """The open Godot game as its tab shows it."""
    project = require(studio)
    kept = _kept(studio)
    art = art_of(studio)
    facts = godot_project.facts(project)
    synced = kept.get("synced")
    written = kept.get("written")
    return {
        "name": facts["name"],
        "version": facts["version"],
        "folder": str(project),
        "work": str(studio.folder),
        "art": art,
        "art_folder": str(project / art),
        "art_ref": godot_project.reference(art + "/"),
        "work_ref": godot_project.reference(godot_project.WORK_DIR + "/"),
        "synced": synced if isinstance(synced, str) else None,
        "written": written if isinstance(written, int) else None,
        "sounds": sounds_go(studio),
    }


def save_art(studio: Studio, art: str) -> GodotGame:
    """Keep another art folder for the game (``godot.bad_art`` for a path that is not one)."""
    require(studio)
    checked = godot_project.check_art(art)
    if checked is None:
        raise Invalid(
            "godot.bad_art",
            "the art folder is a folder inside the project, not smidja/: {art}",
            art=art,
        )
    project_file(studio.folder, "godot").update(lambda kept: {**kept, "art": checked})
    return info(studio)


def _last_export(studio: Studio) -> dict[str, object]:
    """The options the game export was last run with in this game."""
    stored = studio.preferences.get().get("export.game")
    return cast("dict[str, object]", stored) if isinstance(stored, dict) else {}


def sounds_go(studio: Studio) -> bool:
    """Whether a sync writes the sounds and the lines: unless the game's kept choice says no."""
    return _last_export(studio).get("sounds") is not False


def sheet_body(studio: Studio, art_folder: Path) -> game_export.ExportSent:
    """The game export's options for a sync: the last export's in this game, into the art folder."""
    held = _last_export(studio)
    body = {key: held[key] for key in _CARRIED if key in held}
    return cast(
        game_export.ExportSent,
        {**body, "engine": "godot", "folder": str(art_folder)},
    )


def sheet_reference(art: str) -> Callable[[str], str]:
    """How a sheet's SpriteFrames names its png: by its path in the game, ``res://<art>/<id>.png``."""
    return lambda png: godot_project.reference(f"{art}/{png}")


def _exported(
    studio: Studio, catalog: Catalog, art: str, staged: Path
) -> tuple[list[_Part], list[Held]]:
    """What the game export writes: its sheets, packed into ``staged``, and their manifest, then the
    sounds and theirs unless the game leaves them out."""
    folder = studio.game_folder / art
    made = game_export.pack(
        catalog.rows,
        catalog.registry,
        sheet_body(studio, folder),
        None,
        staged,
        atlas_of=catalog.atlas_of,
        sheet_path=sheet_reference(art),
        game=game_id(studio),
    )
    sheets: dict[str, bytes | Path] = {**made["files"]}
    manifest: dict[str, bytes | Path] = {}
    if made["opts"]["manifest"] and made["packed"]:
        manifest[game_export.MANIFEST] = game_export.manifest_bytes(
            folder, made["packed"], made["opts"]
        )
    parts = [
        _Part(folder, LEDGER, FileSet(files=sheets), art),
        _Part(folder, LEDGER, FileSet(files=manifest), art, replace=True),
    ]
    held = [_held(row) for row in made["held"]]
    if sounds_go(studio):
        heard, kept_back = _sounds(studio, catalog, art, made)
        return [*parts, *heard], [*held, *kept_back]
    return parts, held


def _held(row: told.ToldRow) -> Held:
    return {"name": row["id"], "why": row.get("note") or row["state"], "said": row["said"]}


def held_sound(row: SoundExportRow) -> Held:
    held = _held(row)
    if "words" in row:
        held["words"], held["speaker"] = row["words"], row["owner"]
    if "dialog" in row:
        held["dialog"] = row["dialog"]
    return held


def _sounds(
    studio: Studio, catalog: Catalog, art: str, made: game_export.Packed
) -> tuple[list[_Part], list[Held]]:
    """The sounds beside the sheets ``made``, and their list."""
    folder = studio.game_folder / art
    export = game_export.sound_export(
        catalog.rows,
        families(catalog.rows),
        source_of(catalog.sounds(), catalog.entry_of),
        made["rows"],
        made["opts"],
        None,
    )
    files = export.pack(sheet_reference(art), game_id(studio))
    listed = export.listed(folder)
    manifest: dict[str, bytes | Path] = {} if listed is None else {SOUNDS: listed}
    return [
        _Part(folder, LEDGER, FileSet(files=files), art, origins=export.origins),
        _Part(folder, LEDGER, FileSet(files=manifest), art, replace=True),
    ], [held_sound(row) for row in export.held()]


def _levels(studio: Studio, catalog: Catalog, art: str) -> list[_Part]:
    """Each saved level, under the art folder, its ledger beside its scene."""
    parts: list[_Part] = []
    for area_id in catalog.level_areas():
        files = level_export.files_for(
            catalog.snapshot,
            catalog.level_of(area_id),
            area_id,
            catalog.picture_of,
            catalog.entry_of,
            under=art,
            game=game_id(studio),
        )
        ledger = f"{(files.primary or '').rsplit('/', 1)[0]}/{LEDGER}"
        parts.append(_Part(studio.game_folder, ledger, files, ""))
    return parts


def _what(part: _Part, path: str) -> str:
    """What a file of a part is, by its path: a word the tab shows."""
    if path in part.origins:
        if not path.endswith(".tres"):
            return "take"
        return "line" if path.startswith(f"{VOICE_FOLDER}/") else "sound"
    path = f"{part.under}/{path}" if part.under else path
    name = path.rsplit("/", 1)[-1]
    if name in (game_export.MANIFEST, SOUNDS):
        return "manifest"
    if "/levels/" in f"/{path}":
        if name.endswith(".tscn"):
            return "level"
        if name.endswith(".tres"):
            return "SpriteFrames" if "/sprites/" in path else "TileSet"
        return "picture"
    if name.endswith(".tres"):
        return "SpriteFrames"
    return "atlas" if name.endswith(".json") else "sheet"


def _planned(part: _Part) -> Plan:
    """The part's plan, every file new while its folder is not there yet."""
    if part.root.is_dir():
        return GameFolder(part.root, ledger=part.ledger).plan(part.files)
    rows: list[Row] = [
        {"path": rel, "size": None, "state": "new", "recorded": False}
        for rel in sorted(part.files.files)
    ]
    return {
        "folder": str(part.root),
        "rows": rows,
        "counts": {"new": len(rows)},
        "held": [{"name": h.name, "why": h.why} for h in part.files.held],
    }


def _reference(part: _Part, path: str) -> str:
    """A part's file as the game names it."""
    return godot_project.reference(f"{part.under}/{path}" if part.under else path)


def _said(part: _Part, path: str) -> marks.Marks:
    if path in part.origins:
        return part.origins[path]
    return marks.of_data(path, data_of(part.files.files[path]))


def _row(part: _Part, row: Row, names: made_by.Names) -> SyncRow:
    rel = f"{part.under}/{row['path']}" if part.under else row["path"]
    state: State = row["state"]
    # The manifest is merged with what the game has, so a change made there is kept in it.
    if part.replace and state == "changed":
        state = "update"
    return {
        "path": godot_project.reference(rel),
        "what": _what(part, row["path"]),
        "state": state,
        "recorded": row["recorded"],
        "made_by": names.main(_said(part, row["path"])),
    }


def _parts(studio: Studio, catalog: Catalog, staged: Path) -> tuple[list[_Part], list[Held]]:
    art = art_of(studio)
    parts, held = _exported(studio, catalog, art, staged)
    return [*parts, *_levels(studio, catalog, art)], held


def _answer(
    studio: Studio,
    catalog: Catalog,
    parts: list[_Part],
    planned: Sequence[Plan],
    held: list[Held],
) -> SyncPlan:
    names = catalog.names()
    rows = [_row(part, row, names) for part, done in zip(parts, planned) for row in done["rows"]]
    for done in planned:
        held = [*held, *(Held(name=h["name"], why=h["why"]) for h in done["held"])]
    rows.sort(key=lambda r: r["path"])
    states = ("new", "update", "unchanged", "changed")
    return {
        "folder": str(studio.game_folder),
        "art": art_of(studio),
        "rows": rows,
        "counts": {s: sum(1 for r in rows if r["state"] == s) for s in states},
        "held": held,
        "synced": info(studio)["synced"],
    }


def plan(studio: Studio, catalog: Catalog) -> SyncPlan:
    """What a sync would write, file by file. Writes nothing."""
    require(studio)
    with tempfile.TemporaryDirectory(prefix="godot-sync-") as staging:
        parts, held = _parts(studio, catalog, Path(staging))
        return _answer(studio, catalog, parts, [_planned(p) for p in parts], held)


def sync(studio: Studio, catalog: Catalog) -> Synced:
    """Write the sheets, the sounds and every level into the project's art folder. A file changed in Godot
    since the last sync is kept as it is and said in ``kept``; the time of the sync is kept."""
    project = require(studio)
    with tempfile.TemporaryDirectory(prefix="godot-sync-") as staging:
        parts, held = _parts(studio, catalog, Path(staging))
        (project / art_of(studio)).mkdir(parents=True, exist_ok=True)
        done = [
            GameFolder(p.root, ledger=p.ledger).write(p.files, "replace" if p.replace else "keep")
            for p in parts
        ]
        answer = _answer(studio, catalog, parts, done, held)
        origins = {_reference(p, rel): _said(p, rel) for p in parts for rel in p.files.files}
    made_by.keep(studio, {path: said for path, said in origins.items() if said})
    written = [_reference(p, rel) for p, wrote in zip(parts, done) for rel in wrote["written"]]
    kept = [r["path"] for r in answer["rows"] if r["state"] == "changed"]
    stamp = clock.now()
    project_file(studio.folder, "godot").update(
        lambda now: {**now, "synced": stamp, "written": len(written)}
    )
    return {**answer, "synced": stamp, "written": written, "kept": kept}


def level_under(studio: Studio | None, folder: str, engine: str) -> str:
    """Where a level export into ``folder`` puts its level: under the art folder when that is the
    open Godot game's own project, so the export and sync write the same files; else ""."""
    if studio is None or not studio.godot or engine != level_export.LEVEL_ENGINE:
        return ""
    return art_of(studio) if sources.same_path(folder.strip(), studio.game_folder) else ""


def _is_art_folder(studio: Studio | None, folder: str) -> bool:
    if studio is None or not studio.godot or not folder.strip():
        return False
    return sources.same_path(folder.strip(), studio.game_folder / art_of(studio))


def make_art(studio: Studio | None, folder: str) -> None:
    """A game export into the open Godot game's art folder makes it when it is not there yet
    (sync does the same), so the folder the dialog starts on is one it can write to."""
    if _is_art_folder(studio, folder):
        Path(folder.strip()).mkdir(parents=True, exist_ok=True)


def sheet_path_for(studio: Studio | None, folder: str, engine: str) -> Callable[[str], str] | None:
    """How a game export into ``folder`` names its sheets in the engine's file. Godot: as sync does
    when ``folder`` is the open game's art folder; else None (the bare file name beside it). Unity:
    by the path under ``folder``, which the ids of its ``.meta`` are made from, so two characters'
    ``walk.png`` never share one."""
    if engine == "unity":
        return lambda png: png
    if engine != "godot" or studio is None or not _is_art_folder(studio, folder):
        return None
    return sheet_reference(art_of(studio))
