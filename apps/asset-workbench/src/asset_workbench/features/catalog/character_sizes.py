"""How tall a catalog character stands in the frame sets it is linked to.

An animation of a character links to a frame set (kind ``frameset``, the project's folder and
the set's name). The character's sets are measured here with ``sprite_workbench.size`` -- each
frame's character box, on a shrunk copy -- and summarised as a median per set, so the catalog
can show "2 sets · 62-64 px" next to the height the character is meant to stand at. Measuring
reads every frame, so a set is measured once per state of its files.
"""

from __future__ import annotations

import threading
from pathlib import Path

from PIL import Image

from sprite_workbench.size import Measure, measure, median_height
from sprite_workbench.web.errors import Invalid, Missing

from ... import frameset
from ...services.registry import Registry
from ...sources import same_path
from .catalog_links import known_project, set_named

SIDE = 320  # px: frames are measured on a copy this long on its longest side
KEPT = 64  # sets remembered; a measure is a few ints per frame

_lock = threading.Lock()
_measured: dict[tuple, list[Measure]] = {}


def _frames_of(folder: Path) -> list[Path]:
    try:
        return frameset.image_files(folder)
    except OSError:
        return []


def measures(folder: Path) -> list[Measure]:
    """Every frame of the folder measured, kept until a file in it changes."""
    files = _frames_of(folder)
    signature = (
        str(folder),
        tuple((f.name, f.stat().st_mtime_ns, f.stat().st_size) for f in files),
    )
    with _lock:
        held = _measured.get(signature)
    if held is not None:
        return held
    found = []
    for path in files:
        with Image.open(path) as opened:
            found.append(measure(opened.convert("RGBA"), max_side=SIDE))
    with _lock:
        _measured[signature] = found
        while len(_measured) > KEPT:
            _measured.pop(next(iter(_measured)))
    return found


def set_size(folder: Path) -> dict | None:
    """One set's character height: its frame count, and the median, shortest and tallest of the
    frames that have a character in them. None for a folder with no frames or no character."""
    heights = [m.height for m in measures(folder) if m.height]
    if not heights:
        return None
    return {
        "frames": len(heights),
        "median": median_height(measures(folder)),
        "min": min(heights),
        "max": max(heights),
    }


def character_sizes(snapshot: dict, character_id: str, registry: Registry) -> dict:
    """The sets a character's animations link to, each measured, and the spread across them.

    KeyError when there is no such character. A link to a set that has gone, or to a project
    the workbench no longer knows, is left out rather than failing the whole answer.
    """
    character = next((c for c in snapshot["characters"] if c["id"] == character_id), None)
    if character is None:
        raise Missing("character.missing", "no character {id}", id=character_id)
    links: dict[tuple[str, str], None] = {}
    for animation in snapshot["animations"]:
        source = animation.get("source")
        if (
            animation["character_id"] == character_id
            and source
            and source["kind"] == "frameset"
            and source.get("project")
        ):
            links[(source["project"], source["ref"])] = None
    sets = []
    for project_path, name in links:
        try:
            project = known_project(registry, project_path)
        except KeyError:
            continue
        held = set_named(project, name)
        found = set_size(Path(held["path"])) if held else None
        if found:
            sets.append({"name": name, "project": project_path, "label": project["label"], **found})
    medians = [s["median"] for s in sets]
    return {
        "character_id": character_id,
        "standing": character.get("effective_height"),
        "own": character.get("standing_height"),
        "sets": sets,
        "median": median_height([Measure((0, 0, 1, m)) for m in medians]) if medians else None,
        "min": min(medians) if medians else None,
        "max": max(medians) if medians else None,
    }


def standing_for(snapshot: dict, project_path: str, set_name: str | None) -> dict:
    """The character the open frame set belongs to, by the animations that link to it, and the
    height it stands at. ``character`` is None when no animation links the set or none of its
    characters has a height."""
    none = {"character": None, "height": None}
    if not set_name:
        return none
    ids = []
    for animation in snapshot["animations"]:
        source = animation.get("source")
        if (
            source
            and source["kind"] == "frameset"
            and source["ref"] == set_name
            and source.get("project")
            and same_path(source["project"], project_path)
            and animation["character_id"]
            and animation["character_id"] not in ids
        ):
            ids.append(animation["character_id"])
    for character_id in ids:
        character = next((c for c in snapshot["characters"] if c["id"] == character_id), None)
        if character and character.get("effective_height"):
            return {
                "character": {"id": character["id"], "name": character["name"]},
                "height": character["effective_height"],
            }
    return none


def portrait_height(snapshot: dict, character_id: str, entry_of) -> dict:
    """How tall the character stands in its portrait, in the portrait's pixels: its silhouette's
    box (``size.measure``: the picture's own cut, else a default background cut). For a character
    with no frame sets yet, the standing height to start from.

    Missing when there is no such character or its picture is gone; Invalid when it has no
    portrait from the library or nothing stands out of the picture's background.
    """
    character = next((c for c in snapshot["characters"] if c["id"] == character_id), None)
    if character is None:
        raise Missing("character.missing", "no character {id}", id=character_id)
    portrait = character.get("portrait") or {}
    if portrait.get("kind") != "library":
        raise Invalid(
            "catalog.no_portrait",
            "{name} has no portrait from the assets to measure",
            name=character["name"],
        )
    entry = entry_of(portrait["ref"])
    if entry is None or not entry.get("file"):
        raise Missing(
            "library.image_missing", "no such image in the library: {id}", id=portrait["ref"]
        )
    try:
        with Image.open(Path(entry["file"])) as image:
            found = measure(image, max_side=1024)
            size = image.size
    except OSError:
        raise Missing(
            "library.image_missing", "no such image in the library: {id}", id=portrait["ref"]
        ) from None
    if not found.height:
        raise Invalid(
            "catalog.portrait_not_measured",
            "nothing stands out of the portrait's background to measure",
        )
    return {
        "height": found.height,
        "width": found.width,
        "picture": {"width": size[0], "height": size[1]},
    }
