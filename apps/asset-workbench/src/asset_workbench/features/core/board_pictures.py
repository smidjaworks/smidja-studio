"""A picture chosen for a board: a render copied in, a library entry pointed at, or a file's bytes
kept as the board's own. ``POST /board/picture`` answers it for the page, and the agent tools put
it on a board themselves (``board_tools/media.py``)."""

from __future__ import annotations

from pathlib import Path

from PIL import Image

from comfy_batch import media_of
from sprite_workbench.web.errors import Invalid, Missing

from ...board_shapes import Source
from ...services.gallery_service import GalleryService
from ...studio import Studio


def _size(path: Path) -> tuple[int, int]:
    try:
        with Image.open(path) as img:
            return img.width, img.height
    except OSError:
        raise Invalid("board.picture.not_on_disk", "that is no picture on disk") from None


def uploaded(studio: Studio, name: str, data: bytes) -> dict:
    """{source, w, h, name, file} for a file's bytes, kept as a board file."""
    return {
        **studio.boards.keep_picture(data),
        "name": Path(name).stem[:120],
        "file": Path(name).name,
    }


def rendered(studio: Studio, render_id: str) -> dict:
    """{source, w, h, name, file} for a render of the open game, copied in."""
    file = Path(studio.generate.image(render_id)["file"])  # KeyError: gone
    if media_of(file.name) != "image" or not file.is_file():
        raise Invalid("board.picture.render_not_image", "that render is no picture")
    return uploaded(studio, file.name, file.read_bytes())


def from_library(gallery: GalleryService, library_id: str) -> dict:
    """{source, w, h, name, file} for a library entry, pointed at."""
    entry = gallery.entry(library_id)
    if entry is None:
        raise Missing("library.missing", "no library entry {id}", id=library_id)
    file = Path(entry["file"])
    if media_of(file.name) != "image" or not file.is_file():
        raise Invalid("board.picture.library_not_image", "that library entry is no picture")
    w, h = _size(file)
    return {
        "source": {"kind": "library", "ref": entry["id"]},
        "w": w,
        "h": h,
        "name": file.stem[:120],
        "file": file.name,
    }


def file_of(studio: Studio, gallery: GalleryService, source: Source) -> Path:
    """The file a picture item's ``source`` names."""
    if source["kind"] == "library":
        entry = gallery.entry(source["ref"])
        if entry is None or not Path(entry["file"]).is_file():
            raise Missing("library.missing", "no library entry {id}", id=source["ref"])
        return Path(entry["file"])
    return studio.boards.picture_file(source["ref"])
