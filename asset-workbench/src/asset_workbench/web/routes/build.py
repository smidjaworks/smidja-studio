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

from ...services.comfy_service import ComfyService
from ...services.describe_service import DescribeService
from ...services.likeness_service import MAX_FRAMES, MIN_FRAMES, compare
from ...services.llm_service import LlmService
from ...services.progress import ProgressBoard
from ...services.settings_service import SettingsService
from ...studio import Stopped, Studio
from ..deps import get_comfy, get_describe, get_llm, get_progress_board, get_settings, get_studio, progress_id
from .describe import describe_pipeline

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


class LikenessBody(BaseModel):
    # Frames of the open set by their number on the pick page; absent checks them all.
    indices: list[int] | None = None
    # A describe pipeline's ref to use instead of the saved one.
    workflow: str | None = None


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


# What each frame is asked: the lines a character is told apart by, one per line.
LIKENESS_QUESTION = (
    "Describe the character in this image so that someone could tell it apart from a similar one. "
    "Cover, as separate lines where they apply: face, hair, outfit, accessories, palette, proportions and style."
)


@router.post("/likeness")
def likeness(
    body: LikenessBody,
    studio: Studio = Depends(get_studio),
    comfy: ComfyService = Depends(get_comfy),
    settings: SettingsService = Depends(get_settings),
    describe: DescribeService = Depends(get_describe),
    llm: LlmService = Depends(get_llm),
    board: ProgressBoard = Depends(get_progress_board),
    watch: str | None = Depends(progress_id),
) -> dict:
    """Which frames of the open set do not look like the same character as the rest.

    Each frame is described by the describe pipeline, then the writer's model compares the
    descriptions. Watchable and stoppable between frames; a stop answers ``{"cancelled": true}``.
    """
    if studio.active_set is None:
        raise ValueError("open a frame set first")
    pick = studio.bench().pick
    listed = pick.payload()["frames"]
    indices = sorted(set(body.indices)) if body.indices else list(range(len(listed)))
    if any(not 0 <= i < len(listed) for i in indices):
        raise ValueError("a frame asked for is not in the set")
    if not MIN_FRAMES <= len(indices) <= MAX_FRAMES:
        raise ValueError(f"check between {MIN_FRAMES} and {MAX_FRAMES} frames at a time; "
                         "pick the ones to check first")
    chosen, graph = describe_pipeline(comfy, settings, studio, body.workflow)
    completer = llm.completer()

    job = board.job(watch, "checking likeness", total=len(indices))
    try:
        described = []
        client = comfy.client()
        for done, index in enumerate(indices):
            if job.should_stop():
                return {"cancelled": True}
            job.phase(f"describing frame {done + 1} of {len(indices)}")
            job.counts(done, len(indices))
            data, suffix = pick.frame_bytes(index)
            result = describe.describe(
                client, graph, data, f"asset-workbench-likeness{suffix or '.png'}", LIKENESS_QUESTION,
                shape="labelled", detail="normal", temperature=0.2,
            )
            described.append([{"label": i["label"], "text": i["text"]} for i in result["items"]])
        job.counts(len(indices), len(indices))
        job.phase("comparing the frames")
        with llm.explaining():
            verdict = compare(completer, described)
    finally:
        job.done()
    odd = [{"index": indices[o["frame"]], "name": listed[indices[o["frame"]]]["name"], "reason": o["reason"]}
           for o in verdict["odd"]]
    studio.events.record("likeness", set=studio.active_set, checked=len(indices), odd=len(odd), workflow=chosen["ref"])
    return {"checked": indices, "odd": odd, "agree": verdict["agree"], "workflow": chosen["ref"]}
