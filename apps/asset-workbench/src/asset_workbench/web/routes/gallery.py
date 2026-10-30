"""The gallery/review stage: keep or discard images, save the kept ones, and
the library those saves land in."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from pydantic import BaseModel, Field

from workbench_events import Kept

from ...exports.bundle import export_folder, export_zip
from ...services.gallery_service import GalleryService
from ...services.progress import ProgressBoard
from ...services.saves import SaveFlow
from ...services.thumbs_cache import ThumbCache
from ...studio import Studio
from ..deps import (
    get_gallery,
    get_progress_board,
    get_save_flow,
    get_studio,
    get_thumb_cache,
    progress_id,
)
from ..imaging import image_response, peaks_response, thumb_response
from ..wire import FolderExportBody, IdBody, IdsBody, MarkBody, zip_response

router = APIRouter()


class KeepBody(BaseModel):
    id: str
    keep: bool = True


class KeepAllBody(BaseModel):
    ids: list[str]
    # False discards them all: the same call serves "keep selected" and "discard selected".
    keep: bool = True


class KeepRendersBody(BaseModel):
    # Renders of the open project, in order; one already in the library is left as it is.
    render_ids: list[str] = Field(min_length=1, max_length=64)


# -- review (this session's generated images) --------------------------------


@router.post("/gallery/keep")
def keep(body: KeepBody, studio: Studio = Depends(get_studio)) -> dict:
    studio.review.keep(body.id, body.keep)
    return {"kept": studio.review.count}


@router.post("/gallery/keep-all")
def keep_all(body: KeepAllBody, studio: Studio = Depends(get_studio)) -> dict:
    studio.review.keep_all(body.ids, body.keep)
    return {"kept": studio.review.count}


@router.post("/gallery/save")
def save(
    studio: Studio = Depends(get_studio),
    flow: SaveFlow = Depends(get_save_flow),
    board: ProgressBoard = Depends(get_progress_board),
    watch: str | None = Depends(progress_id),
) -> dict:
    """The kept renders into the library; watchable (``X-Progress-Id``), one image a step.

    A render already in the library is left out, and counted in the first note.
    """
    job = board.job(watch, "saving to the library")
    try:
        result = flow.keep(studio, report=job.counts)
    finally:
        job.done()
    if result["saved"]:
        studio.events.record(Kept(count=result["saved"]))
    return result


# -- the library (kept images across sessions) -------------------------------


@router.post("/library/keep")
def keep_renders(
    body: KeepRendersBody,
    studio: Studio = Depends(get_studio),
    flow: SaveFlow = Depends(get_save_flow),
) -> dict:
    """These renders into the library (rotate's views), apart from what is marked kept: the
    entry of each, in order; one there already is not added again."""
    entries = flow.library_entries(studio, body.render_ids)
    return {"ids": [entry["id"] for entry in entries]}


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
) -> dict:
    return export_folder(_entries(gallery, body.ids), body.folder, source="library")


def _entries(gallery: GalleryService, ids: list[str]) -> list[dict]:
    entries = []
    for entry_id in ids:
        entry = gallery.entry(entry_id)
        if entry is None:
            raise KeyError(entry_id)
        entries.append(entry)
    return entries


@router.get("/library/thumb/{entry_id}")
def library_thumb(
    entry_id: str,
    w: int = Query(default=320),
    gallery: GalleryService = Depends(get_gallery),
    cache: ThumbCache = Depends(get_thumb_cache),
) -> Response:
    entry = gallery.entry(entry_id)
    if entry is None:
        raise KeyError(entry_id)
    return thumb_response(entry["file"], entry_id, w, cache)


@router.get("/library/peaks/{entry_id}")
def library_peaks(
    entry_id: str,
    bars: int = Query(default=160),
    gallery: GalleryService = Depends(get_gallery),
    cache: ThumbCache = Depends(get_thumb_cache),
) -> Response:
    """A library track's length and loudness in ``bars`` steps, as /generate/peaks has a render's."""
    entry = gallery.entry(entry_id)
    if entry is None:
        raise KeyError(entry_id)
    return peaks_response(entry["file"], entry_id, bars, cache)


@router.get("/library/image/{entry_id}")
def library_image(entry_id: str, gallery: GalleryService = Depends(get_gallery)) -> Response:
    entry = gallery.entry(entry_id)
    if entry is None:
        raise KeyError(entry_id)
    return image_response(entry["file"], entry_id)
