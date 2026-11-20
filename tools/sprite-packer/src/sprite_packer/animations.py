"""The named animations a sheet carries, kept in its atlas.

A sheet holds the frames; an animation says which of them play, in what
order and for how long. One sheet carries any number of them (idle, run,
hurt), the way a Godot ``SpriteFrames`` or Aseprite's frame tags do, and a
frame may play in several. In the atlas each is::

    {"name": "run", "frames": [3, 4, 5, 4], "durations": [80, 80, 120, 80], "loop": 0}

``frames`` are indices into the atlas's ``frames`` and may repeat;
``durations`` are milliseconds, one per played frame; ``loop`` is how many
times it plays, ``0`` for forever. Anything else an animation carries (the
knobs a tool timed it with, say) is kept as it is.

:func:`set_animations` replaces a written sheet's animations without packing
it again, and writes the engine files the atlas lists once more.
"""

from __future__ import annotations

import json
from pathlib import Path

# One animation over the whole sheet is the neutral model's, so every engine plays it alike.
from export_model import whole_sheet

from .engines import write_exports

__all__ = ["check_animations", "set_animations", "whole_sheet"]


def check_animations(animations: list[dict], count: int) -> list[dict]:
    """The animations as the atlas stores them, or raise why they cannot be.

    ``count`` is how many frames the sheet has.
    """
    if not isinstance(animations, list):
        raise ValueError("animations must be a list")
    seen: set[str] = set()
    checked = []
    for animation in animations:
        checked.append(_check_animation(animation, count, seen))
    return checked


def _is_count(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _check_animation(animation: dict, count: int, seen: set[str]) -> dict:
    """One animation as the atlas stores it, or raise why it cannot be; its name joins ``seen``."""
    if not isinstance(animation, dict):
        raise ValueError("each animation must be an object")
    name = str(animation.get("name") or "").strip()
    if not name:
        raise ValueError("an animation needs a name")
    if name in seen:
        raise ValueError(f"two animations are called {name!r}")
    seen.add(name)
    return {**animation, **_check_play(name, animation, count)}


def _check_play(name: str, animation: dict, count: int) -> dict:
    frames = animation.get("frames")
    if not isinstance(frames, list) or not frames:
        raise ValueError(f"{name!r} plays no frames")
    if any(not _is_count(i) or not 0 <= i < count for i in frames):
        raise ValueError(f"{name!r} names a frame the sheet does not have (it has {count})")
    durations = animation.get("durations")
    if not isinstance(durations, list) or len(durations) != len(frames):
        raise ValueError(f"{name!r} needs one duration per played frame")
    if any(not isinstance(d, (int, float)) or isinstance(d, bool) or d <= 0 for d in durations):
        raise ValueError(f"{name!r} has a duration that is not above 0")
    loop = animation.get("loop", 0)
    if not _is_count(loop) or loop < 0:
        raise ValueError(f"{name!r}: loop is a count of plays, 0 for forever")
    return {
        "name": name,
        "frames": frames,
        "durations": [round(d) for d in durations],
        "loop": loop,
    }


def set_animations(atlas_path: str | Path, animations: list[dict]) -> dict:
    """Replace the animations of a written sheet and return its atlas.

    The engine files the atlas lists under ``exports`` are written again, so
    they carry the new animations too; the sheet image is not touched.
    """
    atlas_path = Path(atlas_path)
    atlas = json.loads(atlas_path.read_text(encoding="utf-8"))
    atlas["animations"] = check_animations(animations, len(atlas["frames"]))
    engines = [e["engine"] for e in atlas.get("exports") or []]
    if engines:
        write_exports(atlas, atlas_path.with_name(atlas["sheet"]["file"]), engines)
    temporary = atlas_path.with_name(atlas_path.name + ".tmp")
    temporary.write_text(json.dumps(atlas, indent=2), encoding="utf-8")
    temporary.replace(atlas_path)
    return atlas
