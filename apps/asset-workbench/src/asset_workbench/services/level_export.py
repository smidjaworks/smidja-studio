"""A level written into a Godot 4.3+ game: its scene, and every file the scene loads.

Under the game's folder (the one holding ``project.godot``), a level lives in a folder of its own::

    levels/<level>/<level>.tscn              Parallax2D layers, TileMapLayers, Sprite2D props (in a
                                             StaticBody2D when solid), AnimatedSprite2Ds, Marker2Ds
                                             and a Camera2D held inside the level
    levels/<level>/backgrounds/<layer>.png   the drawn backgrounds, back to front
    levels/<level>/props/<prop>.png          the props' pictures, one file per picture
    levels/<level>/tiles/<layer>.png, .tres  a tile layer's tileset and its TileSet
    levels/<level>/sprites/<sheet>.png, .tres  an approved slot's sheet and its SpriteFrames
    levels/<level>/.workbench.json           what was written here, by hash

The scene and the TileSets come from ``sprite_packer`` (``godot_level_scene``, ``godot_tileset``,
``godot_sprite_frames``); the pictures are copied as they are, but for a kind Godot does not import (a
gif, a bmp), which becomes a png of its first frame. A file is *new*, *unchanged* (the same
bytes are there), an *update* (what is there is what the workbench wrote last time) or *changed*
(edited in Godot since, or never the workbench's): a changed file is never written over unless asked.
Godot skips the dot-file, so the ledger stays out of the game.

A sprite whose slot is not approved, has no sheet or is gone is held back and said so, as is a layer
or a prop without a picture.
"""

from __future__ import annotations

import hashlib
import io
import json
import re
from collections.abc import Callable
from pathlib import Path

from PIL import Image
from sprite_packer import godot_level_scene, godot_sprite_frames, godot_tileset
from workbench_core.jsonstore import write_atomic_bytes

from .. import frameset
from . import levels
from .catalog_assign import manifest_of
from .catalog_links import known_project, set_named

LEDGER = ".workbench.json"
# The picture files Godot imports as they are.
GODOT_PICTURES = (".png", ".jpg", ".jpeg", ".webp")
CONFLICTS = ("ask", "keep", "replace")


def slug(text: str, fallback: str = "level") -> str:
    """Lowercase letters and digits joined by underscores: a file or node name Godot and the
    game export both take; ``fallback`` when nothing is left."""
    return re.sub(r"[^a-z0-9]+", "_", str(text).lower()).strip("_") or fallback


def _unique(taken: set[str], wanted: str) -> str:
    name, n = wanted, 2
    while name in taken:
        name, n = f"{wanted}_{n}", n + 1
    taken.add(name)
    return name


def game_folder(folder: str) -> Path:
    """The game's folder, which must hold a ``project.godot``."""
    text = (folder or "").strip()
    if not text:
        raise ValueError("choose the game's folder: the one holding project.godot")
    root = Path(text).expanduser()
    if not (root / "project.godot").is_file():
        raise ValueError(f"{root} has no project.godot: choose a Godot project's folder")
    return root


def picture_files(registry, gallery) -> Callable[[dict | None], Path | None]:
    """A link's picture as a file: a library entry's, or a frame set's first frame (natural order)."""

    def find(link: dict | None) -> Path | None:
        if not link:
            return None
        if link.get("kind") == "library":
            entry = gallery.entry(link.get("ref") or "")
            path = Path(entry["file"]) if entry and entry.get("file") else None
            return path if path and path.is_file() else None
        try:
            held = set_named(known_project(registry, link.get("project") or ""), link.get("ref"))
            frames = frameset.image_files(Path(held["path"])) if held else []
        except (KeyError, OSError):
            return None
        return frames[0] if frames else None

    return find


def _picture(path: Path) -> tuple[bytes, str]:
    """A picture's bytes as Godot takes them, and their suffix."""
    if path.suffix.lower() in GODOT_PICTURES:
        return path.read_bytes(), path.suffix.lower()
    with Image.open(path) as img:
        out = io.BytesIO()
        img.convert("RGBA").save(out, "PNG")
    return out.getvalue(), ".png"


def _size(path: Path) -> tuple[int, int]:
    with Image.open(path) as img:
        return img.size


def files_for(snapshot: dict, level: dict, area_id: str, picture_of: Callable[[dict | None], Path | None],
              entry_of: Callable[[str], dict | None]) -> tuple[str, dict[str, bytes], list[dict]]:
    """The level as files: (the scene's path, {path under the game folder: bytes}, what was held back)."""
    area = next((a for a in snapshot["areas"] if a["id"] == area_id), None)
    if area is None:
        raise KeyError("no such area")
    name = slug(area["name"])
    base = f"levels/{name}"
    files: dict[str, bytes] = {}
    held: list[dict] = []
    copied: dict[tuple[str, str], str] = {}

    def copy(folder: str, label: str, path: Path) -> str:
        key = (folder, str(path))
        if key not in copied:
            taken = {p.rsplit("/", 1)[-1].rsplit(".", 1)[0] for p in files if p.startswith(f"{base}/{folder}/")}
            data, suffix = _picture(path)
            rel = f"{base}/{folder}/{_unique(taken, slug(label, folder))}{suffix}"
            files[rel] = data
            copied[key] = rel
        return copied[key]

    backgrounds = {b["id"]: b for b in snapshot["backgrounds"]}
    parallax = []
    for layer in levels.layers(snapshot, area_id):
        if not layer["drawn"]:
            continue
        path = picture_of(backgrounds[layer["id"]].get("source"))
        if path is None:
            held.append({"name": layer["name"], "why": "no picture"})
            continue
        w, h = _size(path)
        parallax.append({
            "name": layer["name"], "texture": "res://" + copy("backgrounds", layer["name"], path),
            "scroll": layer["suggested"] if layer["scroll"] is None else layer["scroll"],
            "width": w, "scale": level["h"] / h, "repeat": layer["tileable"], "front": layer["front"],
        })

    tiles = []
    for layer in level["tiles"]:
        background = backgrounds.get(layer.get("tileset_id"))
        path = picture_of(background.get("source")) if background else None
        if path is None:
            held.append({"name": layer["name"], "why": "its tileset has no picture"})
            continue
        if not layer["cells"]:
            held.append({"name": layer["name"], "why": "nothing painted"})
            continue
        src = layer["src"]
        w, h = _size(path)
        columns, rows = max(1, w // src), max(1, h // src)
        picture = copy("tiles", background["name"], path)
        tres = f"{picture.rsplit('.', 1)[0]}_{slug(layer['name'])}.tres"
        solid = [] if layer["collision"] == "none" else [t for t in layer["solid"] if t[0] < columns and t[1] < rows]
        files[tres] = godot_tileset("res://" + picture, (src, src), (columns, rows), solid=solid,
                                    one_way=layer["collision"] == "one_way").encode()
        tiles.append({
            "name": layer["name"], "tileset": "res://" + tres, "scale": level["tile"] / src,
            "cells": [c for c in layer["cells"] if c[2] < columns and c[3] < rows],
        })

    slots = {s["id"]: s for s in snapshot["animations"]}
    sheets: dict[str, tuple[str, list[str]]] = {}
    sprites = []
    for sprite in level["sprites"]:
        slot = slots.get(sprite.get("animation_id"))
        info = levels.slot_info(snapshot, slot, entry_of) if slot else None
        label = sprite.get("name") or (info["owner"] if info else "sprite")
        why = ("its slot is gone" if info is None else "not approved" if info["status"] != "approved"
               else "no sheet" if info["draw"] is None else None)
        if why:
            held.append({"name": label, "why": why})
            continue
        ref = slot["sheet_ref"]
        if ref not in sheets:
            entry = entry_of(ref)
            atlas = manifest_of(entry) if entry else {}
            if not isinstance(atlas.get("sheet"), dict):  # gone since the slot was read
                held.append({"name": label, "why": "no sheet"})
                continue
            png = copy("sprites", f"{info['owner']} {info['animation']}", Path(entry["file"]))
            exported = {**atlas, "sheet": {**atlas["sheet"], "file": "res://" + png}}
            if atlas.get("animations"):
                text, names = godot_sprite_frames(exported), [a["name"] for a in atlas["animations"]]
            else:
                text, names = godot_sprite_frames(exported, animation="default", fps=slot.get("fps") or 12), ["default"]
            tres = png.rsplit(".", 1)[0] + ".tres"
            files[tres] = text.encode()
            sheets[ref] = (tres, names)
        tres, names = sheets[ref]
        first = info["draw"]["frames"][0]
        ox = first["sw"] / 2 - first["pivot"][0]
        sprites.append({
            "name": label, "frames": "res://" + tres,
            "animation": slot.get("anim_name") if slot.get("anim_name") in names else names[0],
            "x": sprite["x"], "y": sprite["y"],
            "scale": round(level["actor_h"] / (info["standing"] or first["sh"]) * sprite["scale"], 4),
            "flip": sprite["flip"],
            # Godot centres a frame on its node: move it so the pivot is on the node (mirrored when flipped).
            "offset": [-ox if sprite["flip"] else ox, first["sh"] / 2 - first["pivot"][1]],
        })

    props = []
    for prop in level.get("props") or []:
        label = prop.get("name") or "prop"
        entry = entry_of(prop["picture"]) if prop.get("picture") else None
        path = Path(entry["file"]) if entry and entry.get("file") else None
        if path is None or not path.is_file():
            held.append({"name": label, "why": "its picture is gone"})
            continue
        w, h = _size(path)
        props.append({
            "name": label, "texture": "res://" + copy("props", label, path), "x": prop["x"], "y": prop["y"],
            "w": w, "h": h, "scale": prop["scale"], "flip": prop["flip"], "front": prop["front"], "solid": prop["solid"],
        })

    scene = f"{base}/{name}.tscn"
    files[scene] = godot_level_scene({
        "name": area["name"], "size": [level["w"], level["h"]], "parallax": parallax, "tiles": tiles,
        "sprites": sprites, "props": props, "markers": level["markers"],
    }).encode()
    return scene, files, held


def _hash(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _ledger(root: Path, scene: str) -> dict[str, str]:
    try:
        found = json.loads((root / scene).parent.joinpath(LEDGER).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return found.get("files") or {} if isinstance(found, dict) else {}


def plan(folder: str, scene: str, files: dict[str, bytes], held: list[dict]) -> dict:
    """What a write would do to each file, without writing."""
    root = game_folder(folder)
    ledger = _ledger(root, scene)
    rows = []
    for rel in sorted(files, key=lambda p: (p != scene, p)):
        target = root / rel
        if not target.is_file():
            state = "new"
        else:
            there = _hash(target.read_bytes())
            state = ("unchanged" if there == _hash(files[rel]) else "update" if ledger.get(rel) == there else "changed")
        rows.append({"path": rel, "size": len(files[rel]), "state": state})
    counts = {s: sum(1 for r in rows if r["state"] == s) for s in ("new", "update", "unchanged", "changed")}
    return {"folder": str(root), "scene": "res://" + scene, "rows": rows, "counts": counts, "held": held}


def write(folder: str, scene: str, files: dict[str, bytes], held: list[dict], conflicts: str = "ask") -> dict:
    """Write the level into the game. A file changed in Godot stops the write (``ask``), is left as it
    is (``keep``) or is written over (``replace``). Answers the plan and what was written."""
    if conflicts not in CONFLICTS:
        raise ValueError(f"conflicts is one of {', '.join(CONFLICTS)}")
    answer = plan(folder, scene, files, held)
    if conflicts == "ask" and answer["counts"]["changed"]:
        return {**answer, "written": [], "stopped": True}
    root = Path(answer["folder"])
    ledger = _ledger(root, scene)
    written = []
    for row in answer["rows"]:
        if row["state"] == "unchanged" or (row["state"] == "changed" and conflicts == "keep"):
            if row["state"] == "unchanged":
                ledger[row["path"]] = _hash(files[row["path"]])
            continue
        write_atomic_bytes(root / row["path"], files[row["path"]])
        ledger[row["path"]] = _hash(files[row["path"]])
        written.append(row["path"])
    write_atomic_bytes((root / scene).parent / LEDGER, json.dumps({"files": ledger}, indent=1, sort_keys=True).encode())
    return {**answer, "written": written, "stopped": False}
