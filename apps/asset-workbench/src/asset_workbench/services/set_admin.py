"""What a frame set holds on disk and what removing it deletes, for any project's folder.

The set bar asks this of the open project; the frame sets place asks it of every known
project, open or not, so it works from a folder and its output root rather than a Studio.
"""

from __future__ import annotations

import json
import shutil
from glob import escape as glob_escape
from pathlib import Path
from typing import TYPE_CHECKING

from sprite_workbench import work as kept_work
from sprite_workbench.web.errors import Missing
from workbench_events import Removed

from .. import frameset
from ..events import EventLog

if TYPE_CHECKING:
    from .registry import Registry


def outputs(output_root: Path, name: str) -> dict[str, list[Path]]:
    """What the stages wrote for a set, by kind: they key their folders by the set's name.

    Everything here goes with the set, so a new set of the same name starts with nothing."""
    root = Path(output_root)
    found = {
        "picks": [root / "picked" / name],
        "cutouts": [root / "cutouts" / name],
        "sheets": [root / "sheets" / f"{name}.png", root / "sheets" / f"{name}.json"],
        "animations": sorted((root / "anims").glob(f"{glob_escape(name)}.*"))
        if (root / "anims").is_dir()
        else [],
        # Compose's scene of the set (its layers file, the pictures dropped on it, its drawn
        # cache) and the pictures added to its sheet in pack.
        "scenes": [
            root / "compose" / f"{name}.json",
            root / "compose" / f"{name}-images",
            root / "compose" / f"{name}-drawn",
        ],
        "pictures": [root / "pack" / f"{name}-pictures"],
    }
    return {kind: [p for p in paths if p.exists()] for kind, paths in found.items()}


def _files(paths: list[Path]) -> int:
    return sum(
        len([f for f in p.iterdir() if f.is_file() and f.suffix.lower() in frameset.IMAGE_SUFFIXES])
        if p.is_dir()
        else 1
        for p in paths
    )


def joined_into(output_root: Path, name: str) -> list[str]:
    """The other sets whose sheet holds this set's frames: pack joined it in, and the sheet's
    atlas says so (its ``sets``). Those sheets stay as packed, but cannot be packed again with it."""
    found = []
    for atlas in sorted((Path(output_root) / "sheets").glob("*.json")):
        if atlas.stem == name:
            continue
        try:
            spans = json.loads(atlas.read_text(encoding="utf-8")).get("sets") or []
        except (OSError, ValueError, AttributeError):
            continue
        if any(isinstance(span, dict) and span.get("set") == name for span in spans):
            found.append(atlas.stem)
    return found


def path_bytes(path: Path) -> int:
    """A file's size, or everything under a folder; 0 for a path that is not there."""
    if path.is_file():
        return path.stat().st_size
    return sum(f.stat().st_size for f in path.rglob("*") if f.is_file())


def footprint(folder: Path, output_root: Path, name: str) -> dict:
    """What removing a set would delete, for the page to say before it asks. KeyError if none."""
    try:
        frames = len(frameset.read_set(folder, name)["frames"])
    except (KeyError, ValueError):
        raise Missing("frameset.missing", "no frame set {name}", name=name) from None
    found = outputs(output_root, name)
    return {
        "name": name,
        "frames": frames,
        "picks": _files(found["picks"]),
        "cutouts": _files(found["cutouts"]),
        # Frames edit keeps hand work for, beside the cutouts (and gone with them).
        "hand_work": sum(kept_work.frames_kept(p) for p in found["cutouts"]),
        # Counted without the .json each writer leaves beside its file.
        "sheets": sum(p.suffix != ".json" for p in found["sheets"]),
        "animations": sum(p.suffix != ".json" for p in found["animations"]),
        "scenes": sum(p.suffix == ".json" for p in found["scenes"]),
        # The pictures a person added: on the sheet in pack, on the scene in compose.
        "pictures": _files(
            [*found["pictures"], *(p for p in found["scenes"] if p.name.endswith("-images"))]
        ),
        "made_from": [s["name"] for s in frameset.list_sets(folder) if s.get("from") == name],
        "joined_into": joined_into(output_root, name),
        "bytes": disk_bytes(folder, output_root, name),
    }


def disk_bytes(folder: Path, output_root: Path, name: str) -> int:
    """What the set and everything the stages built from it take on disk."""
    held = [
        frameset.set_path(folder, name),
        *(p for paths in outputs(output_root, name).values() for p in paths),
    ]
    return sum(path_bytes(p) for p in held if p.exists())


def breakdown(folder: Path, output_root: Path, name: str) -> dict[str, int]:
    """Bytes a set takes, by what holds them: its own frames and each stage's output."""
    found = outputs(output_root, name)
    return {
        "frames": path_bytes(frameset.set_path(folder, name))
        if frameset.set_path(folder, name).exists()
        else 0,
        "picks": sum(path_bytes(p) for p in found["picks"]),
        "cutouts": sum(path_bytes(p) for p in found["cutouts"]),
        # A sheet's added pictures count with the sheet, a composed scene with the animations.
        "sheets": sum(path_bytes(p) for p in [*found["sheets"], *found["pictures"]]),
        "animations": sum(path_bytes(p) for p in [*found["animations"], *found["scenes"]]),
    }


def remove(folder: Path, output_root: Path, name: str) -> dict:
    """Delete a set and what the stages built from it; the answer is what went. KeyError if none."""
    gone = footprint(folder, output_root, name)
    found = outputs(output_root, name)
    frameset.remove_set(folder, name)
    for paths in found.values():
        for path in paths:
            shutil.rmtree(path, ignore_errors=True) if path.is_dir() else path.unlink(
                missing_ok=True
            )
    return gone


def project_root(project: dict) -> Path:
    """Where a known project's stages write: its own output root, else out/ in its folder."""
    return Path(project.get("output_root") or Path(project["path"]) / "out")


def remove_in(registry: Registry, p: dict, name: str) -> dict:
    """Delete a set and what the stages built from it in a known project: through its studio
    when it is open, straight to the folder when it is not."""
    studio = registry.studio_at(p["path"])
    if studio is not None:
        return studio.remove_set(name)
    gone = remove(Path(p["path"]), project_root(p), name)
    EventLog(Path(p["path"])).record(Removed(set=name, frames=gone["frames"]))
    return gone
