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
        "asset_types": asset_types(),
        "assets": [],
        "game": {"view": None},
    }
