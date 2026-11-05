"""The board place: the open game's boards, each read and written whole, and the pictures put on them.

A board is ``board.py``'s: items (pictures, markdown notes, colour swatches, groups) and the
relations drawn between them. Only the server writes it: the page sends changes (``PATCH``,
workbench_sync operations), applied to the board as it is then, and every page showing it hears of
the change on ``/sync/stream`` (docs/spec/sync.md). A game has one or more (``Boards``): listed, made, renamed, removed
and brought back here; ``board.json`` is the active one, ``boards/{id}.json`` any one. A picture
put on a board is a library entry pointed at, or a file of the
board's own: a dropped or pasted file, or a render copied so the gallery can let go of it.
A board can be started from a sentence, which the writer turns into notes and a palette, reading
what the page chose of the board too.
A board is exported as a zip (``exports/board/``, a module per format: the board and its pictures,
or Markdown), and
a board zip brought back as a new board.
"""

from __future__ import annotations

import base64
import binascii
import hashlib
from pathlib import Path

from fastapi import APIRouter, Depends, Query
from fastapi.responses import FileResponse, Response
from PIL import Image
from pydantic import BaseModel, Field

from comfy_batch import media_of
from sprite_workbench.web.errors import Invalid, Missing
from workbench_export import zip_files
from workbench_sync import Batch, OpError

from .... import model_prompts
from ....board import Board
from ....docsync import BUS
from ....exports.board import board_files, file_name, read_board_zip
from ....services.gallery_service import GalleryService
from ....services.llm_service import LlmService
from ....studio import Studio
from ....web.deps import get_gallery, get_llm, get_studio
from ....web.wire import MAX_UPLOAD_BYTES, zip_response
from ..board_writer import MAX_CONTEXT, MAX_SENTENCE, start_from_sentence

# A board zip carries its pictures, so it may be far larger than one dropped picture.
MAX_BOARD_ZIP_BYTES = 200 * 1024 * 1024

router = APIRouter(prefix="/board")


class BoardBody(BaseModel):
    """The whole board. What cannot be kept (an unknown kind, a relation to an item not there) is left out."""

    items: list[dict] = Field(default_factory=list, max_length=2000)
    edges: list[dict] = Field(default_factory=list, max_length=4000)


class BoardChangeBody(BaseModel):
    """Changes to one board (``workbench_sync`` operations), from ``client``'s batch ``seq``."""

    v: int = 1
    client: str = Field("", max_length=64)
    seq: int = Field(0, ge=0)
    ops: list = Field(default_factory=list)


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


class BoardZipBody(BaseModel):
    """A board zip, as a FileReader hands it over."""

    name: str = Field("", max_length=200)
    data: str


class SentenceBody(BaseModel):
    sentence: str = Field(min_length=1, max_length=MAX_SENTENCE)
    # What the writer reads from the board, as the page wrote it.
    context: str = Field("", max_length=MAX_CONTEXT)


@router.get("/boards")
def list_boards(studio: Studio = Depends(get_studio)) -> dict:
    return studio.boards.payload()


@router.post("/boards")
def new_board(body: NewBoardBody, studio: Studio = Depends(get_studio)) -> dict:
    return studio.boards.create(body.name, copy_of=body.copy_of)


@router.put("/boards/active")
def activate_board(body: ActiveBoardBody, studio: Studio = Depends(get_studio)) -> dict:
    return studio.boards.activate(body.id)


@router.delete("/boards/{board_id}")
def remove_board(board_id: str, studio: Studio = Depends(get_studio)) -> dict:
    """The board leaves the list; its file stays, so it can be brought back."""
    return studio.boards.remove(board_id)


@router.post("/boards/{board_id}/bring-back")
def bring_back_board(board_id: str, studio: Studio = Depends(get_studio)) -> dict:
    return studio.boards.bring_back(board_id)


@router.get("/boards/{board_id}/export")
def export_board(
    board_id: str,
    fmt: str = Query("board", alias="format"),
    studio: Studio = Depends(get_studio),
    gallery: GalleryService = Depends(get_gallery),
) -> Response:
    """A board as one zip in a format of ``exports/board/``: ``smidjaboard`` or ``board`` (the same
    zip, to bring back), ``markdown``."""
    # Its drawings' strokes put back in, so what leaves stands on its own.
    doc = studio.boards.board(board_id).read(inline=True)
    name = next(
        (b["name"] for b in studio.boards.payload()["boards"] if b["id"] == board_id), "board"
    )

    def picture_of(source: dict) -> Path | None:
        if source["kind"] == "library":
            entry = gallery.entry(source["ref"])
            return Path(entry["file"]) if entry else None
        try:
            return studio.boards.picture_file(source["ref"])
        except KeyError:
            return None

    files = board_files(doc, name, picture_of, fmt)
    return zip_response(zip_files(files), file_name(name, fmt))


@router.post("/boards/import")
def import_board(body: BoardZipBody, studio: Studio = Depends(get_studio)) -> dict:
    """A board file (``.smidjaboard``) or board zip brought back as a new board, made the active one; its pictures become the game's."""
    try:
        data = base64.b64decode(body.data, validate=True)
    except (binascii.Error, ValueError):
        raise Invalid(
            "board.import.not_zip",
            "that is no board file; a board is brought back from its .smidjaboard or board zip",
        ) from None
    if len(data) > MAX_BOARD_ZIP_BYTES:
        raise Invalid("board.import.too_large", "that zip is too large to bring back")
    name, doc = read_board_zip(data, studio.boards.keep_picture)
    return studio.boards.create(name or Path(body.name).stem[:60], doc=doc)


def _scope(studio: Studio) -> str:
    """The open game as a short token, which the page keeps unsent changes under."""
    return hashlib.sha256(str(studio.folder.resolve()).encode("utf-8")).hexdigest()[:12]


def _answer(studio: Studio, doc: dict, rev: int, **more) -> dict:
    return {**doc, "rev": rev, "epoch": BUS.epoch, "scope": _scope(studio), **more}


def _read(board: Board, studio: Studio) -> dict:
    doc, rev = board.snapshot()
    return _answer(studio, doc, rev)


def _write(board: Board, studio: Studio, body: BoardBody) -> dict:
    written = board.replace(body.model_dump())
    return _answer(studio, written.doc, written.rev)


def _refused(refused: OpError) -> Invalid:
    """workbench_sync's refusal in the app's shape, each code said here (errors.py's CODES)."""
    params = refused.params
    if refused.code == "sync.batch_too_large":
        return Invalid("sync.batch_too_large", "at most {max} changes at once", max=params["max"])
    if refused.code == "sync.bad_version":
        return Invalid(
            "sync.bad_version", "changes of version {v} are not understood", v=params["v"]
        )
    return Invalid(
        "sync.bad_op", "change {index} is not one: {why}", index=params["index"], why=params["why"]
    )


@router.get("/boards/{board_id}.json")
def read_board(board_id: str, studio: Studio = Depends(get_studio)) -> dict:
    return _read(studio.boards.board(board_id), studio)


@router.patch("/boards/{board_id}.json")
def change_board(
    board_id: str, body: BoardChangeBody, studio: Studio = Depends(get_studio)
) -> dict:
    """The changes applied to the board as it is now; everyone showing it is told."""
    board = studio.boards.board(board_id)
    try:
        written = board.change(Batch(body.ops, body.client, body.seq, body.v))
    except OpError as refused:
        raise _refused(refused) from None
    return _answer(
        studio,
        written.doc,
        written.rev,
        ignored=len(written.ignored),
        repeated=written.repeated,
    )


@router.put("/boards/{board_id}.json")
def write_board(board_id: str, body: BoardBody, studio: Studio = Depends(get_studio)) -> dict:
    """The board replaced whole: an older page, a script. The page sends changes (PATCH)."""
    return _write(studio.boards.board(board_id), studio, body)


# After the .json routes: a board id never has a dot, but this path would take `2.json` too.
@router.patch("/boards/{board_id}")
def rename_board(
    board_id: str, body: RenameBoardBody, studio: Studio = Depends(get_studio)
) -> dict:
    return studio.boards.rename(board_id, body.name)


@router.get("/board.json")
def read(studio: Studio = Depends(get_studio)) -> dict:
    """The active board."""
    return _read(studio.boards.active(), studio)


@router.put("/board.json")
def write(body: BoardBody, studio: Studio = Depends(get_studio)) -> dict:
    return _write(studio.boards.active(), studio, body)


def _size(path: Path) -> tuple[int, int]:
    try:
        with Image.open(path) as img:
            return img.width, img.height
    except OSError:
        raise Invalid("board.picture.not_on_disk", "that is no picture on disk") from None


@router.post("/picture")
def picture(
    body: BoardPictureBody,
    studio: Studio = Depends(get_studio),
    gallery: GalleryService = Depends(get_gallery),
) -> dict:
    """{source, w, h, name, file} for a picture item. Places nothing: the page saves the board."""
    if sum(x is not None for x in (body.render_id, body.library_id, body.upload)) != 1:
        raise Invalid("board.picture.choose_one", "choose one picture")
    if body.upload is not None:
        try:
            data = base64.b64decode(body.upload.data, validate=True)
        except (binascii.Error, ValueError):
            raise Invalid(
                "board.picture.unreadable", "the dropped file could not be read"
            ) from None
        if len(data) > MAX_UPLOAD_BYTES:
            raise Invalid("board.picture.too_large", "that file is too large for the board")
        return {
            **studio.boards.keep_picture(data),
            "name": Path(body.upload.name).stem[:120],
            "file": Path(body.upload.name).name,
        }
    if body.render_id is not None:
        file = Path(studio.generate.image(body.render_id)["file"])  # KeyError: gone
        if media_of(file.name) != "image" or not file.is_file():
            raise Invalid("board.picture.render_not_image", "that render is no picture")
        return {
            **studio.boards.keep_picture(file.read_bytes()),
            "name": file.stem[:120],
            "file": file.name,
        }
    entry = gallery.entry(body.library_id)
    if entry is None:
        raise Missing("library.missing", "no library entry {id}", id=body.library_id)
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


@router.get("/picture/{name}")
def picture_file(name: str, studio: Studio = Depends(get_studio)) -> FileResponse:
    return FileResponse(studio.boards.picture_file(name))


@router.post("/from-sentence")
def from_sentence(body: SentenceBody, llm: LlmService = Depends(get_llm)) -> dict:
    """{notes: [{title, text}], colours} written from one sentence. Places nothing: the page does."""
    completer = llm.completer()
    with llm.explaining():
        return start_from_sentence(
            completer, body.sentence, body.context, prompts=model_prompts.render
        )
