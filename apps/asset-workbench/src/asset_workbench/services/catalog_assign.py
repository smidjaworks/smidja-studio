"""A real sheet or animation from the library, assigned to an anim type of a character or an asset."""

from __future__ import annotations

import json
from pathlib import Path

from .catalog_service import CatalogService
from .gallery_service import GalleryService

FIELDS = {"sheet": "sheet_ref", "animation": "anim_ref"}


def what_it_says(entry: dict) -> dict:
    """What a library entry tells a slot about itself: frames, fps, frame size, and the frame
    set it was built from. Read from the entry and the manifest beside its file; what neither
    says is left out."""
    found: dict = {"frames": entry.get("count")}
    try:
        manifest = json.loads(Path(entry.get("manifest_file") or "").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        manifest = {}
    if entry["kind"] == "animation":
        found["frame_w"], found["frame_h"] = entry.get("width"), entry.get("height")
        timing = manifest.get("animation") or {}
        if timing.get("frames") and timing.get("duration_ms"):
            found["fps"] = max(1, round(timing["frames"] * 1000 / timing["duration_ms"]))
    else:
        cell = (manifest.get("sheet") or {}).get("cell") or {}
        found["frame_w"], found["frame_h"] = cell.get("width"), cell.get("height")
        # The sheet's first animation; a sheet saved before they had names carries one "animation".
        first = (manifest.get("animations") or [None])[0]
        if first and first.get("durations"):
            found["fps"] = max(1, round(len(first["durations"]) * 1000 / sum(first["durations"])))
        else:
            found["fps"] = (manifest.get("animation") or {}).get("fps")
    provenance = entry.get("provenance") or {}
    if provenance.get("set") and provenance.get("project_path"):
        found["source"] = {"kind": "frameset", "ref": provenance["set"], "project": provenance["project_path"]}
    return {key: value for key, value in found.items() if value}


def assign(service: CatalogService, gallery: GalleryService, body: dict) -> list[dict]:
    entry = gallery.entry(body["entry_id"])
    if entry is None:
        raise KeyError("no such entry in the library")
    use = body.get("use") or entry.get("kind")
    if use not in FIELDS:
        raise ValueError("only a sheet or an animation can be assigned to an anim type")
    if bool(body.get("character_id")) == bool(body.get("asset_id")):
        raise ValueError("assign to a character or an asset")
    owner = {"character_id": body["character_id"]} if body.get("character_id") else {"asset_id": body["asset_id"]}
    return service.assign(
        owner, body["anim_type_id"], body.get("directions") or [""], FIELDS[use], entry["id"],
        what_it_says(entry), replace=bool(body.get("replace")),
    )
