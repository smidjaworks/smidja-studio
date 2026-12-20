"""Finding, ordering and loading the source images.

Everything here is about turning a folder into an ordered list of :class:`Source`
records. The packing itself never touches the filesystem.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from PIL import Image

# What counts as a sprite. Deliberately narrow: a stray .txt or .psd in the
# folder should be skipped rather than blow up half way through a pack.
SUFFIXES = frozenset({".png", ".webp", ".gif", ".bmp", ".tga", ".jpg", ".jpeg", ".tif", ".tiff"})

SORTS = ("natural", "name", "mtime", "none")

_DIGITS = re.compile(r"(\d+)")


def natural_key(text: str) -> tuple:
    """Sort key that reads runs of digits as numbers.

    Plain lexicographic order puts ``frame_10`` before ``frame_9``, which
    silently scrambles an animation. This does not. Names that differ only
    by case (``Walk_1``, ``walk_1``) tie on the folded parts and are then
    ordered by the exact name, so the order is the same on every system.
    """
    parts = tuple(int(part) if part.isdigit() else part.lower() for part in _DIGITS.split(text))
    return (parts, text)


def sort_paths(paths: list[Path], sort: str = "natural") -> list[Path]:
    """Order the files the way the frames should appear on the sheet."""
    if sort == "natural":
        return sorted(paths, key=lambda p: natural_key(p.as_posix()))
    if sort == "name":
        return sorted(paths, key=Path.as_posix)
    if sort == "mtime":
        return sorted(paths, key=lambda p: (p.stat().st_mtime, natural_key(p.name)))
    if sort == "none":
        return list(paths)
    raise ValueError(f"sort must be one of {', '.join(SORTS)}")


def find_images(
    folder: str | Path, *, recursive: bool = False, sort: str = "natural"
) -> list[Path]:
    """Every image in ``folder``, in sprite order."""
    folder = Path(folder)
    if not folder.is_dir():
        raise NotADirectoryError(f"not a directory: {folder}")

    walk = folder.rglob("*") if recursive else folder.iterdir()
    found = [p for p in walk if p.is_file() and p.suffix.lower() in SUFFIXES]
    return sort_paths(found, sort)


@dataclass
class Source:
    """A loaded image, plus what trimming did to it."""

    path: Path
    image: Image.Image  # RGBA, cropped when trimming is on
    source_size: tuple[int, int]  # size before any trim
    offset: tuple[int, int]  # where the kept pixels sat in the source

    @property
    def name(self) -> str:
        return self.path.stem

    @property
    def size(self) -> tuple[int, int]:
        return self.image.size

    @property
    def trimmed(self) -> bool:
        return self.image.size != self.source_size


def trim_transparent(image: Image.Image) -> tuple[Image.Image, tuple[int, int]]:
    """Crop fully transparent borders, returning the crop and its offset.

    The bounding box comes from the alpha channel alone, so a transparent
    *white* border is cropped and an opaque black one is kept. Asking the
    channel directly rather than leaning on ``Image.getbbox()``, whose
    all-channels-versus-alpha-only default has moved between Pillow versions.
    """
    bbox = image.getchannel("A").getbbox()
    if bbox is None:
        # Nothing but transparency. Keep a 1x1 placeholder so the sprite still
        # has a box on the sheet and an entry in the atlas.
        return image.crop((0, 0, 1, 1)), (0, 0)
    return image.crop(bbox), (bbox[0], bbox[1])


def load(path: str | Path, *, trim: bool = False) -> Source:
    """Read one image as RGBA, optionally trimmed."""
    path = Path(path)
    with Image.open(path) as opened:
        image = opened.convert("RGBA")

    source_size = image.size
    offset = (0, 0)
    if trim:
        image, offset = trim_transparent(image)
    return Source(path=path, image=image, source_size=source_size, offset=offset)
