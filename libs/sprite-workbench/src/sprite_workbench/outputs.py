"""Dropping what an earlier save left in a stage's output folder.

A save allowed to overwrite writes into the folder an earlier save filled.
Writing over it file by file keeps every frame the new save has no name for:
three picks saved again as one would leave the other two behind, and edit,
pack and animate would read all three. So the earlier images the new save did
not write go once it has written. After, not before: a save that fails part
way leaves the earlier set whole instead of half gone. Only images: the folder
is the stage's own, but anything else in it was put there by hand.
"""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path

from frame_picker.images import find_images


def images_in(output: Path) -> list[Path]:
    """The images directly in ``output``; none when it is not there yet."""
    return find_images(output) if output.is_dir() else []


def drop_stale(earlier: list[Path], written: Iterable[str]) -> int:
    """Delete the ``earlier`` images whose names are not among those ``written``; how many went."""
    # Compared without case: the file systems this runs on mostly do the same.
    kept = {name.casefold() for name in written}
    dropped = 0
    for path in earlier:
        if path.name.casefold() not in kept:
            path.unlink(missing_ok=True)
            dropped += 1
    return dropped
