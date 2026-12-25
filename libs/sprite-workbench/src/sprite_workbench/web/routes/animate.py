"""The animate stage's endpoints: a saved sheet's frames and its named animations.

Timing is arithmetic the page plays (``plan``); ``save`` stores an animation in the
sheet's atlas, ``remove`` takes one out, ``order`` keeps them in another order, and ``export``
encodes a preview file of one.
Every route but ``state.json`` needs the sheet saved first (409 until then).
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Response
from pydantic import BaseModel, Field

from ...chain import Workbench
from ...pack import sheet_sets
from ...services.saves import SaveFlow
from ..deps import get_save_flow, get_workbench
from ..errors import answer
from ..wire import CONTENT_TYPES, FRAME_CACHE, KnobBody

router = APIRouter()


class AnimationBody(BaseModel):
    """One of the sheet's animations: its name, the name it had (to rename it), its knobs; or,
    with ``flip_of``, a flip of another animation (``flip``: ``h`` or ``v``), which takes no knobs."""

    name: str
    previous: str | None = None
    knobs: dict = Field(default_factory=dict)
    flip_of: str | None = None
    flip: str = "h"
    # The animate stage's revision the page shows; another set's sheet is refused (409).
    revision: str | None = None


class AnimationName(BaseModel):
    name: str
    revision: str | None = None


@router.get("/animate/state.json")
def state(workbench: Workbench = Depends(get_workbench)) -> dict:
    """The sheet animations are made on, if any, the animations it carries, where each set's
    frames sit on it when other sets joined it, and whether the frames changed since it was saved."""
    stage = workbench.animate
    return {
        "sheet": str(stage.sheet) if stage else None,
        "count": stage.count if stage else 0,
        "animations": stage.animations if stage else [],
        "sets": sheet_sets(stage.atlas_file) if stage else [],
        "behind": workbench.sheet_behind() if stage else False,
        "revision": workbench.stage_revision("animate"),
    }


@router.get("/animate/thumb/{index}")
def thumb(
    index: int,
    w: int = Query(default=320),
    v: str | None = Query(default=None),
    workbench: Workbench = Depends(get_workbench),
) -> Response:
    # ``v`` is the animate stage's revision the page shows, as in edit's ``source``: another set's
    # frame ``index`` is refused rather than kept by the browser as this one's.
    workbench.require_revision("animate", v)
    body = workbench.sheet_stage().thumbnail(index, w)
    return Response(body, media_type="image/jpeg", headers={"Cache-Control": FRAME_CACHE})


@router.get("/animate/frame/{index}")
def frame(
    index: int,
    v: str | None = Query(default=None),
    workbench: Workbench = Depends(get_workbench),
) -> Response:
    workbench.require_revision("animate", v)
    try:
        body, suffix = workbench.sheet_stage().frame_bytes(index)
    except OSError:
        return answer(404, "no_frame", "no such frame")
    content_type = CONTENT_TYPES.get(suffix, "application/octet-stream")
    return Response(body, media_type=content_type, headers={"Cache-Control": FRAME_CACHE})


@router.post("/animate/plan")
def plan(body: KnobBody, workbench: Workbench = Depends(get_workbench)) -> dict:
    return workbench.sheet_stage().plan(body.knobs())


@router.post("/animate/save")
def save(
    body: AnimationBody,
    workbench: Workbench = Depends(get_workbench),
    flow: SaveFlow = Depends(get_save_flow),
) -> dict:
    workbench.require_revision("animate", body.revision)
    return flow.animate(
        workbench,
        body.name,
        body.knobs,
        previous=body.previous,
        flip_of=body.flip_of,
        flip=body.flip,
    )


@router.post("/animate/remove")
def remove(
    body: AnimationName,
    workbench: Workbench = Depends(get_workbench),
    flow: SaveFlow = Depends(get_save_flow),
) -> dict:
    workbench.require_revision("animate", body.revision)
    return flow.remove_animation(workbench, body.name)


class AnimationOrder(BaseModel):
    """Every animation of the sheet by name, in the order it is to keep them."""

    names: list[str]
    revision: str | None = None


@router.post("/animate/order")
def order(
    body: AnimationOrder,
    workbench: Workbench = Depends(get_workbench),
    flow: SaveFlow = Depends(get_save_flow),
) -> dict:
    workbench.require_revision("animate", body.revision)
    return flow.order_animations(workbench, body.names)


@router.post("/animate/export")
def export(
    body: AnimationBody,
    workbench: Workbench = Depends(get_workbench),
    flow: SaveFlow = Depends(get_save_flow),
) -> dict:
    workbench.require_revision("animate", body.revision)
    return flow.export_animation(workbench, body.name, body.knobs)
