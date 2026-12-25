"""The compose stage's endpoints: the layers attached to the open set's sheet animation, and
where they stand.

Compose is made on the saved sheet: its base is one of the sheet's animations, so everything but
the state (which says there is no sheet yet) is refused until there is one. The base's frames,
in the animation's order, are served by ``/compose/base/{index}``, a layer's by
``/compose/layer``. The positions the page draws are worked out by the server
(``plan.layers``), so the page only places pictures.
"""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, Query, Request, Response
from PIL import Image
from pydantic import BaseModel

from ...chain import Workbench
from ...compose import STORE, ComposeStage, Layers, store_of
from ...positions import at
from ...refusals import Missing, Refusal
from ...thumbs import BROWSER_TYPES, thumbnail
from ..deps import get_layers, get_workbench
from ..errors import answer
from ..wire import CONTENT_TYPES, FRAME_CACHE, KnobBody

router = APIRouter()


class LayersBody(BaseModel):
    layers: list[dict]
    # The sheet animation the layers ride; left out, the one chosen before stays.
    base: str | None = None
    # Composed positions stretched to their own milliseconds; left out, the ones kept stay.
    holds: dict[str, int] | None = None
    # The compose stage's revision the page opened with: layers sent for another set are refused.
    revision: str | None = None


def get_compose(
    workbench: Workbench = Depends(get_workbench), layers: Layers = Depends(get_layers)
) -> ComposeStage:
    name = workbench.name
    root = workbench.output_root / STORE
    return ComposeStage(
        workbench.pack.folder,
        store_of(workbench.output_root, name),
        root / f"{name}-drawn",
        layers,
        sheet=workbench.sheet_output() if workbench.animate is not None else None,
        images=root / f"{name}-images",
        recursive=workbench.recursive,
        sort=workbench.sort,
        force=workbench.force,
        name=name,
    )


def get_composing(
    workbench: Workbench = Depends(get_workbench), stage: ComposeStage = Depends(get_compose)
) -> ComposeStage:
    """The compose stage, or refuse (409): it is made on a saved sheet."""
    workbench.sheet_stage()
    return stage


def get_shown_base(
    v: str | None = Query(default=None),
    workbench: Workbench = Depends(get_workbench),
    stage: ComposeStage = Depends(get_composing),
) -> ComposeStage:
    """The compose stage for a read of its base by position: ``v`` is the revision the page shows,
    and another set's base is refused rather than kept by the browser as this one's."""
    workbench.require_revision("compose", v)
    return stage


@router.get("/compose/state.json")
def state(stage: ComposeStage = Depends(get_compose)) -> dict:
    return stage.state()


@router.put("/compose/layers")
def set_layers(
    body: LayersBody,
    workbench: Workbench = Depends(get_workbench),
    stage: ComposeStage = Depends(get_composing),
) -> dict[str, object]:
    workbench.require_revision("compose", body.revision)
    kept = stage.document()
    base = body.base if "base" in body.model_fields_set else kept.get("base")
    holds = body.holds if "holds" in body.model_fields_set else kept.get("holds")
    return stage.set_document({"layers": body.layers, "base": base, "holds": holds})


def _frame(paths: list[Path], index: int) -> Response:
    try:
        path = at(paths, index)
        body = path.read_bytes()
    except (IndexError, OSError):
        return answer(404, "no_frame", "no such frame")
    if path.suffix.lower() not in BROWSER_TYPES:
        raise Refusal(
            "compose.frame_unshowable", "the page cannot show this kind of frame", status=415
        )
    return Response(
        body, media_type=CONTENT_TYPES[path.suffix.lower()], headers={"Cache-Control": FRAME_CACHE}
    )


@router.get("/compose/base/{index}")
def base_frame(index: int, stage: ComposeStage = Depends(get_shown_base)) -> Response:
    """The base's frame at played position ``index`` of its animation."""
    return _frame(stage.base_paths(), index)


@router.get("/compose/base-thumb/{index}")
def base_thumb(index: int, w: int = 96, stage: ComposeStage = Depends(get_shown_base)) -> Response:
    try:
        with Image.open(at(stage.base_paths(), index)) as opened:
            body = thumbnail(opened, w)
    except (IndexError, OSError):
        return answer(404, "no_frame", "no such frame")
    return Response(body, media_type="image/jpeg", headers={"Cache-Control": FRAME_CACHE})


@router.get("/compose/layer/{name}/{index}")
def layer_frame(name: str, index: int, stage: ComposeStage = Depends(get_compose)) -> Response:
    """A layer source's frame ``index``, in the order it plays them (a sheet animation's)."""
    try:
        paths = stage.paths_of(name) if name in stage.sets() else None
    except (KeyError, ValueError):
        paths = None
    if paths is None:
        raise Missing("compose.no_such_set", "no such frame set")
    return _frame(paths, index)


@router.post(
    "/compose/images/{name}",
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {"image/*": {"schema": {"type": "string", "format": "binary"}}},
        }
    },
)
async def add_image(
    name: str, request: Request, stage: ComposeStage = Depends(get_compose)
) -> dict:
    """One picture (the request body) as the next frame of the pictures set ``image:<name>``."""
    return stage.add_image(name, await request.body())


@router.post("/compose/plan")
def plan(body: KnobBody, stage: ComposeStage = Depends(get_composing)) -> dict:
    return stage.plan(body.knobs())
