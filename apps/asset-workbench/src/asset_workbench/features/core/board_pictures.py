"""A picture chosen for a board: a render copied in, a library entry pointed at, or a file's bytes
kept as the board's own. ``POST /board/picture`` answers it for the page, and the agent tools put
it on a board themselves (``board_tools/media.py``). A library entry that is a track is answered
as a sound (``kind: "sound"``), which the board keeps as a thing of its own kind."""

from __future__ import annotations

from pathlib import Path
from typing import NotRequired, TypedDict

from comfy_batch import media_of
from sprite_workbench.web.errors import Gone, Invalid

from ... import media as media_kinds
from ...board_shapes import Source
from ...gallery import manifest_of
from ...services import picture_file
from ...services.asset_search import AssetSearch
from ...services.gallery_service import GalleryService, shown_name
from ...studio import Studio


def _size(path: Path) -> tuple[int, int]:
    size = picture_file.size_of(path)
    if size is None:
        raise Invalid("board.picture.not_on_disk", "that is no picture on disk")
    return size


def uploaded(studio: Studio, name: str, data: bytes) -> dict:
    """{source, w, h, name, file} for a file's bytes, kept as a board file."""
    return {
        **studio.boards.keep_picture(data),
        "name": Path(name).stem[:120],
        "file": Path(name).name,
    }


def rendered(studio: Studio, render_id: str) -> dict:
    """{source, w, h, name, file} for a render of the open game, copied in."""
    file = render_file(studio, render_id)[0]
    return uploaded(studio, file.name, file.read_bytes())


def render_file(studio: Studio, render_id: str) -> tuple[Path, str]:
    """The picture file of a render of the open game, and its name as shown. One not held is
    ``render.missing``, one whose file is gone ``render.file_gone``; one that is no picture (a
    clip) is refused."""
    image = studio.generate.image(render_id)
    file = Path(image["file"])
    if not file.is_file():
        raise Gone("render.file_gone", "that render's file is gone from the disk")
    if media_of(file.name) != "image":
        raise Invalid("board.picture.render_not_image", "that render is no picture")
    return file, shown_name(image)


def library_file(gallery: GalleryService, library_id: str) -> tuple[Path, str]:
    """The picture file of a library entry (a sheet's whole file), and its name as shown. One
    not there is ``library.missing``, one whose file is gone ``library.file_gone``; a clip or a
    track is refused."""
    entry = gallery.require(library_id)
    file = Path(entry["file"])
    if not file.is_file():
        raise Gone("library.file_gone", "that picture's file is gone from the disk")
    if media_of(file.name) != "image":
        raise Invalid("board.picture.library_not_image", "that library entry is no picture")
    return file, shown_name(entry)


def _sheet_frame(entry: dict) -> tuple[int, int] | None:
    """The size of one frame of a library sheet, untrimmed, from the atlas beside it: the
    largest its frames say, as the page plays them. None for a sheet with no frames to play."""
    frames = [f for f in manifest_of(entry).get("frames") or [] if isinstance(f, dict)]
    sizes = [
        (
            int((f.get("source") or {}).get("w") or f["w"]),
            int((f.get("source") or {}).get("h") or f["h"]),
        )
        for f in frames
        if f.get("w") and f.get("h")
    ]
    if not sizes:
        return None
    return max(w for w, _ in sizes), max(h for _, h in sizes)


# A sound's card as it is put on a board: room for its name over its line (the page's kinds.tsx).
SOUND_W, SOUND_H = 240, 64


def _sound(entry: dict, file: Path) -> dict:
    """{kind: "sound", source, w, h, name, file} for a library track: named as the library labels
    it, else by its file; ``w`` and ``h`` are its card's."""
    return {
        "kind": "sound",
        "source": {"kind": "library", "ref": entry["id"]},
        "w": SOUND_W,
        "h": SOUND_H,
        "name": shown_name(entry),
        "file": file.name,
    }


def from_library(gallery: GalleryService, library_id: str) -> dict:
    """{source, w, h, name, file} for a library entry, pointed at. An animation file or a sheet
    says what it is in its ``source`` (``media``), so the board plays it, and its size is one
    frame's, not the whole sheet's. A track is answered as a sound (:func:`_sound`). One whose
    file is gone is ``library.file_gone``."""
    entry = gallery.require(library_id)
    file = Path(entry["file"])
    if not file.is_file():
        raise Gone("library.file_gone", "that picture's file is gone from the disk")
    if media_of(file.name) == "audio":
        return _sound(entry, file)
    if media_of(file.name) != "image":
        raise Invalid("board.picture.library_not_image", "that library entry is no picture")
    w, h = _size(file)
    source: Source = {"kind": "library", "ref": entry["id"]}
    frame = _sheet_frame(entry) if entry.get("kind") == "sheet" else None
    if entry.get("kind") == "animation":
        source["media"] = "animation"
    elif frame:
        source["media"] = "sheet"
        w, h = frame
    return {
        "source": source,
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
        "name": shown_name(found),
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


def listed(
    studio: Studio, gallery: GalleryService, assets: AssetSearch, text: str = ""
) -> list[Listed]:
    """What the open game has to put on a board: its renders, the newest first, each with the
    library entry it was kept as, then the library's other kept entries, the newest first.
    ``text`` keeps those the assets' search box finds (:func:`fitting`)."""
    rows = _all_listed(studio, gallery)
    return fitting(rows, studio, assets, text) if text.strip() else rows


def fitting(rows: list[Listed], studio: Studio, assets: AssetSearch, text: str) -> list[Listed]:
    """The rows the assets' search box finds for ``text`` (``library_query``: words in the
    name, prompt or tags, ``tag:``, ``kind:``, ``starred:yes`` ...), in every review state, so a
    render not kept is found as a kept one is. A render the assets have no row for yet is not
    found by any text."""
    here = str(Path(studio.folder).resolve())
    found = assets.search(text, studio=studio)["entries"]
    library_ids = {entry["id"] for entry in found}
    render_ids = {
        entry["render_id"]
        for entry in found
        if entry.get("render_id") and entry.get("project_path") in (here, None)
    }
    return [
        row
        for row in rows
        if row.get("library_id") in library_ids or row.get("render_id") in render_ids
    ]


def _kept_as(studio: Studio, entries: list[dict[str, object]]) -> dict[str, str]:
    here = str(Path(studio.folder).resolve())
    return {
        str(e["render_id"]): str(e["id"])
        for e in entries
        if e.get("render_id") and e.get("project_path") in (here, None)
    }


def kept_as(studio: Studio, gallery: GalleryService) -> dict[str, str]:
    """The library entry each render of the open game was kept as, by render id: what the
    render line's and the recipe runs' answers name beside the renders they made."""
    return _kept_as(studio, [e for e in gallery.annotated_entries() if e["exists"]])


def _all_listed(studio: Studio, gallery: GalleryService) -> list[Listed]:
    entries = [e for e in gallery.annotated_entries() if e["exists"]]
    kept_as = _kept_as(studio, entries)
    rows: list[Listed] = []
    shown: set[str | None] = set()
    images = studio.generate.every()
    tags = studio.generate.tags_of([str(image["id"]) for image in images])
    for image in reversed(images):
        image = {**image, "tags": tags.get(str(image["id"]), [])}
        kind = media_kinds.library_kind(image.get("media") or media_of(image["file"]))
        library_id = kept_as.get(str(image["id"]))
        shown.add(library_id)
        rows.append(_row(image, kind, image["id"], library_id))
    others = [e for e in reversed(entries) if e["id"] not in shown]
    return rows + [_row(e, e["kind"], None, e["id"]) for e in others]


def file_of(studio: Studio, gallery: GalleryService, source: Source) -> Path:
    """The file a picture item's ``source`` names."""
    if source["kind"] == "library":
        file = Path(gallery.require(source["ref"])["file"])
        if not file.is_file():
            raise Gone("library.file_gone", "that picture's file is gone from the disk")
        return file
    return studio.boards.picture_file(source["ref"])
