"""Describe a picture: ask a vision model in ComfyUI what is in it, for the prompts stage.

A describe takes its turn on the project's render line (``jobs/comfy_turn.py``), as a job of its
own under the page's progress id: behind the renders asked before it, ahead of those asked after.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import Response
from pydantic import BaseModel

from sprite_workbench.web.errors import Missing

from ....services.comfy_service import ComfyService
from ....services.describe_service import (
    DescribeService,
    chosen_pipeline,
    text_workflows,
)
from ....services.gallery_service import GalleryService
from ....services.progress import ProgressBoard
from ....services.references import stored_or_gone
from ....services.settings_service import SettingsService
from ....services.thumbs_cache import ThumbCache
from ....studio import Studio
from ....web.deps import (
    get_comfy,
    get_describe,
    get_gallery,
    get_progress_board,
    get_settings,
    get_studio,
    get_thumb_cache,
    progress_id,
)
from ....web.imaging import image_response, thumb_response
from ....web.leaving import Leaving, working_until_left
from ..flows import DescribeBody, describe_picture

router = APIRouter()


class PresetBody(BaseModel):
    name: str
    text: str
    id: str | None = None


@router.get("/describe.json")
def describe_state(
    studio: Studio = Depends(get_studio),
    comfy: ComfyService = Depends(get_comfy),
    settings: SettingsService = Depends(get_settings),
    describe: DescribeService = Depends(get_describe),
) -> dict:
    chosen = chosen_pipeline(comfy, settings, studio, None)
    return {
        "presets": describe.presets(),
        "workflows": text_workflows(comfy, studio),
        "workflow": chosen["ref"] if chosen else None,
        "saved": settings.get().get("describe_workflow"),
    }


@router.post("/describe/presets")
def save_preset(body: PresetBody, describe: DescribeService = Depends(get_describe)) -> dict:
    try:
        saved = describe.save_preset(body.name, body.text, body.id)
    except KeyError:
        raise Missing("describe.preset_missing", "no such preset") from None
    return {"saved": saved, "presets": describe.presets()}


@router.delete("/describe/presets")
def remove_preset(id: str, describe: DescribeService = Depends(get_describe)) -> dict:
    try:
        describe.remove_preset(id)
    except KeyError:
        raise Missing("describe.preset_missing", "no such preset") from None
    return {"presets": describe.presets()}


@router.post("/prompts/describe")
async def describe_image(
    body: DescribeBody,
    request: Request,
    studio: Studio = Depends(get_studio),
    comfy: ComfyService = Depends(get_comfy),
    gallery: GalleryService = Depends(get_gallery),
    settings: SettingsService = Depends(get_settings),
    describe: DescribeService = Depends(get_describe),
    board: ProgressBoard = Depends(get_progress_board),
    watch: str | None = Depends(progress_id),
) -> dict:
    """What a picture shows, read off it by the describe pipeline, in its turn on the render
    line. A page that leaves takes it off the line, or stops the run (ComfyUI is interrupted),
    and nothing of it is kept."""

    def run(leaving: Leaving) -> dict[str, object]:
        return dict(
            describe_picture(
                body, studio, comfy, gallery, settings, describe, board, watch, leaving
            )
        )

    return await working_until_left(request, run)


@router.get("/prompts/reference/{name}")
def reference_image(name: str, studio: Studio = Depends(get_studio)) -> Response:
    return image_response(str(stored_or_gone(studio.folder, name)), name)


@router.get("/prompts/reference/{name}/thumb")
def reference_thumb(
    request: Request,
    name: str,
    w: int = Query(default=160),
    studio: Studio = Depends(get_studio),
    cache: ThumbCache = Depends(get_thumb_cache),
) -> Response:
    return thumb_response(str(stored_or_gone(studio.folder, name)), name, w, cache, request)
