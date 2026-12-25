"""The pick stage's endpoints: the folder's frames, and saving a selection."""

from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from pydantic import BaseModel, Field, model_validator

from ...chain import Workbench
from ...services.saves import SaveFlow
from ..deps import get_save_flow, get_workbench
from ..errors import answer
from ..wire import CONTENT_TYPES, FRAME_CACHE

router = APIRouter()

KNOBS = ("unique", "threshold", "compare", "scenes", "scene_threshold", "pick")
LATER_KNOBS = ("skip_blur", "by", "count", "loop", "within")


class RegroupBody(BaseModel):
    """The pick stage's knobs, all of which must arrive together. ``skip_blur`` came later, so
    a body without it (a host's remembered knobs) gets what a fresh stage has: on. So did ``by``,
    ``count``, ``loop`` and ``within``: without them the suggestions are by difference."""

    unique: bool | None = None
    threshold: float | None = None
    compare: str | None = None
    scenes: bool | None = None
    scene_threshold: float | None = None
    pick: str | None = None
    skip_blur: bool = True
    by: Literal["count", "difference"] = "difference"
    count: Annotated[int, Field(ge=1)] = 8
    loop: bool = False
    within: tuple[int, int] | None = None
    # The pick stage's revision the page opened with; other frames are refused (409).
    revision: str | None = None

    @model_validator(mode="after")
    def _every_knob_must_be_there(self) -> RegroupBody:
        for name in KNOBS:
            if getattr(self, name) is None:
                raise ValueError(f"missing knob: {name}")
        return self

    def knobs(self) -> dict:
        return {name: getattr(self, name) for name in (*KNOBS, *LATER_KNOBS)}


class PickSaveBody(BaseModel):
    indices: list[int] | None = None
    revision: str | None = None

    @model_validator(mode="after")
    def _something_must_be_selected(self) -> PickSaveBody:
        if not self.indices:
            raise ValueError("nothing is selected")
        return self

    @property
    def selected(self) -> list[int]:
        return self.indices or []


@router.get("/pick/frames.json")
def frames(workbench: Workbench = Depends(get_workbench)) -> dict:
    return dict(workbench.pick.payload())


@router.get("/pick/sizes.json")
def sizes(
    flag: int = Query(default=10, ge=1, le=100),
    v: str | None = Query(default=None),
    workbench: Workbench = Depends(get_workbench),
) -> dict:
    """How tall the character is in each frame, for the page's off-size flags."""
    workbench.require_revision("pick", v)
    return workbench.pick.sizes(flag)


@router.get("/pick/thumb/{index}")
def thumb(
    index: int,
    w: int = Query(default=320),
    v: str | None = Query(default=None),
    workbench: Workbench = Depends(get_workbench),
) -> Response:
    # ``v`` is the pick stage's revision the page shows, as in edit's ``source``: another set's
    # frame ``index`` is refused rather than kept by the browser as this one's.
    workbench.require_revision("pick", v)
    body = workbench.pick.thumbnail(index, w)
    return Response(body, media_type="image/jpeg", headers={"Cache-Control": FRAME_CACHE})


@router.get("/pick/frame/{index}")
def frame(
    index: int,
    v: str | None = Query(default=None),
    workbench: Workbench = Depends(get_workbench),
) -> Response:
    workbench.require_revision("pick", v)
    try:
        body, suffix = workbench.pick.frame_bytes(index)
    except OSError:
        # The scan saw it once; the file has gone since.
        return answer(404, "no_frame", "no such frame")
    content_type = CONTENT_TYPES.get(suffix, "application/octet-stream")
    return Response(body, media_type=content_type, headers={"Cache-Control": FRAME_CACHE})


@router.post("/pick/group")
def group(body: RegroupBody, workbench: Workbench = Depends(get_workbench)) -> dict:
    workbench.require_revision("pick", body.revision)
    return dict(workbench.pick.regroup(**body.knobs()))


@router.post("/pick/save")
def save(
    body: PickSaveBody,
    workbench: Workbench = Depends(get_workbench),
    flow: SaveFlow = Depends(get_save_flow),
) -> dict:
    workbench.require_revision("pick", body.revision)
    return flow.pick(workbench, body.selected)
