"""The library: the kept assets (the pickers', the catalog's and an export's), and the picture,
thumbnail and peaks of any asset by its id. The assets place itself is ``assets.py``."""

from __future__ import annotations

from pathlib import Path
from typing import Literal, cast

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field, model_validator

from sprite_workbench.web.errors import Invalid, Refusal
from workbench_files import Refused

from .... import uploads
from ....exports.bundle import (
    FigureTold,
    contact_sheet,
    export_folder,
    export_zip,
    figures_found,
    line_up_sheet,
)
from ....services.gallery_service import GalleryService
from ....services.saves import Pick, SaveFlow
from ....services.thumbs_cache import ThumbCache
from ....studio import Studio
from ....web.deps import get_gallery, get_save_flow, get_studio, get_thumb_cache
from ....web.imaging import library_response, peaks_response, thumb_response
from ....web.wire import (
    FolderExportBody,
    IdBody,
    IdsBody,
    MarkBody,
    Upload,
    attachment,
    zip_response,
)
from ..importing import library_refusal

router = APIRouter()


class FrameRef(BaseModel):
    """One frame of a frame set of the open project, counted from 0 in ``version`` (the set's
    current one when none is named)."""

    set: str = Field(min_length=1, max_length=200)
    index: int = Field(ge=0)
    version: int | None = Field(default=None, ge=1)


class KeepRendersBody(BaseModel):
    # Renders of the open project, in order; one already in the library is left as it is.
    render_ids: list[str] = Field(default_factory=list, max_length=64)
    # A board's own pictures by their stored names, in order (a picture a make starts from).
    board_pictures: list[str] = Field(default_factory=list, max_length=64)
    # Frames of the project's frame sets, in order (a frame a make starts from).
    frames: list[FrameRef] = Field(default_factory=list, max_length=64)

    @model_validator(mode="after")
    def _names_something(self) -> KeepRendersBody:
        if not self.render_ids and not self.board_pictures and not self.frames:
            raise ValueError("name at least one render, board picture or frame")
        return self


def _frame_file(studio: Studio, frame: FrameRef) -> Path:
    """The file of one frame of a set; refused when the set (``frameset.missing``), its version
    (``versions.no_version``) or the frame is not there."""
    files = studio.frame_files(frame.set, frame.version)
    if frame.index >= len(files):
        raise Invalid(
            "render.no_such_frame",
            "{set} has {count} frames; there is no frame {number}",
            set=frame.set,
            count=len(files),
            number=frame.index + 1,
        )
    return files[frame.index]


# -- the library (the kept assets; keeping itself is POST /assets/state) ------


@router.post("/library/keep")
def keep_renders(
    body: KeepRendersBody,
    studio: Studio = Depends(get_studio),
    flow: SaveFlow = Depends(get_save_flow),
) -> dict:
    """These renders (rotate's views), board pictures and frames of a set (one a make starts
    from) into the library, apart from what is marked kept: the entry of each, the renders first,
    then the board pictures, then the frames, in order; one there already is not added again."""
    frames = [str(_frame_file(studio, frame)) for frame in body.frames]
    picks: list[Pick] = [
        *(("render", ref) for ref in body.render_ids),
        *(("board", name) for name in body.board_pictures),
        *(("file", file) for file in frames),
    ]
    return {"ids": flow.into_library(studio, picks)}


class SoundUploadBody(BaseModel):
    files: list[Upload] = Field(min_length=1, max_length=20)


@router.post("/library/sounds")
def upload_sounds(
    body: SoundUploadBody,
    studio: Studio = Depends(get_studio),
    flow: SaveFlow = Depends(get_save_flow),
) -> dict:
    """Sound files from the person's disk into the library, each a track (a character's sounds
    add them this way): the entry of each, in order; one there already is not added again. A
    sound is what import takes for one (``uploads.SOUND_FILES``): a wav, ogg, mp3 or flac by
    its bytes that the waveform's reader reads."""
    return {"ids": [entry["id"] for entry in flow.library_sounds(studio, _sounds(body.files))]}


def _not_taken(refused: Refused) -> Refusal:
    """Why a file is no sound for the library, in the API's codes."""
    return library_refusal(refused) or Invalid(
        "library.not_sound",
        "{name} is not a sound file ({allowed})",
        name=refused.name,
        allowed=", ".join(uploads.SOUND_FILES.suffixes()),
    )


def _sounds(files: list[Upload]) -> list[tuple[str, bytes]]:
    """Each file as the name to store it under (its own, with the suffix of the sound it is)
    and its bytes."""
    read = [uploads.read(uploads.SOUND_FILES, f.name, f.data, _not_taken) for f in files]
    return [(sound.filename, sound.data) for sound in read]


@router.get("/library.json")
def library(
    q: str = Query("", max_length=500),
    sort: Literal["kept", "newest", "oldest", "starred"] = "kept",
    limit: int | None = Query(None, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    kind: str | None = Query(default=None, max_length=20),
    gallery: GalleryService = Depends(get_gallery),
) -> dict:
    """The entries in the order kept; ``q`` narrows them (``tag:fox kind:sheet missing:yes walk``),
    ``sort`` orders them and ``limit`` pages them. ``kind`` is ``kind:`` said apart."""
    if kind is not None:
        q = f"{q} kind:{kind}"
    return gallery.search(q, sort=sort, limit=limit, offset=offset)


@router.get("/library/facets")
def library_facets(
    q: str = Query("", max_length=500), gallery: GalleryService = Depends(get_gallery)
) -> dict:
    """How many entries, kinds, projects, tags and missing files the library holds, and how many
    of the entries fitting ``q`` are starred and carry each tag."""
    return gallery.facets(q)


@router.post("/library/mark")
def mark_library(body: MarkBody, gallery: GalleryService = Depends(get_gallery)) -> dict:
    return {"items": gallery.mark(body.ids, **body.change())}


@router.post("/library/remove")
def remove(body: IdBody, gallery: GalleryService = Depends(get_gallery)) -> dict:
    gallery.remove(body.id)
    return {"removed": body.id}


@router.post("/library/export")
def export_library(body: IdsBody, gallery: GalleryService = Depends(get_gallery)) -> Response:
    return zip_response(export_zip(_entries(gallery, body.ids), source="library"), "library.zip")


@router.post("/library/export-folder")
def export_library_to_folder(
    body: FolderExportBody, gallery: GalleryService = Depends(get_gallery)
) -> dict[str, object]:
    return dict(export_folder(_entries(gallery, body.ids), body.folder, source="library"))


class FigureBody(BaseModel):
    """What is told of a picture that stands in a line-up; what is left out is found."""

    name: str | None = None
    head: int | None = Field(None, ge=0)
    soles: int | None = Field(None, ge=1)
    tall: float | None = Field(None, ge=5, le=2000)


class ContactSheetBody(BaseModel):
    ids: list[str] = Field(min_length=1)
    layout: Literal["grid", "one-scale"] = "grid"
    columns: int = 4
    tile: int = 256
    caption: str = "prompt"
    # At one scale: the picture the others are measured against (the first when None), and what
    # is told of some, by id.
    against: str | None = None
    figures: dict[str, FigureBody] = Field(default_factory=dict)


@router.post("/library/export-contact")
def export_library_contact(
    body: ContactSheetBody, gallery: GalleryService = Depends(get_gallery)
) -> Response:
    """The chosen pictures on one PNG, as their files are now: each with its prompt and seed under
    it, or cut-out figures on one line and at one scale."""
    chosen = _entries(gallery, body.ids)
    if body.layout == "one-scale":
        told = {name: cast("FigureTold", one.model_dump()) for name, one in body.figures.items()}
        png, _ = line_up_sheet(
            chosen,
            source="library",
            figures=told,
            against=body.against,
            columns=body.columns,
            tile=body.tile,
        )
    else:
        png, _ = contact_sheet(
            chosen, source="library", columns=body.columns, tile=body.tile, caption=body.caption
        )
    return attachment(png, "image/png", "contact-sheet.png")


@router.post("/library/figures")
def library_figures(
    body: IdsBody, gallery: GalleryService = Depends(get_gallery)
) -> dict[str, object]:
    """Where the figure in each picture stands, as a sheet at one scale will find it."""
    return {"figures": figures_found(_entries(gallery, body.ids))}


def _entries(gallery: GalleryService, ids: list[str]) -> list[dict]:
    entries = []
    for entry_id in ids:
        entry = gallery.require(entry_id)
        entries.append(entry)
    return entries


@router.get("/library/thumb/{entry_id}")
def library_thumb(
    request: Request,
    entry_id: str,
    w: int = Query(default=320),
    gallery: GalleryService = Depends(get_gallery),
    cache: ThumbCache = Depends(get_thumb_cache),
) -> Response:
    entry = gallery.require(entry_id)
    return thumb_response(entry["file"], entry_id, w, cache, request)


@router.get("/library/peaks/{entry_id}")
def library_peaks(
    request: Request,
    entry_id: str,
    bars: int = Query(default=160),
    gallery: GalleryService = Depends(get_gallery),
    cache: ThumbCache = Depends(get_thumb_cache),
) -> Response:
    """A library track's length and loudness in ``bars`` steps, as /generate/peaks has a render's."""
    entry = gallery.require(entry_id)
    return peaks_response(entry["file"], entry_id, bars, cache, request)


@router.get("/library/image/{entry_id}")
def library_image(
    request: Request, entry_id: str, gallery: GalleryService = Depends(get_gallery)
) -> Response:
    entry = gallery.require(entry_id)
    return library_response(entry["file"], entry_id, request)
