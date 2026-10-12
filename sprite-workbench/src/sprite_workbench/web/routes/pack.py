"""The pack stage's endpoints: layout arithmetic, a drawn preview, a save."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Response

from ...chain import Workbench
from ...services.saves import SaveFlow
from ..deps import get_save_flow, get_workbench
from ..wire import KnobBody

router = APIRouter()


@router.post("/pack/layout")
def layout(body: KnobBody, workbench: Workbench = Depends(get_workbench)) -> dict:
    return workbench.pack.layout(body.knobs())


@router.post("/pack/preview")
def preview(body: KnobBody, workbench: Workbench = Depends(get_workbench)) -> Response:
    png = workbench.pack.preview(body.knobs())
    return Response(png, media_type="image/png")


@router.post("/pack/snap-preview")
def snap_preview(body: KnobBody, workbench: Workbench = Depends(get_workbench)) -> Response:
    knobs = body.knobs()
    png = workbench.pack.snap_preview(knobs, int(knobs.get("index") or 0))
    return Response(png, media_type="image/png")


@router.post("/pack/save")
def save(
    body: KnobBody,
    workbench: Workbench = Depends(get_workbench),
    flow: SaveFlow = Depends(get_save_flow),
) -> dict:
    return flow.pack(workbench, body.knobs())
