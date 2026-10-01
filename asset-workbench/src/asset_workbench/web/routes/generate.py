"""The generate stage: list workflows, render the prompts, serve the images."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from pydantic import BaseModel

from ...services.comfy_service import ComfyService
from ...services.progress import ProgressBoard
from ...services.thumbs_cache import ThumbCache
from ...studio import Studio
from ..deps import get_comfy, get_progress_board, get_studio, get_thumb_cache, progress_id
from ..imaging import image_response, thumb_response

router = APIRouter()


class QueueBody(BaseModel):
    workflow: str
    size: str | None = None
    seed: int = 0
    seed_strategy: str = "increment"
    seed_scope: str = "image"
    images_per_prompt: int = 1
    node_map: dict[str, str] | None = None


def _parse_size(value: str | None) -> tuple[int, int] | None:
    if not value:
        return None
    try:
        width, height = (int(part) for part in value.lower().split("x", 1))
    except ValueError:
        raise ValueError("size must look like 768x768") from None
    if width < 1 or height < 1:
        raise ValueError("size must be at least 1x1")
    return width, height


class ImportBody(BaseModel):
    path: str


@router.get("/generate/workflows")
def workflows(comfy: ComfyService = Depends(get_comfy)) -> dict:
    return {"workflows": comfy.workflows()}


@router.post("/generate/import")
def import_workflow(
    body: ImportBody, comfy: ComfyService = Depends(get_comfy)
) -> dict:
    entry = comfy.import_workflow(Path(body.path))
    return {"imported": entry, "workflows": comfy.workflows()}


@router.get("/generate/images.json")
def images(studio: Studio = Depends(get_studio)) -> dict:
    return studio.generate.payload()


@router.post("/generate/queue")
def queue(
    body: QueueBody,
    studio: Studio = Depends(get_studio),
    comfy: ComfyService = Depends(get_comfy),
    board: ProgressBoard = Depends(get_progress_board),
    watch: str | None = Depends(progress_id),
) -> dict:
    prompts = [p["prompt"] for p in studio.prompts.prompts if p["prompt"].strip()]
    if not prompts:
        raise ValueError("there are no prompts to render; write some first")
    workflow_path = comfy.resolve_workflow(body.workflow)
    size = _parse_size(body.size)
    if body.images_per_prompt < 1:
        raise ValueError("images_per_prompt must be at least 1")

    client = comfy.client()
    try:
        report = board.reporter(watch, "rendering")
        before = studio.generate.count
        result = studio.generate.queue(
            client,
            workflow_path=workflow_path,
            prompts=prompts,
            size=size,
            seed=body.seed,
            seed_strategy=body.seed_strategy,
            seed_scope=body.seed_scope,
            images_per_prompt=body.images_per_prompt,
            node_map_overrides=body.node_map,
            on_progress=lambda done, total: report(done, total),
        )
        studio.events.record(
            "rendered", count=result["count"] - before, seed=body.seed, workflow=body.workflow
        )
        return result
    finally:
        board.clear(watch)


@router.get("/generate/thumb/{image_id}")
def thumb(
    image_id: str,
    w: int = Query(default=320),
    studio: Studio = Depends(get_studio),
    cache: ThumbCache = Depends(get_thumb_cache),
) -> Response:
    image = studio.generate.image(image_id)
    return thumb_response(image["file"], image_id, w, cache)


@router.get("/generate/image/{image_id}")
def image(image_id: str, studio: Studio = Depends(get_studio)) -> Response:
    image = studio.generate.image(image_id)
    return image_response(image["file"], image_id)
