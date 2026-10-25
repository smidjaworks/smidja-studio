"""The board place: the open game's ideas, read and written whole, and the pictures put on it.

The board is ``board.py``'s: items (pictures, markdown notes, colour swatches, groups) and the
relations drawn between them. A picture put on it is a library entry pointed at, or a file of the
board's own: a dropped or pasted file, or a render copied so the gallery can let go of it.
An empty board can be started from a sentence, which the writer turns into notes and a palette.
"""

from __future__ import annotations

import base64
import binascii
from pathlib import Path

from comfy_batch import media_of
from fastapi import APIRouter, Depends
from fastapi.responses import FileResponse
from PIL import Image
from pydantic import BaseModel, Field

from ...services.board_writer import MAX_SENTENCE, start_from_sentence
from ...services.gallery_service import GalleryService
from ...services.llm_service import LlmService
from ...studio import Studio
from ..deps import get_gallery, get_llm, get_studio
from .describe import MAX_UPLOAD_BYTES

router = APIRouter(prefix="/board")


class BoardBody(BaseModel):
    """The whole board. What cannot be kept (an unknown kind, a relation to an item not there) is left out."""

    items: list[dict] = Field(default_factory=list, max_length=2000)
    edges: list[dict] = Field(default_factory=list, max_length=4000)


class BoardUpload(BaseModel):
    name: str = Field(max_length=200)
    data: str  # base64, as a FileReader hands it over


class BoardPictureBody(BaseModel):
    """One picture to put on the board: a render of the game, a library entry or a dropped file."""

    render_id: str | None = None
    library_id: str | None = None
    upload: BoardUpload | None = None


class SentenceBody(BaseModel):
    sentence: str = Field(min_length=1, max_length=MAX_SENTENCE)


@router.get("/board.json")
def read(studio: Studio = Depends(get_studio)) -> dict:
    return studio.board.read()


@router.put("/board.json")
def write(body: BoardBody, studio: Studio = Depends(get_studio)) -> dict:
    return studio.board.write(body.model_dump())


def _size(path: Path) -> tuple[int, int]:
    try:
        with Image.open(path) as img:
            return img.width, img.height
    except OSError:
        raise ValueError("that is no picture on disk") from None


@router.post("/picture")
def picture(body: BoardPictureBody, studio: Studio = Depends(get_studio),
            gallery: GalleryService = Depends(get_gallery)) -> dict:
    """{source, w, h, name} for a picture item. Places nothing: the page saves the board."""
    if sum(x is not None for x in (body.render_id, body.library_id, body.upload)) != 1:
        raise ValueError("choose one picture")
    if body.upload is not None:
        try:
            data = base64.b64decode(body.upload.data, validate=True)
        except (binascii.Error, ValueError):
            raise ValueError("the dropped file could not be read") from None
        if len(data) > MAX_UPLOAD_BYTES:
            raise ValueError("that file is too large for the board")
        return {**studio.board.keep_picture(data), "name": Path(body.upload.name).stem[:120]}
    if body.render_id is not None:
        file = Path(studio.generate.image(body.render_id)["file"])  # KeyError: gone
        if media_of(file.name) != "image" or not file.is_file():
            raise ValueError("that render is no picture")
        return {**studio.board.keep_picture(file.read_bytes()), "name": file.stem[:120]}
    entry = gallery.entry(body.library_id)
    if entry is None:
        raise KeyError(f"no library entry {body.library_id}")
    file = Path(entry["file"])
    if media_of(file.name) != "image" or not file.is_file():
        raise ValueError("that library entry is no picture")
    w, h = _size(file)
    return {"source": {"kind": "library", "ref": entry["id"]}, "w": w, "h": h, "name": file.stem[:120]}


@router.get("/picture/{name}")
def picture_file(name: str, studio: Studio = Depends(get_studio)) -> FileResponse:
    return FileResponse(studio.board.picture_file(name))


@router.post("/from-sentence")
def from_sentence(body: SentenceBody, llm: LlmService = Depends(get_llm)) -> dict:
    """{notes: [{title, text}], colours} written from one sentence. Places nothing: the page does."""
    completer = llm.completer()
    with llm.explaining():
        return start_from_sentence(completer, body.sentence)
