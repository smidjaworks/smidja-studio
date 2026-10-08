"""The generate stage: list workflows, render the prompts, serve the images."""

from __future__ import annotations

from pathlib import Path

from comfy_batch.client import ComfyError
from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from pydantic import BaseModel

from ...generate_stage import Busy
from ...services.comfy_service import ComfyService
from ...services.progress import ProgressBoard
from ...services.thumbs_cache import ThumbCache
from ...studio import Studio
from ..deps import get_comfy, get_progress_board, get_studio, get_thumb_cache, progress_id
from ..imaging import image_response, thumb_response
from ..wire import MarkBody

router = APIRouter()


class QueueBody(BaseModel):
    workflow: str
    size: str | None = None
    seed: int = 0
    seed_strategy: str = "increment"
    seed_scope: str = "image"
    images_per_prompt: int = 1
    node_map: dict[str, str] | None = None
    # Render-knob overrides as {node_id: {widget: value}}, from the "edit
    # optional parameters" panel; left off when the panel is closed.
    overrides: dict[str, dict] | None = None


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
    scope: str = "global"


class ChoiceBody(BaseModel):
    pipeline: str | None = None


@router.get("/generate/workflows")
def workflows(
    studio: Studio = Depends(get_studio), comfy: ComfyService = Depends(get_comfy)
) -> dict:
    return {"workflows": comfy.workflows(studio.folder)}


@router.post("/generate/import")
def import_workflow(
    body: ImportBody,
    studio: Studio = Depends(get_studio),
    comfy: ComfyService = Depends(get_comfy),
) -> dict:
    entry = comfy.import_workflow(Path(body.path), body.scope, studio.folder)
    return {"imported": entry, "workflows": comfy.workflows(studio.folder)}


@router.delete("/generate/workflows")
def remove_workflow(
    ref: str,
    studio: Studio = Depends(get_studio),
    comfy: ComfyService = Depends(get_comfy),
) -> dict:
    comfy.remove_workflow(ref, studio.folder)
    return {"workflows": comfy.workflows(studio.folder)}


@router.get("/generate/pipeline")
def pipeline_choice(studio: Studio = Depends(get_studio)) -> dict:
    return {"pipeline": studio.pipeline}


@router.put("/generate/pipeline")
def set_pipeline_choice(
    body: ChoiceBody,
    studio: Studio = Depends(get_studio),
    comfy: ComfyService = Depends(get_comfy),
) -> dict:
    if body.pipeline is not None:
        comfy.resolve_workflow(body.pipeline, studio.folder)  # refuse a ref that is not there
    studio.pipeline = body.pipeline
    return {"pipeline": studio.pipeline}


@router.get("/generate/params")
def params(
    workflow: str,
    studio: Studio = Depends(get_studio),
    comfy: ComfyService = Depends(get_comfy),
) -> dict:
    """The overridable render fields of a workflow, prefilled from its graph.

    ComfyUI is asked for its node info so enum fields (sampler, scheduler) carry
    the install's real choices; if it can't be reached the fields fall back to
    free text and ``live`` is false, so the panel still opens offline.
    """
    workflow_path = comfy.resolve_workflow(workflow, studio.folder)
    object_info = None
    try:
        object_info = comfy.client().object_info()
    except (ComfyError, OSError, ValueError):  # ComfyUI being down must not block the panel
        object_info = None
    return {"fields": studio.generate.params(workflow_path, object_info),
            "live": object_info is not None}


@router.get("/generate/images.json")
def images(studio: Studio = Depends(get_studio)) -> dict:
    return studio.generate.payload()


@router.post("/generate/mark")
def mark(body: MarkBody, studio: Studio = Depends(get_studio)) -> dict:
    return {"items": studio.generate.mark(body.ids, **body.change())}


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
    workflow_path = comfy.resolve_workflow(body.workflow, studio.folder)
    size = _parse_size(body.size)
    if body.images_per_prompt < 1:
        raise ValueError("images_per_prompt must be at least 1")

    if studio.generate.running:  # before the job below, which would clobber the live one
        raise Busy("a render is already running for this project; wait for it or stop it")

    client = comfy.client()
    per = body.images_per_prompt
    job = board.job(watch, "rendering", total=len(prompts) * per)
    job.phase("rendering")
    # One item per generation, all queued up front so the page can lay out every
    # prompt's tiles before the first image exists.
    job.set_items(
        [
            {"index": p * per + i, "prompt_index": p, "image_index": i, "status": "queued",
             "step": None, "steps": None, "node": None, "image_id": None, "error": None}
            for p in range(len(prompts))
            for i in range(per)
        ]
    )

    def on_event(event: dict) -> None:
        at = event["index"]
        kind = event["event"]
        if kind == "queued":
            job.update_item(at, status="running", seed=event.get("seed"))
        elif kind == "node":
            job.update_item(at, node=event.get("class_type") or event["node"], step=None, steps=None)
        elif kind == "step":
            job.update_item(at, step=event["step"], steps=event["steps"])
        elif kind == "done":
            ids = event.get("image_ids") or [None]
            job.update_item(at, status="done", image_id=ids[0], step=None, steps=None)
        elif kind == "failed":
            job.update_item(at, status="failed", error=event["error"], step=None, steps=None)

    try:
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
            overrides=body.overrides,
            on_progress=lambda done, total: job.counts(done, total),
            on_event=on_event,
            should_stop=job.should_stop,
        )
        studio.events.record(
            "rendered",
            count=result["count"] - before,
            seed=body.seed,
            workflow=body.workflow,
            image_ids=result["run_image_ids"],
        )
        return result
    finally:
        job.done()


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
