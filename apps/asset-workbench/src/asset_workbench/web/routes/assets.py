"""The assets: the open game's renders and kept files in one place, by review state
(``services/assets.py``). A row's picture, thumbnail and peaks are the library's routes, which
answer any row by its id."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field

from ...services.assets import AssetsService
from ...services.progress import ProgressBoard
from ...studio import Studio
from ..deps import get_progress_board, get_studio, progress_id
from ..wire import IdsBody, MarkBody

router = APIRouter()


def get_assets(request: Request) -> AssetsService:
    return request.app.state.assets


def open_studio(request: Request) -> Studio | None:
    """The open game, when there is one: the assets read without one too (the home's library)."""
    return request.app.state.registry.active()


class StateBody(BaseModel):
    ids: list[str] = Field(min_length=1)
    # kept saves to the library at once; dropped puts aside (the file stays); to_review undoes either.
    state: Literal["to_review", "kept", "dropped"]


@router.get("/assets.json")
def assets(
    q: str = Query("", max_length=500),
    sort: Literal["kept", "newest", "oldest", "starred"] = "newest",
    limit: int | None = Query(None, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    service: AssetsService = Depends(get_assets),
    studio: Studio | None = Depends(open_studio),
) -> dict:
    """The rows fitting ``q`` (``state:review kind:still pipeline:flux seed:40..60 walk``; every
    state unless it names some), in ``sort`` order, ``limit`` at a time from ``offset``."""
    return service.search(q, studio=studio, sort=sort, limit=limit, offset=offset)


@router.get("/assets/facets")
def assets_facets(
    q: str = Query("", max_length=500),
    service: AssetsService = Depends(get_assets),
    studio: Studio | None = Depends(open_studio),
) -> dict:
    """How many there are in each state, kind, project, tab, run, pipeline and tag (the search's
    suggestions), and how many of those fitting ``q`` are starred and carry each tag."""
    return service.facets(q, studio=studio)


@router.post("/assets/state")
def set_state(
    body: StateBody,
    service: AssetsService = Depends(get_assets),
    studio: Studio = Depends(get_studio),
    board: ProgressBoard = Depends(get_progress_board),
    watch: str | None = Depends(progress_id),
) -> dict:
    """Keep (saved to the library at once), drop or send back to review; watchable
    (``X-Progress-Id``), one picture a step while keeping."""
    job = board.job(watch, "keeping in the library")
    try:
        return service.set_state(studio, body.ids, body.state, report=job.counts)
    finally:
        job.done()


@router.post("/assets/mark")
def mark(
    body: MarkBody,
    service: AssetsService = Depends(get_assets),
    studio: Studio | None = Depends(open_studio),
) -> dict:
    return {"items": service.mark(studio, body.ids, **body.change())}


@router.post("/assets/remove")
def remove(
    body: IdsBody,
    service: AssetsService = Depends(get_assets),
    studio: Studio | None = Depends(open_studio),
) -> dict:
    """Remove for good: a render is deleted, a kept file is forgotten (its file stays)."""
    return service.remove(studio, body.ids)
