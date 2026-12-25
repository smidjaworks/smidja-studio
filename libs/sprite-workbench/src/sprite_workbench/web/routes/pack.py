"""The pack stage's endpoints: layout arithmetic, a drawn preview, a save, the other frame
sets that may join the sheet, and the single pictures kept to go on it."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request, Response

from sprite_packer import find_images

from ...chain import Workbench
from ...compose import Layers
from ...knobs import whole
from ...pack import sheet_sets
from ...services.saves import SaveFlow
from ..deps import get_layers, get_save_flow, get_workbench
from ..wire import FRAME_CACHE, KnobBody

router = APIRouter()


class PackSaveBody(KnobBody):
    """The knobs, and what the page shows: a save meant for other frames, or for another sheet
    of the set, is refused (409). Left out, neither is checked."""

    revision: str | None = None
    sheet: str | None = None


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
    png = workbench.pack.snap_preview(knobs, whole(knobs.get("index") or 0, "index", minimum=0))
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
    own = on_sheet[own_at] if on_sheet else {}
    return {
        "own": workbench.pack.name,
        # A sheet of one set keeps a span only for the order its frames were put in.
        "own_animation": own.get("animation") if len(on_sheet) > 1 else None,
        "own_at": own_at,
        "own_order": own.get("order") or [],
        # The open set's frames taken off this sheet (they stay in the set).
        "own_left_out": own.get("left_out") or [],
        "joined": [span for span in on_sheet if not span["own"]],
        "offered": offered,
    }


@router.post(
    "/pack/pictures/{name}",
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {"image/*": {"schema": {"type": "string", "format": "binary"}}},
        }
    },
)
async def keep_picture(
    name: str, request: Request, workbench: Workbench = Depends(get_workbench)
) -> dict:
    """One picture (the request body) kept to go on the sheet, named after ``name`` (a file
    name); the name it is kept as, which a ``sets`` row gives as ``picture``."""
    return workbench.pack.keep_picture(name, await request.body())


@router.get("/pack/pictures/{name}")
def picture(name: str, workbench: Workbench = Depends(get_workbench)) -> Response:
    """A kept picture, as the sets list shows it."""
    file = workbench.pack.picture_file(name)
    return Response(
        file.read_bytes(), media_type="image/png", headers={"Cache-Control": FRAME_CACHE}
    )


@router.post("/pack/save")
def save(
    body: PackSaveBody,
    workbench: Workbench = Depends(get_workbench),
    flow: SaveFlow = Depends(get_save_flow),
    layers: Layers = Depends(get_layers),
) -> dict:
    workbench.require_revision("pack", body.revision)
    workbench.require_sheet(body.sheet)
    return flow.pack(workbench, body.knobs(), layers=layers)
