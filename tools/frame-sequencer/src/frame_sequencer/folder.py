"""A folder's frames copied into another in the order they play.

Each copy is byte for byte its source, under a name that starts with its place
(``003_frame_000010_t0.417s.png``): the next tool sorts by name, so it reads them in this order,
and a frame named twice is there twice. ``manifest.json`` beside them says which frame each one is.
"""

from __future__ import annotations

import json
import os
import re
import shutil
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import TypedDict, cast

from .images import find_images
from .sequence import check_sequence

MANIFEST = "manifest.json"
ANCHORS_FILE = "anchors.json"  # a set's marks (sprite-packer's), kept by the frames' names
# The fewest digits a place is written with, so frames sort alike in tools that sort by letter.
PLACE_DIGITS = 3
_PLACED = re.compile(rf"\d{{{PLACE_DIGITS},}}_(.+)")


class Placed(TypedDict):
    """One frame of the sequence: its place, its frame's place in the folder read (both from 0),
    that frame's name and the name it is copied under."""

    place: int
    index: int
    source: str
    file: str


class Source(TypedDict):
    folder: str
    frames_found: int


class Manifest(TypedDict):
    source: Source
    sort: str
    order: list[int]
    anchors_left: bool
    frames: list[Placed]


def names_of(paths: Sequence[Path], order: Sequence[int]) -> list[str]:
    """What each frame of ``order`` is called: its place, then its own name."""
    digits = max(PLACE_DIGITS, len(str(len(order) - 1)))
    return [f"{place:0{digits}d}_{paths[index].name}" for place, index in enumerate(order)]


def own_name(name: str) -> str | None:
    """The name a frame had before it was put in its place (``003_frame_7`` was ``frame_7``), or
    None for a name with no place before it. A frame sequenced twice has two."""
    found = _PLACED.fullmatch(name)
    return found[1] if found else None


def sequence_folder(
    folder: str | Path,
    output: str | Path,
    order: Sequence[int],
    *,
    sort: str = "natural",
    dry_run: bool = False,
    on_progress: Callable[[int, int], None] | None = None,
) -> Manifest:
    """Copy the folder's frames named by ``order`` into ``output``, and answer the manifest.

    What an earlier run wrote there goes first, or its frames would play among these; any other
    file stays. A dry run checks the order and writes nothing.
    """
    folder, output = Path(folder), Path(output)
    paths = find_images(folder, sort=sort)
    if not paths:
        raise ValueError(f"no images found in {folder}")
    if output.resolve() == folder.resolve():
        raise ValueError("the frames cannot be written into the folder they are read from")
    chosen = check_sequence(order, len(paths))
    manifest: Manifest = {
        "source": {"folder": _seen_from(folder, output), "frames_found": len(paths)},
        "sort": sort,
        "order": chosen,
        "anchors_left": (folder / ANCHORS_FILE).is_file(),
        "frames": [
            {"place": place, "index": index, "source": paths[index].name, "file": name}
            for place, (index, name) in enumerate(zip(chosen, names_of(paths, chosen)))
        ],
    }
    if not dry_run:
        _write(output, manifest, paths, on_progress)
    return manifest


def _write(
    output: Path,
    manifest: Manifest,
    paths: Sequence[Path],
    on_progress: Callable[[int, int], None] | None,
) -> None:
    output.mkdir(parents=True, exist_ok=True)
    _drop_earlier(output)
    frames = manifest["frames"]
    for done, frame in enumerate(frames, start=1):
        shutil.copy2(paths[frame["index"]], output / frame["file"])
        if on_progress is not None:
            on_progress(done, len(frames))
    (output / MANIFEST).write_text(json.dumps(manifest, indent=2), encoding="utf-8", newline="\n")


def _drop_earlier(output: Path) -> None:
    """The frames an earlier run's manifest says it wrote into ``output``, removed: only those,
    and only by a plain name, so nothing outside the folder can be meant. A manifest of another
    tool, which has no ``order``, names nothing here."""
    try:
        held: object = json.loads((output / MANIFEST).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return
    if not isinstance(held, dict) or "order" not in held:
        return
    rows = cast("dict[str, object]", held).get("frames")
    for row in cast("list[object]", rows) if isinstance(rows, list) else []:
        name = cast("dict[str, object]", row).get("file") if isinstance(row, dict) else None
        if isinstance(name, str) and name == Path(name).name:
            (output / name).unlink(missing_ok=True)


def _seen_from(folder: Path, output: Path) -> str:
    """The source folder as a path from the manifest's own folder (absolute across drives)."""
    try:
        return Path(os.path.relpath(folder.resolve(), output.resolve())).as_posix()
    except ValueError:
        return folder.resolve().as_posix()
