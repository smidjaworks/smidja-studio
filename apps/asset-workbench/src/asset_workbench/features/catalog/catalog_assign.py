"""A real sheet from the library, and which of its animations, assigned to an anim type of a
character or an asset. An animation file can still be assigned on its own (a slot from before
sheets had named animations); the page offers sheets."""

from __future__ import annotations

import json
from pathlib import Path

from sprite_workbench.web.errors import Invalid, Missing

from ...services.gallery_service import GalleryService
from .catalog_service import CatalogService

FIELDS = {"sheet": "sheet_ref", "animation": "anim_ref"}


def manifest_of(entry: dict) -> dict:
    """The manifest saved beside a library entry's file (a sheet's atlas, an animation's
    timing); empty when there is none or it cannot be read."""
    try:
        manifest = json.loads(Path(entry.get("manifest_file") or "").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return manifest if isinstance(manifest, dict) else {}


def fps_of(durations: list | None) -> int | None:
    """The frame rate a run of frame durations (milliseconds) plays at; None when they add up to nothing."""
    durations = durations or []
    return (
        max(1, round(len(durations) * 1000 / sum(durations)))
        if durations and sum(durations)
        else None
    )


def sheet_animations(entry: dict) -> list[dict]:
    """A library sheet's named animations, as the assign dialog lists them: name, frames played,
    milliseconds of one pass, loop (0 for forever). Read from its atlas beside it."""
    if entry.get("kind") != "sheet":
        raise Invalid("catalog.assign.not_a_sheet", "only a sheet has animations")
    return [
        {
            "name": a["name"],
            "count": len(a.get("frames") or []),
            "ms": sum(a.get("durations") or []),
            "loop": a.get("loop", 0),
        }
        for a in manifest_of(entry).get("animations") or []
        if isinstance(a, dict) and a.get("name")
    ]


def what_it_says(entry: dict, animation: str | None = None) -> dict:
    """What a library entry tells a slot about itself: frames, fps, frame size, and the frame
    set it was built from. Read from the entry and the manifest beside its file; what neither
    says is left out. ``animation`` is the sheet animation the slot is: its frames and fps."""
    found: dict = {"frames": entry.get("count")}
    manifest = manifest_of(entry)
    if entry["kind"] == "animation":
        found["frame_w"], found["frame_h"] = entry.get("width"), entry.get("height")
        timing = manifest.get("animation") or {}
        if timing.get("frames") and timing.get("duration_ms"):
            found["fps"] = max(1, round(timing["frames"] * 1000 / timing["duration_ms"]))
    else:
        cell = (manifest.get("sheet") or {}).get("cell") or {}
        found["frame_w"], found["frame_h"] = cell.get("width"), cell.get("height")
        named = manifest.get("animations") or []
        if animation is not None:
            chosen = next((a for a in named if a.get("name") == animation), None)
            if chosen is None:
                raise Invalid(
                    "catalog.assign.no_such_animation",
                    "the sheet has no animation called {animation!r}",
                    animation=animation,
                )
            found["frames"], found["fps"] = (
                len(chosen.get("frames") or []),
                fps_of(chosen.get("durations")),
            )
        # Else the sheet's first animation; a sheet saved before they had names carries one "animation".
        elif named and fps_of(named[0].get("durations")):
            found["fps"] = fps_of(named[0].get("durations"))
        else:
            found["fps"] = (manifest.get("animation") or {}).get("fps")
    provenance = entry.get("provenance") or {}
    if provenance.get("set") and provenance.get("project_path"):
        found["source"] = {
            "kind": "frameset",
            "ref": provenance["set"],
            "project": provenance["project_path"],
        }
    return {key: value for key, value in found.items() if value}


def assign(service: CatalogService, gallery: GalleryService, body: dict) -> list[dict]:
    entry = gallery.entry(body["entry_id"])
    if entry is None:
        raise Missing("library.entry_missing", "no such entry in the library")
    use = body.get("use") or entry.get("kind")
    if use not in FIELDS:
        raise Invalid(
            "catalog.assign.wrong_kind",
            "only a sheet or an animation can be assigned to an anim type",
        )
    if bool(body.get("character_id")) == bool(body.get("asset_id")):
        raise Invalid("catalog.assign.no_owner", "assign to a character or an asset")
    animation = (body.get("animation") or "").strip() or None
    if animation and use != "sheet":
        raise Invalid("catalog.assign.animation_unnamed", "an animation is named on a sheet")
    owner = (
        {"character_id": body["character_id"]}
        if body.get("character_id")
        else {"asset_id": body["asset_id"]}
    )
    return service.assign(
        owner,
        body["anim_type_id"],
        body.get("directions") or [""],
        FIELDS[use],
        entry["id"],
        what_it_says(entry, animation),
        replace=bool(body.get("replace")),
        anim_name=animation,
    )
