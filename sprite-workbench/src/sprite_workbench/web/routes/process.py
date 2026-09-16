"""The process stage's endpoints: the folder's frames, keyed previews, a save.

The previews are GETs with the knobs in the query, so a picture is one
request and its cost -- the key colour used and the share it took -- rides
back in headers beside it, rather than needing a second round trip.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Response

from ...chain import Workbench
from ...services.saves import SaveFlow
from ..deps import get_save_flow, get_workbench
from ..wire import KnobBody

router = APIRouter()


def _knobs(
    color: str = Query(default=""),
    tolerance: int = Query(default=12),
    soft: int = Query(default=0),
    despill: bool = Query(default=False),
    everywhere: bool = Query(default=False),
    border: int = Query(default=1),
) -> dict:
    """The page's knobs off the query string; the stage checks their values."""
    return {
        "color": color,
        "tolerance": tolerance,
        "soft": soft,
        "despill": despill,
        "everywhere": everywhere,
        "border": border,
    }


@router.get("/process/frames.json")
def frames(workbench: Workbench = Depends(get_workbench)) -> dict:
    return workbench.process.payload()


@router.get("/process/thumb/{index}")
def thumb(
    index: int,
    w: int = Query(default=320),
    knobs: dict = Depends(_knobs),
    workbench: Workbench = Depends(get_workbench),
) -> Response:
    body, stats = workbench.process.thumbnail(index, knobs, w)
    return Response(
        body,
        media_type="image/png",
        headers={"X-Key-Color": stats["color"], "X-Cleared": f"{stats['cleared']:.4f}"},
    )


@router.get("/process/frame/{index}")
def frame(
    index: int,
    knobs: dict = Depends(_knobs),
    workbench: Workbench = Depends(get_workbench),
) -> Response:
    return Response(workbench.process.frame_png(index, knobs), media_type="image/png")


@router.post("/process/save")
def save(
    body: KnobBody,
    workbench: Workbench = Depends(get_workbench),
    flow: SaveFlow = Depends(get_save_flow),
) -> dict:
    return flow.process(workbench, body.knobs())
