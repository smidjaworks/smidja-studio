"""A level written into a game: its scene, and every file the scene loads.

The app gathers the level in no engine's words (``export_model.Level``): which layers, tiles,
sprites and props go, what is held back and why, how big each is drawn, and the pictures, copied
under the level's folder. The engine's adapter (``features/catalog/exports/engines.py``; Godot 4.3+ is the one that
writes levels) adds its own files beside them. Under the game's folder, a level lives in a folder
of its own::

    levels/<level>/backgrounds/<layer>.png   the drawn backgrounds, back to front
    levels/<level>/props/<prop>.png          the props' pictures, one file per picture
    levels/<level>/tiles/<layer>.png         a tile layer's tileset picture
    levels/<level>/sprites/<sheet>.png       an approved slot's sheet
    levels/<level>/...                       the adapter's: for Godot the .tscn, a TileSet per tile
                                             layer and a SpriteFrames per sheet
    levels/<level>/.workbench.json           what was written here, by hash

In a game that lives in a Godot project (ADR 0006) the level goes under the project's art folder,
``<art>/levels/<level>/``, whether it is written by sync (``godot_sync.py``) or by this export into
the game's own project (``under``).

A picture is copied as it is, but for a kind the engine does not import (a gif, a bmp), which
becomes a png of its first frame. A file is *new*, *unchanged* (the same bytes are there), an
*update* (what is there is what the workbench wrote last time) or *changed* (edited in the game
since, or never the workbench's): a changed file is never written over unless asked. Godot skips
the dot-file, so the ledger stays out of the game.

Two levels whose names give one folder (``Cave 1``, ``Cave-1``) are both refused until one is
renamed (``level.folder_shared``): the ledger is the folder's, so the second would be written over
the first as an update of it.

A sprite whose slot is not approved, has no sheet or is gone is held back and said so, as is a layer
or a prop without a picture.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from pathlib import Path
from typing import cast

from export_model import LEVEL_VERSION, Level, LevelWriter, sheet_of
from sprite_workbench.web.errors import Invalid, Missing
from workbench_export import FileSet, GameFolder, Held, slug, unique

from .... import frameset
from ....gallery import manifest_of
from ....services import picture_file
from ....services.gallery_service import GalleryService
from ....services.registry import Registry
from .. import levels
from ..catalog_links import known_project, set_named
from . import check_conflicts, chosen_folder, game_root, marks
from .engines import ENGINES

# The engine a level is written for when none is named (the live link's, too).
LEVEL_ENGINE = "godot"


def level_engines() -> tuple[str, ...]:
    """The engines whose adapter writes levels."""
    return ENGINES.names("level")


def check_engine(engine: str) -> str:
    """The engine, when its adapter writes levels; else refused with the ones that do."""
    if engine not in level_engines():
        raise Invalid(
            "export.engine_unknown",
            "engine must be one of {allowed}",
            allowed=", ".join(level_engines()),
        )
    return engine


def _writer(engine: str) -> LevelWriter:
    return ENGINES.writer(check_engine(engine), "level")


def game_folder(folder: str, engine: str = LEVEL_ENGINE) -> Path:
    """The game's folder: the engine's project when it has one (for Godot, the folder holding
    ``project.godot``), else any folder that is there."""
    recognises = ENGINES[engine].recognises
    if recognises is None:  # any folder takes it, once it is there
        return game_root(folder)
    root = chosen_folder(folder)
    if not recognises(root):
        raise Invalid(
            "export.not_engine_project",
            "{path} is not a {engine} project's folder",
            path=root,
            engine=ENGINES[engine].label,
        )
    return root


def picture_files(
    registry: Registry, gallery: GalleryService
) -> Callable[[Mapping[str, object] | None], Path | None]:
    """A link's picture as a file: a library entry's, or a frame set's first frame (natural order)."""

    def find(link: Mapping[str, object] | None) -> Path | None:
        if not link:
            return None
        ref = str(link.get("ref") or "")
        if link.get("kind") == "library":
            entry = gallery.entry(ref)
            path = Path(entry["file"]) if entry and entry.get("file") else None
            return path if path and path.is_file() else None
        try:
            held = set_named(known_project(registry, str(link.get("project") or "")), ref)
            frames = frameset.image_files(Path(held["path"])) if held else []
        except (KeyError, OSError):
            return None
        return frames[0] if frames else None

    return find


def _size(path: Path, name: str) -> tuple[int, int]:
    """The picture's size; one that is no picture Pillow reads is refused, saying ``name``."""
    return picture_file.measured(path, name)


class _Gathering:
    """The level's pictures as files under its folder, one per (group, picture), and what was held
    back; the pictures in a kind the engine does not import become pngs. ``game`` is the game's id:
    ``origins`` then keeps what each picture is of (``marks.py``), the first thing it was copied for."""

    def __init__(self, base: str, pictures: tuple[str, ...], game: str | None = None):
        self.base = base
        self.game = game
        self.origins: dict[str, marks.Marks] = {}
        self.pictures = pictures
        self.files: dict[str, bytes] = {}
        self.held: list[Held] = []
        self._copied: dict[tuple[str, str], str] = {}

    def hold(self, name: str, why: str) -> None:
        self.held.append(Held(name, why))

    def copy(self, group: str, label: str, path: Path, origin: marks.Marks) -> str:
        """The picture's path under the game's folder, copied there the first time."""
        key = (group, str(path))
        if key not in self._copied:
            prefix = f"{self.base}/{group}/"
            taken = {
                p.rsplit("/", 1)[-1].rsplit(".", 1)[0] for p in self.files if p.startswith(prefix)
            }
            data, suffix = self._picture(path)
            rel = f"{prefix}{unique(taken, slug(label, group))}{suffix}"
            self.files[rel] = marks.marked(rel, data, origin)
            self.origins[rel] = origin
            self._copied[key] = rel
        return self._copied[key]

    def _picture(self, path: Path) -> tuple[bytes, str]:
        if path.suffix.lower() in self.pictures:
            return path.read_bytes(), path.suffix.lower()
        return picture_file.png_bytes(picture_file.opened(path, path.name).convert("RGBA")), ".png"


def _of_background(kind: str, game: str | None, background: Mapping[str, object]) -> marks.Marks:
    """A background's or a tileset's picture: its catalog entry, and what that is made from."""
    source = cast("Mapping[str, object]", background.get("source") or {})
    asset = source.get("ref") if source.get("kind") == "library" else None
    return marks.made(
        kind,
        game,
        background=background["id"],
        asset=asset,
        set=source.get("set_id"),
        version=source.get("version"),
    )


def _layers(snapshot, level, area_id, picture_of, gathering: _Gathering) -> list[dict]:
    backgrounds = {b["id"]: b for b in snapshot["backgrounds"]}
    layers = []
    for layer in levels.layers(snapshot, area_id):
        if not layer["drawn"]:
            continue
        path = picture_of(backgrounds[layer["id"]].get("source"))
        if path is None:
            gathering.hold(layer["name"], "no picture")
            continue
        w, h = _size(path, layer["name"])
        layers.append(
            {
                "name": layer["name"],
                "picture": gathering.copy(
                    "backgrounds",
                    layer["name"],
                    path,
                    _of_background("background", gathering.game, backgrounds[layer["id"]]),
                ),
                "width": w,
                "scroll": layer["suggested"] if layer["scroll"] is None else layer["scroll"],
                "scale": level["h"] / h,
                "repeat": layer["tileable"],
                "front": layer["front"],
            }
        )
    return layers


def _tile_layer(layer: dict, background: dict, path: Path, level: dict, gathering) -> dict:
    src = layer["src"]
    w, h = _size(path, background["name"])
    columns, rows = max(1, w // src), max(1, h // src)
    solid = (
        []
        if layer["collision"] == "none"
        else [t for t in layer["solid"] if t[0] < columns and t[1] < rows]
    )
    return {
        "name": layer["name"],
        "id": slug(layer["name"]),
        "picture": gathering.copy(
            "tiles",
            background["name"],
            path,
            _of_background("tileset", gathering.game, background),
        ),
        "tile": [src, src],
        "grid": [columns, rows],
        "solid": solid,
        "one_way": layer["collision"] == "one_way",
        "scale": level["tile"] / src,
        "cells": [c for c in layer["cells"] if c[2] < columns and c[3] < rows],
    }


def _tiles(snapshot, level, picture_of, gathering: _Gathering) -> list[dict]:
    backgrounds = {b["id"]: b for b in snapshot["backgrounds"]}
    tiles = []
    for layer in level["tiles"]:
        background = backgrounds.get(layer.get("tileset_id"))
        path = picture_of(background.get("source")) if background else None
        if path is None:
            gathering.hold(layer["name"], "its tileset has no picture")
        elif not layer["cells"]:
            gathering.hold(layer["name"], "nothing painted")
        else:
            tiles.append(_tile_layer(layer, background, path, level, gathering))
    return tiles


def _why_held(info: dict | None) -> str | None:
    if info is None:
        return "its slot is gone"
    if info["status"] != "approved":
        return "not approved"
    return "no sheet" if info["draw"] is None else None


def _sheet(slot: dict, info: dict, entry_of, gathering: _Gathering) -> dict | None:
    """The slot's sheet under the level's folder with its atlas, less what only the library's
    copy says (where its frames are on this computer); None when it is gone."""
    entry = entry_of(slot["sheet_ref"])
    atlas = manifest_of(entry) if entry else {}
    if not isinstance(atlas.get("sheet"), dict):  # gone since the slot was read
        return None
    picture = gathering.copy(
        "sprites",
        f"{info['owner']} {info['animation']}",
        Path(entry["file"]),
        marks.of_animation(gathering.game, slot),
    )
    return {"picture": picture, "atlas": sheet_of(atlas, picture), "fps": slot.get("fps") or 12}


def _sprites(snapshot, level, entry_of, gathering: _Gathering) -> tuple[list[dict], list[dict]]:
    """The sprites that go, and the sheets they play (one per sheet, the first slot's rate)."""
    slots = {s["id"]: s for s in snapshot["animations"]}
    sheets: dict[str, dict] = {}
    sprites = []
    for sprite in level["sprites"]:
        slot = slots.get(sprite.get("animation_id"))
        info = levels.slot_info(snapshot, slot, entry_of) if slot else None
        label = sprite.get("name") or (info["owner"] if info else "sprite")
        why = _why_held(info)
        if why is None and slot["sheet_ref"] not in sheets:
            sheet = _sheet(slot, info, entry_of, gathering)
            why = "no sheet" if sheet is None else None
            if sheet is not None:
                sheets[slot["sheet_ref"]] = sheet
        if why or slot is None:  # no slot means no info, held above
            gathering.hold(label, why or "its slot is gone")
            continue
        first = info["draw"]["frames"][0]
        sprites.append(
            {
                "name": label,
                "sheet": sheets[slot["sheet_ref"]]["picture"],
                "animation": levels.played_name(
                    sheets[slot["sheet_ref"]]["atlas"], slot.get("anim_name")
                ),
                "x": sprite["x"],
                "y": sprite["y"],
                "scale": round(
                    level["actor_h"] / (info["standing"] or first["sh"]) * sprite["scale"], 4
                ),
                "flip": sprite["flip"],
                "pivot": list(first["pivot"]),
                "frame": [first["sw"], first["sh"]],
            }
        )
    return sprites, list(sheets.values())


def _props(level, entry_of, gathering: _Gathering) -> list[dict]:
    props = []
    for prop in level.get("props") or []:
        label = prop.get("name") or "prop"
        entry = entry_of(prop["picture"]) if prop.get("picture") else None
        path = Path(entry["file"]) if entry and entry.get("file") else None
        if path is None or not path.is_file():
            gathering.hold(label, "its picture is gone")
            continue
        w, h = _size(path, label)
        props.append(
            {
                "name": label,
                "picture": gathering.copy(
                    "props", label, path, marks.made("prop", gathering.game, asset=prop["picture"])
                ),
                "x": prop["x"],
                "y": prop["y"],
                "w": w,
                "h": h,
                "scale": prop["scale"],
                "flip": prop["flip"],
                "front": prop["front"],
                "solid": prop["solid"],
            }
        )
    return props


def _check_folder(snapshot: Mapping[str, object], area_id: str) -> None:
    """Refuse the level when another saved one's name gives the same folder. Either of them, not the
    later: which came first may change, and then one would be written over the other."""
    names = {a["id"]: a["name"] for a in cast("list[dict[str, str]]", snapshot["areas"])}
    if area_id not in names:
        return
    folder = slug(names[area_id])
    for level in cast("list[dict[str, str]]", snapshot.get("levels") or []):
        other = names.get(level["area_id"])
        if level["area_id"] != area_id and other is not None and slug(other) == folder:
            raise Invalid(
                "level.folder_shared",
                "{name} and {other} would both be written to levels/{folder}; rename one of them",
                name=names[area_id],
                other=other,
                folder=folder,
            )


def gather(
    snapshot: dict,
    level: dict,
    area_id: str,
    picture_of: Callable[[dict | None], Path | None],
    entry_of: Callable[[str], dict | None],
    pictures: tuple[str, ...],
    under: str = "",
    game: str | None = None,
) -> tuple[Level, FileSet, dict[str, marks.Marks]]:
    """The level in no engine's words, and its pictures under the game's folder with what was held
    back, and what each picture is of (nothing without ``game``, the game's id). ``pictures`` are the endings the engine imports as they are. ``under`` is a folder of the
    game's the level's own goes in (a Godot game's art folder, ``art``), else the game's top."""
    area = next((a for a in snapshot["areas"] if a["id"] == area_id), None)
    if area is None:
        raise Missing("catalog.area_missing", "no such area")
    base = "/".join(p for p in (under.strip("/"), "levels", slug(area["name"])) if p)
    gathering = _Gathering(base, pictures, game)
    layers = _layers(snapshot, level, area_id, picture_of, gathering)
    tiles = _tiles(snapshot, level, picture_of, gathering)
    sprites, sheets = _sprites(snapshot, level, entry_of, gathering)
    neutral: Level = {
        "version": LEVEL_VERSION,
        "name": area["name"],
        "folder": base,
        "size": [level["w"], level["h"]],
        "tile": level["tile"],
        "layers": layers,
        "tiles": tiles,
        "sheets": sheets,
        "sprites": sprites,
        "props": _props(level, entry_of, gathering),
        "markers": level["markers"],
    }
    return neutral, FileSet(files=dict(gathering.files), held=gathering.held), gathering.origins


def _of_its_picture(
    text: str, origins: Mapping[str, marks.Marks], whole: marks.Marks
) -> marks.Marks:
    """What an engine's file beside a picture is of (a SpriteFrames, a TileSet): what the picture it
    names is, else the level."""
    return next((said for path, said in origins.items() if f'/{path}"' in text), whole)


def files_for(
    snapshot: dict,
    level: dict,
    area_id: str,
    picture_of: Callable[[dict | None], Path | None],
    entry_of: Callable[[str], dict | None],
    engine: str = LEVEL_ENGINE,
    under: str = "",
    game: str | None = None,
) -> FileSet:
    """The level as files under the game folder, the scene first, and what was held back; in
    ``under`` when given (see ``gather``). With ``game``, the game's id, each file says what it is
    of (``marks.py``): the adapter's files too, where the engine has a place for it. Refused when
    another level has the same folder (``level.folder_shared``)."""
    writer = _writer(engine)
    _check_folder(snapshot, area_id)
    neutral, pictures, origins = gather(
        snapshot, level, area_id, picture_of, entry_of, writer.pictures, under, game
    )
    written = writer.render(neutral)
    whole = marks.made("level", game, level=area_id)
    texts = {
        path: marks.marked(
            path,
            text.encode(),
            whole if path == written.primary else _of_its_picture(text, origins, whole),
            engine,
        )
        for path, text in written.files.items()
    }
    files = {**pictures.files, **texts}
    return FileSet(files=files, held=pictures.held, primary=written.primary)


def _target(folder: str, files: FileSet, engine: str) -> GameFolder:
    """The game's folder, with the level's ledger beside its scene."""
    return GameFolder(
        game_folder(folder, engine), ledger=f"{files.primary.rsplit('/', 1)[0]}/.workbench.json"
    )


def plan(folder: str, files: FileSet, engine: str = LEVEL_ENGINE) -> dict:
    """What a write would do to each file, without writing."""
    return {
        **_target(folder, files, engine).plan(files),
        "scene": _writer(engine).reference(files.primary),
    }


def write(folder: str, files: FileSet, conflicts: str = "ask", engine: str = LEVEL_ENGINE) -> dict:
    """Write the level into the game. A file changed in the game stops the write (``ask``), is left
    as it is (``keep``) or is written over (``replace``). Answers the plan and what was written."""
    check_conflicts(conflicts)
    return {
        **_target(folder, files, engine).write(files, conflicts),
        "scene": _writer(engine).reference(files.primary),
    }
