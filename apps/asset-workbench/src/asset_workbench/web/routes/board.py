"""The board place: the open game's boards, each read and written whole, and the pictures put on them.

A board is ``board.py``'s: items (pictures, markdown notes, colour swatches, groups) and the
relations drawn between them. A game has one or more (``Boards``): listed, made, renamed, removed
and brought back here; ``board.json`` is the active one, ``boards/{id}.json`` any one. A picture
put on a board is a library entry pointed at, or a file of the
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
from sprite_workbench.web.errors import Invalid, Missing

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


class NewBoardBody(BaseModel):
    """A new board: empty, or a copy of ``copy_of``'s things. No name: ``board N`` (a copy: ``<name> copy``)."""

    name: str = Field("", max_length=60)
    copy_of: str | None = None


class RenameBoardBody(BaseModel):
    name: str = Field(min_length=1, max_length=60)


class ActiveBoardBody(BaseModel):
    id: str


class SentenceBody(BaseModel):
    sentence: str = Field(min_length=1, max_length=MAX_SENTENCE)


@router.get("/boards")
def list_boards(studio: Studio = Depends(get_studio)) -> dict:
    return studio.boards.payload()


@router.post("/boards")
def new_board(body: NewBoardBody, studio: Studio = Depends(get_studio)) -> dict:
    return studio.boards.create(body.name, copy_of=body.copy_of)


@router.put("/boards/active")
def activate_board(body: ActiveBoardBody, studio: Studio = Depends(get_studio)) -> dict:
    return studio.boards.activate(body.id)


@router.patch("/boards/{board_id}")
def rename_board(board_id: str, body: RenameBoardBody, studio: Studio = Depends(get_studio)) -> dict:
    return studio.boards.rename(board_id, body.name)


@router.delete("/boards/{board_id}")
def remove_board(board_id: str, studio: Studio = Depends(get_studio)) -> dict:
    """The board leaves the list; its file stays, so it can be brought back."""
    return studio.boards.remove(board_id)


@router.post("/boards/{board_id}/bring-back")
def bring_back_board(board_id: str, studio: Studio = Depends(get_studio)) -> dict:
    return studio.boards.bring_back(board_id)


@router.get("/boards/{board_id}.json")
def read_board(board_id: str, studio: Studio = Depends(get_studio)) -> dict:
    return studio.boards.board(board_id).read()


@router.put("/boards/{board_id}.json")
def write_board(board_id: str, body: BoardBody, studio: Studio = Depends(get_studio)) -> dict:
    return studio.boards.board(board_id).write(body.model_dump())


@router.get("/board.json")
def read(studio: Studio = Depends(get_studio)) -> dict:
    """The active board."""
    return studio.boards.active().read()


@router.put("/board.json")
def write(body: BoardBody, studio: Studio = Depends(get_studio)) -> dict:
    return studio.boards.active().write(body.model_dump())


def _size(path: Path) -> tuple[int, int]:
    try:
        with Image.open(path) as img:
            return img.width, img.height
    except OSError:
        raise Invalid("board.picture.not_on_disk", "that is no picture on disk") from None


@router.post("/picture")
def picture(body: BoardPictureBody, studio: Studio = Depends(get_studio),
            gallery: GalleryService = Depends(get_gallery)) -> dict:
    """{source, w, h, name} for a picture item. Places nothing: the page saves the board."""
    if sum(x is not None for x in (body.render_id, body.library_id, body.upload)) != 1:
        raise Invalid("board.picture.choose_one", "choose one picture")
    if body.upload is not None:
        try:
            data = base64.b64decode(body.upload.data, validate=True)
        except (binascii.Error, ValueError):
            raise Invalid("board.picture.unreadable", "the dropped file could not be read") from None
        if len(data) > MAX_UPLOAD_BYTES:
            raise Invalid("board.picture.too_large", "that file is too large for the board")
        return {**studio.boards.keep_picture(data), "name": Path(body.upload.name).stem[:120]}
    if body.render_id is not None:
        file = Path(studio.generate.image(body.render_id)["file"])  # KeyError: gone
        if media_of(file.name) != "image" or not file.is_file():
            raise Invalid("board.picture.render_not_image", "that render is no picture")
        return {**studio.boards.keep_picture(file.read_bytes()), "name": file.stem[:120]}
    entry = gallery.entry(body.library_id)
    if entry is None:
        raise Missing("library.missing", "no library entry {id}", id=body.library_id)
    file = Path(entry["file"])
    if media_of(file.name) != "image" or not file.is_file():
        raise Invalid("board.picture.library_not_image", "that library entry is no picture")
    w, h = _size(file)
    return {"source": {"kind": "library", "ref": entry["id"]}, "w": w, "h": h, "name": file.stem[:120]}


@router.get("/picture/{name}")
def picture_file(name: str, studio: Studio = Depends(get_studio)) -> FileResponse:
    return FileResponse(studio.boards.picture_file(name))


@router.post("/from-sentence")
def from_sentence(body: SentenceBody, llm: LlmService = Depends(get_llm)) -> dict:
    """{notes: [{title, text}], colours} written from one sentence. Places nothing: the page does."""
    completer = llm.completer()
    with llm.explaining():
        return start_from_sentence(completer, body.sentence)
