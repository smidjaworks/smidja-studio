"""Likeness on held renders, before they become a frame set.

``/generate/likeness`` names the renders that do not look like the same character as the
rest (the build hand-off sheet's "check they match"), and ``/gallery/looks`` sorts
renders into groups that each show one character (the gallery's "by look" layout). Both
describe each render with the describe pipeline, the way the pick page's check does
(``/build/likeness``), and both share the studio's description cache, so a render is
described once however often it is checked.
"""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from ...services import looks
from ...services.comfy_service import ComfyService
from ...services.describe_service import DescribeService
from ...services.likeness_service import MAX_FRAMES, MIN_FRAMES, compare, describe_each, group_looks
from ...services.llm_service import LlmService
from ...services.progress import ProgressBoard
from ...services.settings_service import SettingsService
from ...studio import Studio
from ..deps import get_comfy, get_describe, get_llm, get_progress_board, get_settings, get_studio, progress_id
from .describe import describe_pipeline

router = APIRouter()


class RendersBody(BaseModel):
    ids: list[str]
    # A describe pipeline's ref to use instead of the saved one.
    workflow: str | None = None


class MergeBody(BaseModel):
    # Groups by their place in the saved list, counted from 0.
    group: int
    into: int


def _held(studio: Studio) -> set[str]:
    return {image["id"] for image in studio.generate.snapshot()}


def _describe(studio, ids, why, comfy, settings, describe, workflow, job):
    """The renders' descriptions (or None when stopped) and the pipeline that made them."""
    renders = [studio.generate.picture(i, why) for i in ids]
    chosen, graph = describe_pipeline(comfy, settings, studio, workflow)
    pictures = [
        ((render["id"], chosen["ref"]), lambda f=Path(render["file"]): (f.read_bytes(), f.suffix))
        for render in renders
    ]
    described = describe_each(describe, comfy.client(), graph, pictures, job, "image", studio.descriptions)
    return described, chosen


def _ids(raw: list[str]) -> list[str]:
    ids = list(dict.fromkeys(raw))  # in the order given, each once
    if not MIN_FRAMES <= len(ids) <= MAX_FRAMES:
        raise ValueError(f"check between {MIN_FRAMES} and {MAX_FRAMES} images at a time")
    return ids


@router.post("/generate/likeness")
def renders_likeness(
    body: RendersBody,
    studio: Studio = Depends(get_studio),
    comfy: ComfyService = Depends(get_comfy),
    settings: SettingsService = Depends(get_settings),
    describe: DescribeService = Depends(get_describe),
    llm: LlmService = Depends(get_llm),
    board: ProgressBoard = Depends(get_progress_board),
    watch: str | None = Depends(progress_id),
) -> dict:
    """Which of these renders do not look like the same character as the rest, and why.

    Watchable and stoppable between images; a stop answers ``{"cancelled": true}``.
    """
    ids = _ids(body.ids)
    completer = llm.completer()
    job = board.job(watch, "checking likeness", total=len(ids))
    try:
        described, chosen = _describe(studio, ids, "a likeness check reads pictures",
                                      comfy, settings, describe, body.workflow, job)
        if described is None:
            return {"cancelled": True}
        job.phase("comparing the images")
        with llm.explaining():
            verdict = compare(completer, described)
    finally:
        job.done()
    odd = [{"id": ids[o["frame"]], "reason": o["reason"]} for o in verdict["odd"]]
    studio.events.record("likeness", scope="renders", checked=len(ids), odd=len(odd), workflow=chosen["ref"])
    return {"checked": ids, "odd": odd, "agree": verdict["agree"], "workflow": chosen["ref"]}


@router.get("/gallery/looks")
def saved_looks(studio: Studio = Depends(get_studio)) -> dict:
    return {"looks": looks.read(studio.folder, _held(studio))}


@router.post("/gallery/looks")
def group_by_look(
    body: RendersBody,
    studio: Studio = Depends(get_studio),
    comfy: ComfyService = Depends(get_comfy),
    settings: SettingsService = Depends(get_settings),
    describe: DescribeService = Depends(get_describe),
    llm: LlmService = Depends(get_llm),
    board: ProgressBoard = Depends(get_progress_board),
    watch: str | None = Depends(progress_id),
) -> dict:
    """Sort these renders into groups that each show one character, and keep the result.

    Watchable and stoppable between images; a stop answers ``{"cancelled": true}`` and
    leaves the saved groups as they were.
    """
    ids = _ids(body.ids)
    completer = llm.completer()
    job = board.job(watch, "grouping by look", total=len(ids))
    try:
        described, chosen = _describe(studio, ids, "grouping by look reads pictures",
                                      comfy, settings, describe, body.workflow, job)
        if described is None:
            return {"cancelled": True}
        job.phase("grouping the images")
        with llm.explaining():
            grouped = group_looks(completer, described)
    finally:
        job.done()
    saved = looks.save(studio.folder, chosen["ref"], [
        {"summary": g["summary"], "ids": [ids[at] for at in g["pictures"]]} for g in grouped
    ])
    studio.events.record("grouped", count=len(ids), groups=len(grouped), workflow=chosen["ref"])
    return {"looks": saved}


@router.post("/gallery/looks/merge")
def merge_looks(body: MergeBody, studio: Studio = Depends(get_studio)) -> dict:
    return {"looks": looks.merge(studio.folder, _held(studio), body.group, body.into)}
