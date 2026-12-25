"""The lists a new catalog starts with.

Their ids are derived from their names, so the first migration writes exactly the rows
that a project with no catalog file yet reads from ``empty_catalog()``: a page that
loaded the defaults and then saved against one of them finds the same id on disk.
"""

from __future__ import annotations

import hashlib

from . import vocab


def stable_id(key: str) -> str:
    return hashlib.sha1(key.encode("utf-8")).hexdigest()[:8]


def anim_types() -> list[dict]:
    return [
        {
            "id": stable_id("anim_type:" + name),
            "name": name,
            "category": category,
            "loops": loops,
            "frames": frames,
            "fps": fps,
            "position": position,
        }
        for position, (name, category, loops, frames, fps) in enumerate(vocab.DEFAULT_ANIM_TYPES)
    ]


def asset_types() -> list[dict]:
    root = stable_id("asset_type:Sprite")
    kinds = [
        {
            "id": root,
            "name": "Sprite",
            "parent_id": None,
            "default_status": "missing",
            "position": 0,
        }
    ]
    kinds += [
        {
            "id": stable_id("asset_type:" + name),
            "name": name,
            "parent_id": root,
            "default_status": "missing",
            "position": position,
        }
        for position, name in enumerate(vocab.DEFAULT_ASSET_TYPES, start=1)
    ]
    return kinds


def item_type_id() -> str:
    """The id of the seeded "Item" type, whatever it is called now: what is filed under it is an
    item (held or worn)."""
    return stable_id("asset_type:" + vocab.ITEM_PARENT)


def item_types() -> list[dict]:
    """The kinds of item under "Item" (Weapon, Accessory, Outfit), apart from
    ``asset_types()`` because they hang under one of them."""
    parent = item_type_id()
    return [
        {
            "id": stable_id("asset_type:" + name),
            "name": name,
            "parent_id": parent,
            "default_status": "missing",
            "position": position,
        }
        for position, name in enumerate(
            vocab.DEFAULT_ITEM_TYPES, start=len(vocab.DEFAULT_ASSET_TYPES) + 1
        )
    ]


def item_slots() -> list[dict]:
    """The game's slots a new catalog starts with, each pointing at its kind of item."""
    return [
        {
            "id": stable_id("item_slot:" + name),
            "name": name,
            "point": point,
            "layer": layer,
            "drawn_only": drawn_only,
            "type_id": stable_id("asset_type:" + kind),
            "position": position,
        }
        for position, (name, point, layer, kind, drawn_only) in enumerate(vocab.DEFAULT_ITEM_SLOTS)
    ]


def layer_presets() -> list[dict]:
    """Each preset with its layers, as the page reads them."""
    presets = []
    for name, spec in vocab.DEFAULT_LAYER_PRESETS.items():
        preset_id = stable_id("layer_preset:" + name)
        presets.append(
            {
                "id": preset_id,
                "name": name,
                "layers": [
                    {
                        "id": stable_id(f"layer:{name}:{layer}"),
                        "preset_id": preset_id,
                        "name": layer,
                        "type": kind,
                        "position": position,
                    }
                    for position, (layer, kind) in enumerate(spec)
                ],
            }
        )
    return presets


def empty_catalog() -> dict:
    """What ``CatalogRepository.load()`` returns for a project that has added nothing."""
    return {
        "anim_types": anim_types(),
        "templates": [],
        "characters": [],
        "animations": [],
        "scenes": [],
        "areas": [],
        "backgrounds": [],
        "levels": [],
        "acts": [],
        "quests": [],
        "quest_relations": [],
        "character_relations": [],
        "dialogs": [],
        "layer_presets": layer_presets(),
        "tag_rules": [],
        "asset_types": asset_types() + item_types(),
        "assets": [],
        "item_slots": item_slots(),
        "item_type_id": item_type_id(),
        "game": {"view": None},
    }
