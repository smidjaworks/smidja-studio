"""Clearing what an earlier save left in a stage's output folder.

A save allowed to overwrite writes into the folder an earlier save filled.
Writing over it file by file keeps every frame the new save has no name for:
three picks saved again as one would leave the other two behind, and edit,
pack and animate would read all three. So the earlier images and their
manifest go first. Only those: the folder is the stage's own, but anything
else in it was put there by hand.
"""

from __future__ import annotations

from pathlib import Path

from frame_picker.images import find_images


def clear_images(output: Path) -> int:
    """Delete the images and the manifest directly in ``output``; how many images went."""
    if not output.is_dir():
        return 0
    images = find_images(output)
    for path in images:
        path.unlink()
    (output / "manifest.json").unlink(missing_ok=True)
    return len(images)
