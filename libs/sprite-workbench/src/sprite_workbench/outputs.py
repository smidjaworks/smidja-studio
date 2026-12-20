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

from collections.abc import Callable, Iterable
from pathlib import Path

from frame_picker.images import find_images


def images_in(output: Path) -> list[Path]:
    """The images directly in ``output``; none when it is not there yet."""
    return find_images(output) if output.is_dir() else []


def ignores_case(folder: Path) -> bool:
    """Whether the file system holding ``folder`` takes a name in any case as the same file
    (Windows and macOS mostly, Linux not). Asked of the folder itself, not of the system: a
    folder's own name in the other case is looked up."""
    here = Path(folder).resolve()
    for part in (here, *here.parents):
        twin = part.with_name(part.name.swapcase())
        if twin.name != part.name:
            try:
                return twin.exists() and twin.samefile(part)
            except OSError:
                return False
    return False


def name_key(folder: Path) -> Callable[[str], str]:
    """How file names in ``folder`` are told apart: exactly, or without case where its file
    system does not tell case apart (a file written as ``Frame_1.png`` over ``frame_1.png``
    keeps its old name there)."""
    return str.casefold if ignores_case(folder) else str


def drop_stale(earlier: list[Path], written: Iterable[str]) -> int:
    """Delete the ``earlier`` images whose names are not among those ``written``; how many went."""
    if not earlier:
        return 0
    key = name_key(earlier[0].parent)
    kept = {key(name) for name in written}
    dropped = 0
    for path in earlier:
        if key(path.name) not in kept:
            path.unlink(missing_ok=True)
            dropped += 1
    return dropped
