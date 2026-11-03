"""The pack stage's endpoints: layout arithmetic, a drawn preview, a save, and the other frame
sets that may join the sheet."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Response

from sprite_packer import find_images

from ...chain import Workbench
from ...compose import Layers
from ...pack import sheet_sets
from ...services.saves import SaveFlow
from ..deps import get_layers, get_save_flow, get_workbench
from ..wire import KnobBody

router = APIRouter()


@router.post("/pack/layout")
def layout(
    body: KnobBody,
    workbench: Workbench = Depends(get_workbench),
    layers: Layers = Depends(get_layers),
) -> dict:
    return workbench.pack.layout(body.knobs(), layers)


@router.post("/pack/preview")
def preview(
    body: KnobBody,
    workbench: Workbench = Depends(get_workbench),
    layers: Layers = Depends(get_layers),
) -> Response:
    png = workbench.pack.preview(body.knobs(), layers)
    return Response(png, media_type="image/png")


@router.post("/pack/snap-preview")
def snap_preview(body: KnobBody, workbench: Workbench = Depends(get_workbench)) -> Response:
    knobs = body.knobs()
    png = workbench.pack.snap_preview(knobs, int(knobs.get("index") or 0))
    return Response(png, media_type="image/png")


@router.get("/pack/sets")
def sets(
    workbench: Workbench = Depends(get_workbench), layers: Layers = Depends(get_layers)
) -> dict:
    """The sets the saved sheet carries besides the open one, and every set that may join it."""
    offered = []
    for name in layers.names():
        try:
            count = len(find_images(layers.folder(name), recursive=workbench.recursive))
        except (KeyError, OSError):
            continue
        if count:
            offered.append({"name": name, "count": count})
    on_sheet = sheet_sets(workbench.sheet_output().with_suffix(".json"))
    own_at = next((at for at, span in enumerate(on_sheet) if span["own"]), 0)
    return {
        "own": workbench.pack.folder.name,
        "own_animation": on_sheet[own_at]["animation"] if on_sheet else None,
        "own_at": own_at,
        "joined": [span for span in on_sheet if not span["own"]],
        "offered": offered,
    }


@router.post("/pack/save")
def save(
    body: KnobBody,
    workbench: Workbench = Depends(get_workbench),
    flow: SaveFlow = Depends(get_save_flow),
    layers: Layers = Depends(get_layers),
) -> dict:
    return flow.pack(workbench, body.knobs(), layers=layers)
