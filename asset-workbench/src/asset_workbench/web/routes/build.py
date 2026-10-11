"""The build half: frame sets made from renders, and the stages that read them.

``/build/frames/*`` is asset-workbench's own (listing, building and opening a
set). Everything else under ``/build`` -- ``/build/pick/*``, ``/build/edit/*``,
``/build/pack/*`` and ``/build/animate/*`` -- is sprite-workbench's own router,
mounted here whole under the prefix, answering for the active project's active
frame set (see ``app.create_app`` for how its dependencies are pointed here).
"""

from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel, field_validator

from ...services.progress import ProgressBoard
from ...studio import Stopped, Studio
from ..deps import get_progress_board, get_studio, progress_id

router = APIRouter(prefix="/build")


class BuildBody(BaseModel):
    render_ids: list[str]
    name: str
    order: str = "given"
    mode: str = "new"

    @field_validator("render_ids")
    @classmethod
    def _something_must_be_chosen(cls, value: list[str]) -> list[str]:
        if not value:
            raise ValueError("pick at least one image to build from")
        return value


class ImportBody(BaseModel):
    source: str
    path: str
    name: str
    mode: str = "new"
    start: float | None = None
    end: float | None = None
    max_frames: int | None = None

    @field_validator("source")
    @classmethod
    def _a_known_source(cls, value: str) -> str:
        if value not in ("folder", "video"):
            raise ValueError("source must be 'folder' or 'video'")
        return value

    @field_validator("path")
    @classmethod
    def _path_must_be_there(cls, value: str) -> str:
        if not value:
            raise ValueError("path is required")
        return value


class OpenBody(BaseModel):
    name: str


@router.get("/state.json")
def state(
    studio: Studio = Depends(get_studio),
    board: ProgressBoard = Depends(get_progress_board),
    watch: str | None = Depends(progress_id),
) -> dict:
    """What the build stages' pages are mounted with.

    ``stages`` is sprite-workbench's own workbench state for the open frame
    set (each stage's input folder and count, which is what its page takes as
    ``stage``); without an open set it is null, and the page shows the way in.
    """
    held = {"sets": studio.sets(), "active": studio.active_set}
    if studio.active_set is None:
        return {**held, "stages": None, "input": None}
    # The first look at a set measures every frame, which is the long wait on a
    # big one; later looks find the bench held and report nothing.
    total = studio.unmeasured_frames()
    job = board.job(watch, "measuring frames", total=total)
    try:
        workbench = studio.bench(
            on_progress=lambda scanned, _runs: job.counts(scanned, total)
        ).state()
    finally:
        job.done()
    return {**held, "stages": workbench["stages"], "input": workbench["input"]}


@router.get("/frames/sets")
def sets(studio: Studio = Depends(get_studio)) -> dict:
    return {"sets": studio.sets(), "active": studio.active_set}


@router.get("/frames/newer")
def newer(studio: Studio = Depends(get_studio)) -> dict:
    """The kept renders the open set does not have, for the set bar's "add them" chip."""
    ids = studio.renders_not_in_set()
    return {"set": studio.active_set, "ids": ids, "count": len(ids)}


@router.post("/frames/build")
def build(body: BuildBody, studio: Studio = Depends(get_studio)) -> dict:
    return studio.build(body.render_ids, body.name, order=body.order, mode=body.mode)


@router.post("/frames/import")
def import_frames(
    body: ImportBody,
    studio: Studio = Depends(get_studio),
    board: ProgressBoard = Depends(get_progress_board),
    watch: str | None = Depends(progress_id),
) -> dict:
    """A frame set from a folder of images or a video, no renders needed.

    A video is watchable (``X-Progress-Id``) and can be stopped; a stop answers
    ``{"cancelled": true}`` and adds nothing.
    """
    if body.source == "folder":
        return studio.import_folder(body.path, body.name, mode=body.mode)
    job = board.job(watch, "decoding video", total=body.max_frames)
    try:
        return studio.import_video(
            body.path, body.name, mode=body.mode,
            start=body.start, end=body.end, max_frames=body.max_frames,
            on_progress=lambda kept: job.counts(kept, body.max_frames),
            should_stop=job.should_stop,
        )
    except Stopped:
        return {"cancelled": True}
    finally:
        job.done()


@router.post("/frames/open")
def open_set(body: OpenBody, studio: Studio = Depends(get_studio)) -> dict:
    studio.open_set(body.name)
    return {"sets": studio.sets(), "active": studio.active_set}
