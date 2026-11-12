"""A picture chosen for a board: a render copied in, a library entry pointed at, or a file's bytes
kept as the board's own. ``POST /board/picture`` answers it for the page, and the agent tools put
it on a board themselves (``board_tools/media.py``)."""

from __future__ import annotations

from pathlib import Path
from typing import NotRequired, TypedDict

from PIL import Image

from comfy_batch import media_of
from sprite_workbench.web.errors import Invalid, Missing

from ... import media as media_kinds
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


class Listed(TypedDict):
    """One thing the game has to put on a board, as ``list_pictures`` answers it."""

    render_id: NotRequired[str]
    library_id: NotRequired[str]
    name: str
    kind: str
    kept: bool
    starred: bool
    tags: list[str]
    prompt: NotRequired[str]


# How much of a prompt a row carries: enough to tell two renders apart.
PROMPT_START = 160


def _row(found: dict, kind: str, render_id: str | None, library_id: str | None) -> Listed:
    """A render or a library entry as a row, with the ids it has."""
    row: Listed = {
        "name": found.get("label") or Path(found["file"]).stem[:120],
        "kind": kind,
        "kept": bool(library_id),
        "starred": bool(found.get("starred")),
        "tags": list(found.get("tags") or []),
    }
    if render_id:
        row["render_id"] = render_id
    if library_id:
        row["library_id"] = library_id
    words = " ".join((found.get("prompt") or "").split())
    if words:
        row["prompt"] = words if len(words) <= PROMPT_START else words[: PROMPT_START - 1] + "…"
    return row


def listed(studio: Studio, gallery: GalleryService) -> list[Listed]:
    """What the open game has to put on a board: its renders, the newest first, each with the
    library entry it was kept as, then the library's other kept entries, the newest first."""
    here = str(Path(studio.folder).resolve())
    entries = [e for e in gallery.annotated_entries() if e["exists"]]
    kept_as = {
        e["render_id"]: e["id"]
        for e in entries
        if e.get("render_id") and e.get("project_path") in (here, None)
    }
    rows: list[Listed] = []
    shown: set[str | None] = set()
    for image in reversed(studio.generate.snapshot()):
        kind = media_kinds.library_kind(image.get("media") or media_of(image["file"]))
        library_id = kept_as.get(image["id"])
        shown.add(library_id)
        rows.append(_row(image, kind, image["id"], library_id))
    others = [e for e in reversed(entries) if e["id"] not in shown]
    return rows + [_row(e, e["kind"], None, e["id"]) for e in others]


def file_of(studio: Studio, gallery: GalleryService, source: Source) -> Path:
    """The file a picture item's ``source`` names."""
    if source["kind"] == "library":
        entry = gallery.entry(source["ref"])
        if entry is None or not Path(entry["file"]).is_file():
            raise Missing("library.missing", "no library entry {id}", id=source["ref"])
        return Path(entry["file"])
    return studio.boards.picture_file(source["ref"])
