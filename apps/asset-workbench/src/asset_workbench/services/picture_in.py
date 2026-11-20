"""One picture handed to a ComfyUI run (describe it, suggest its tags, split it into layers).

The page names it as a render of the open game, a library entry or a dropped file; the run takes
its bytes and a file name whose suffix tells ComfyUI what it is. Which of them a place offers,
and how it refuses a picture that will not do, is the place's own: the codes are handed in.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from pathlib import Path
from typing import NamedTuple

from comfy_batch import media_of
from sprite_workbench.web.errors import Invalid, Refusal
from workbench_files import Reason, Refused

from .. import uploads
from ..web.wire import Upload
from .gallery_service import GalleryService


class PictureIn(NamedTuple):
    """The picture's bytes, the name ComfyUI is handed (``<prefix><suffix>``), the name it is
    shown by (a job's label), and the library entry it is (None for a render or a file)."""

    data: bytes
    filename: str
    shown: str
    entry_id: str | None


def one_picture(
    gallery: GalleryService,
    image_of: Callable[[str], Mapping[str, object]],
    *,
    render_id: str | None = None,
    library_id: str | None = None,
    upload: Upload | None = None,
    prefix: str,
    not_read: Callable[[Refused], Refusal],
    not_a_picture: Refusal,
    file_gone: Refusal,
) -> PictureIn:
    """The picture named by ``upload``, else ``render_id`` (``image_of`` finds the render), else
    ``library_id``; the caller has made sure one is named. A dropped file is refused as
    ``not_read`` says (``uploads.DROPPED_FILE``); a render or an entry that is no picture as
    ``not_a_picture``, one whose file is gone as ``file_gone``."""
    if upload is not None:
        data = uploads.read(uploads.DROPPED_FILE, upload.name, upload.data, not_read).data
        suffix = Path(upload.name).suffix.lower() or ".png"
        return PictureIn(data, f"{prefix}{suffix}", upload.name, None)
    entry_id = None
    if render_id:
        file = Path(str(image_of(render_id)["file"]))
    else:
        entry = gallery.require(library_id or "")
        file, entry_id = Path(entry["file"]), str(entry["id"])
    if media_of(file.name) != "image":
        raise not_a_picture
    if not file.is_file():
        raise file_gone
    return PictureIn(
        file.read_bytes(), f"{prefix}{file.suffix.lower() or '.png'}", file.name, entry_id
    )


def _not_described(refused: Refused) -> Refusal:
    """Why a dropped file is not read to be described, in the API's codes."""
    if refused.reason is Reason.TOO_LARGE:
        return Invalid("describe.too_large", "that file is too large to describe")
    return Invalid("source.unreadable", "the dropped file could not be read")


def picture_to_describe(
    gallery: GalleryService,
    image_of: Callable[[str], Mapping[str, object]],
    *,
    render_id: str | None = None,
    library_id: str | None = None,
    upload: Upload | None = None,
    prefix: str,
) -> PictureIn:
    """``one_picture`` for the describe model (a describe, a tag suggestion), refused in
    describe's words."""
    return one_picture(
        gallery,
        image_of,
        render_id=render_id,
        library_id=library_id,
        upload=upload,
        prefix=prefix,
        not_read=_not_described,
        not_a_picture=Invalid(
            "describe.not_a_picture",
            "describe reads a picture, and that is a video clip or an audio track",
        ),
        file_gone=Invalid("source.file_gone", "that image's file is gone"),
    )
