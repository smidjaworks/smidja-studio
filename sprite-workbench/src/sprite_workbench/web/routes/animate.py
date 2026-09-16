"""The animate stage's endpoints: timing arithmetic, played by the page."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Response
from fastapi.responses import JSONResponse

from ...chain import Workbench
from ...services.saves import SaveFlow
from ..deps import get_save_flow, get_workbench
from ..wire import CONTENT_TYPES, FRAME_CACHE, KnobBody

router = APIRouter()


@router.get("/animate/thumb/{index}")
def thumb(
    index: int,
    w: int = Query(default=320),
    workbench: Workbench = Depends(get_workbench),
) -> Response:
    body = workbench.animate.thumbnail(index, w)
    return Response(body, media_type="image/jpeg", headers={"Cache-Control": FRAME_CACHE})


@router.get("/animate/frame/{index}")
def frame(index: int, workbench: Workbench = Depends(get_workbench)) -> Response:
    try:
        body, suffix = workbench.animate.frame_bytes(index)
    except OSError:
        # The scan saw it once; the file has gone since.
        return JSONResponse({"error": "no such frame"}, status_code=404)
    content_type = CONTENT_TYPES.get(suffix, "application/octet-stream")
    return Response(body, media_type=content_type, headers={"Cache-Control": FRAME_CACHE})


@router.post("/animate/plan")
def plan(body: KnobBody, workbench: Workbench = Depends(get_workbench)) -> dict:
    return workbench.animate.plan(body.knobs())


@router.post("/animate/save")
def save(
    body: KnobBody,
    workbench: Workbench = Depends(get_workbench),
    flow: SaveFlow = Depends(get_save_flow),
) -> dict:
    return flow.animate(workbench, body.knobs())
