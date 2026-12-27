"""A frame set's anchors (``anchors.json``: pivots, hit boxes, named points) taken along to a set
made from it.

They are kept by the frames' names, and a new set names its frames itself: each says in its
manifest row which frame it was made from (``copied_from``, ``mirrored_from``, ``derived_from``),
and the marks follow that. A copy and a recolour move no pixel, so the marks hold as they are; a
mirrored copy's are turned over with its frames.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import TypedDict, cast

from PIL import Image

from sprite_workbench import anchors
from sprite_workbench.crop import moved_anchors
from sprite_workbench.versions import Versions


class Marks(TypedDict):
    """An anchors document: the points the set lists, and each frame's marks by its file stem."""

    version: int
    points: list[str]
    frames: dict[str, dict[str, object]]


def held(versions: Versions, *, current: bool = True) -> Marks:
    """The anchors of the set's current version: beside its frames, else what edit holds. With
    ``current`` False, those of its first."""
    places = [versions.folder_of(1)]
    if current or versions.current == 1:
        places = [versions.current_folder(), versions.cutouts, versions.edit_folder()]
    found = next((place for place in places if (place / anchors.FILE).is_file()), None)
    return cast(Marks, anchors.empty() if found is None else anchors.read(found))


def flipped(marks: Marks, files: Sequence[Path], flip: str) -> Marks:
    """``marks`` turned over as the pictures ``files`` they lie on are (``flip``: ``horizontal``,
    else ``vertical``)."""
    stems: list[str] = []
    moves: list[tuple[float, float, float, float]] = []
    sizes: list[tuple[int, int]] = []
    for file in files:
        if file.stem not in marks["frames"]:
            continue
        with Image.open(file) as opened:
            width, height = opened.size
        stems.append(file.stem)
        moves.append((-1, 1, width, 0) if flip == "horizontal" else (1, -1, 0, height))
        sizes.append((width, height))
    return cast(Marks, moved_anchors(marks, stems, moves, sizes))


def carry(marks: Marks, made: Mapping[str, object], came_from: str) -> None:
    """``marks``, a source set's, beside the frames of the set ``made`` from it (its manifest and
    ``path``), each under the name its frame has there: ``came_from`` is the field of a frame's
    row that says which one it was. A set added to keeps the marks it had."""
    source = cast("Mapping[str, object]", made["source"])["set"]
    frames: dict[str, dict[str, object]] = {}
    for row in cast("Sequence[Mapping[str, object]]", made["frames"]):
        of, _, file = str(row.get(came_from) or "").rpartition("/")
        entry = marks["frames"].get(Path(file).stem)
        if of == source and entry:
            frames[Path(str(row["file"])).stem] = entry
    if not frames:
        return
    here = Path(str(made["path"]))
    kept = cast(Marks, anchors.read(here))
    points = list(dict.fromkeys([*kept["points"], *marks["points"]]))
    anchors.write(here, {**kept, "points": points, "frames": {**frames, **kept["frames"]}})
