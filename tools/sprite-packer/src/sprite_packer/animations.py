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


def whole_sheet(count: int, name: str, *, fps: float, loop: bool = True) -> dict:
    """One animation playing every frame in order at ``fps``: the shorthand
    ``--animation`` / ``--fps`` / ``--no-loop`` spell."""
    if not fps > 0:
        raise ValueError("fps must be above 0")
    return {
        "name": name,
        "frames": list(range(count)),
        "durations": [round(1000 / fps)] * count,
        "loop": 0 if loop else 1,
    }


def check_animations(animations: list[dict], count: int) -> list[dict]:
    """The animations as the atlas stores them, or raise why they cannot be.

    ``count`` is how many frames the sheet has.
    """
    if not isinstance(animations, list):
        raise ValueError("animations must be a list")
    seen: set[str] = set()
    checked = []
    for animation in animations:
        if not isinstance(animation, dict):
            raise ValueError("each animation must be an object")
        name = str(animation.get("name") or "").strip()
        if not name:
            raise ValueError("an animation needs a name")
        if name in seen:
            raise ValueError(f"two animations are called {name!r}")
        seen.add(name)
        frames = animation.get("frames")
        if not isinstance(frames, list) or not frames:
            raise ValueError(f"{name!r} plays no frames")
        if any(not isinstance(i, int) or isinstance(i, bool) or not 0 <= i < count for i in frames):
            raise ValueError(f"{name!r} names a frame the sheet does not have (it has {count})")
        durations = animation.get("durations")
        if not isinstance(durations, list) or len(durations) != len(frames):
            raise ValueError(f"{name!r} needs one duration per played frame")
        if any(not isinstance(d, (int, float)) or isinstance(d, bool) or d <= 0 for d in durations):
            raise ValueError(f"{name!r} has a duration that is not above 0")
        loop = animation.get("loop", 0)
        if not isinstance(loop, int) or isinstance(loop, bool) or loop < 0:
            raise ValueError(f"{name!r}: loop is a count of plays, 0 for forever")
        checked.append(
            {
                **animation,
                "name": name,
                "frames": frames,
                "durations": [round(d) for d in durations],
                "loop": loop,
            }
        )
    return checked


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
        from .engines import write_exports  # engines reads the animations from here

        write_exports(atlas, atlas_path.with_name(atlas["sheet"]["file"]), engines)
    temporary = atlas_path.with_name(atlas_path.name + ".tmp")
    temporary.write_text(json.dumps(atlas, indent=2), encoding="utf-8")
    temporary.replace(atlas_path)
    return atlas
