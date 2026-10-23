"""The compose stage's endpoints: the layers attached to the open set, and the animation they make.

The base's own frames are served by ``/compose/base/{index}``, a layer's by ``/compose/layer``. The positions
the page draws are worked out by the server (``plan.layers``), so the page only places pictures.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from PIL import Image
from pydantic import BaseModel

from ...animate import BROWSER_TYPES
from ...chain import Workbench
from ...compose import ComposeStage, Layers
from ...positions import at
from ...thumbs import flatten_over_white, jpeg_thumbnail
from ...services.saves import SaveFlow
from ..deps import get_layers, get_save_flow, get_workbench
from ..wire import CONTENT_TYPES, FRAME_CACHE, KnobBody

router = APIRouter()


class LayersBody(BaseModel):
    layers: list[dict]


def get_compose(workbench: Workbench = Depends(get_workbench), layers: Layers = Depends(get_layers)) -> ComposeStage:
    name = workbench.pack.folder.name
    root = workbench.output_root / "compose"
    return ComposeStage(
        workbench.pack.folder,
        root / f"{name}.json",
        root / f"{name}-drawn",
        layers,
        images=root / f"{name}-images",
        recursive=workbench.recursive,
        sort=workbench.sort,
        force=workbench.force,
    )


@router.get("/compose/state.json")
def state(stage: ComposeStage = Depends(get_compose)) -> dict:
    return stage.state()


@router.put("/compose/layers")
def set_layers(body: LayersBody, stage: ComposeStage = Depends(get_compose)) -> dict:
    return stage.set_document({"layers": body.layers})


@router.get("/compose/base/{index}")
def base_frame(index: int, workbench: Workbench = Depends(get_workbench)) -> Response:
    """One of the base's frames: the frames pack reads."""
    try:
        path = at(workbench.pack.paths, index)
        body = path.read_bytes()
    except (IndexError, OSError):
        return JSONResponse({"error": "no such frame"}, status_code=404)
    if path.suffix.lower() not in BROWSER_TYPES:
        raise HTTPException(status_code=415, detail="the page cannot show this kind of frame")
    return Response(body, media_type=CONTENT_TYPES[path.suffix.lower()], headers={"Cache-Control": FRAME_CACHE})


@router.get("/compose/base-thumb/{index}")
def base_thumb(index: int, w: int = 96, workbench: Workbench = Depends(get_workbench)) -> Response:
    try:
        with Image.open(at(workbench.pack.paths, index)) as opened:
            body = jpeg_thumbnail(flatten_over_white(opened), max(48, min(640, w)))
    except (IndexError, OSError):
        return JSONResponse({"error": "no such frame"}, status_code=404)
    return Response(body, media_type="image/jpeg", headers={"Cache-Control": FRAME_CACHE})


@router.get("/compose/layer/{name}/{index}")
def layer_frame(name: str, index: int, stage: ComposeStage = Depends(get_compose)) -> Response:
    if name not in stage.layers.names():
        raise HTTPException(status_code=404, detail="no such frame set")
    sheet = stage._sheet(stage.layers.folder(name))
    try:
        path = at(sheet.paths, index)
        body = path.read_bytes()
    except (IndexError, OSError):
        return JSONResponse({"error": "no such frame"}, status_code=404)
    if path.suffix.lower() not in BROWSER_TYPES:
        raise HTTPException(status_code=415, detail="the page cannot show this kind of frame")
    return Response(body, media_type=CONTENT_TYPES[path.suffix.lower()], headers={"Cache-Control": FRAME_CACHE})


@router.post(
    "/compose/images/{name}",
    openapi_extra={"requestBody": {"required": True, "content": {"image/*": {"schema": {"type": "string", "format": "binary"}}}}},
)
async def add_image(name: str, request: Request, stage: ComposeStage = Depends(get_compose)) -> dict:
    """One picture (the request body) as the next frame of the pictures set ``image:<name>``."""
    try:
        return stage.add_image(name, await request.body())
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error


@router.post("/compose/plan")
def plan(body: KnobBody, stage: ComposeStage = Depends(get_compose)) -> dict:
    return stage.plan(body.knobs())


@router.post("/compose/save")
def save(
    body: KnobBody,
    workbench: Workbench = Depends(get_workbench),
    stage: ComposeStage = Depends(get_compose),
    flow: SaveFlow = Depends(get_save_flow),
) -> dict:
    return flow.compose(workbench, stage, body.knobs())
