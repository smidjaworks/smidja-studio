"""What a library entry plays, for a place that points at one by its library id and draws it live
(a picture on a board): an animation file plays as it is; a sheet plays one of its named
animations, cut from its picture as a slot's is (``slot_drawing.drawing``). Read on every ask
from the entry and the atlas beside it, so a sheet saved again plays as it is now."""

from __future__ import annotations

from typing import NotRequired, TypedDict

from .catalog_assign import sheet_animations
from .slot_drawing import drawing


class MadeOn(TypedDict):
    """The frame set an entry was saved from, and the project it is in."""

    project_path: str
    set: str


class Played(TypedDict):
    """What an entry plays, ``kind`` its kind in the library. ``draw`` is a sheet's (the frames of
    ``animation``, each a rectangle of its picture); an animation file is played from its own
    url and has none, and an entry that is neither plays nothing."""

    kind: str
    frames: int
    animations: list[dict]
    animation: str | None
    draw: dict | None
    made_on: NotRequired[MadeOn]


def _made_on(entry: dict) -> MadeOn | None:
    provenance = entry.get("provenance") or {}
    if provenance.get("set") and provenance.get("project_path"):
        return {"project_path": provenance["project_path"], "set": provenance["set"]}
    return None


def played(entry: dict, animation: str | None = None) -> Played:
    """What ``entry`` plays: ``animation`` of a sheet's, its first when that one is not named or
    is gone (every frame in order for a sheet with none); an animation file's frame count. A
    still plays nothing: the place that asked draws it as the picture it is."""
    kind = str(entry.get("kind") or "still")
    found: Played = {
        "kind": kind,
        "frames": int(entry.get("count") or 0) if kind == "animation" else 0,
        "animations": [],
        "animation": None,
        "draw": None,
    }
    if kind == "sheet":
        named = sheet_animations(entry)
        names = [one["name"] for one in named]
        chosen = animation if animation in names else (names[0] if names else None)
        draw = drawing(entry["id"], chosen, lambda _ref: entry)
        found = {
            "kind": "sheet",
            "frames": len(draw["frames"]) if draw else 0,
            "animations": named,
            "animation": chosen,
            "draw": draw,
        }
    made_on = _made_on(entry)
    if made_on:
        found["made_on"] = made_on
    return found
