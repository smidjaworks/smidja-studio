"""Describe a picture: ask a vision model in ComfyUI what is in it, for the prompts stage."""

from __future__ import annotations

import base64
import binascii
from pathlib import Path

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from pydantic import BaseModel

from comfy_batch import describe_workflow_ok, load_workflow, media_of
from sprite_workbench.web.errors import Invalid, Missing
from workbench_events import Described

from ...services.comfy_service import ComfyService
from ...services.describe_service import DescribeService
from ...services.gallery_service import GalleryService
from ...services.progress import ProgressBoard
from ...services.references import resolve_reference, store_reference
from ...services.settings_service import SettingsService
from ...services.thumbs_cache import ThumbCache
from ...studio import Studio
from ..deps import (
    get_comfy,
    get_describe,
    get_gallery,
    get_progress_board,
    get_settings,
    get_studio,
    get_thumb_cache,
    progress_id,
)
from ..imaging import image_response, thumb_response

router = APIRouter()

# A picture to read is a sprite or a render, not a photo library; this keeps a
# mistaken drop of something huge from being base64'd into a ComfyUI upload.
MAX_UPLOAD_BYTES = 12 * 1024 * 1024


class Upload(BaseModel):
    name: str
    data: str  # base64, as a FileReader hands it over


class DescribeBody(BaseModel):
    # Exactly one picture: a render held in the project, a kept image, a file from disk,
    # a copy kept in the project's references/ folder by an earlier describe, or a picture of
    # the board's own (its file name under .asset-workbench/board/).
    render_id: str | None = None
    library_id: str | None = None
    upload: Upload | None = None
    reference: str | None = None
    board: str | None = None
    question: str
    shape: str = "labelled"
    detail: str = "normal"
    temperature: float = 0.7
    # A preset ref to use instead of the saved one.
    workflow: str | None = None


class PresetBody(BaseModel):
    name: str
    text: str
    id: str | None = None


def _text_workflows(comfy: ComfyService, studio: Studio) -> list[dict]:
    return [w for w in comfy.workflows(studio.folder) if w["type"] == "text"]


def _chosen(
    comfy: ComfyService, settings: SettingsService, studio: Studio, override: str | None
) -> dict | None:
    """The describe pipeline: the one asked for, else the saved one, else the first found."""
    found = _text_workflows(comfy, studio)
    wanted = override or settings.get().get("describe_workflow")
    if wanted:
        return next((w for w in found if w["ref"] == wanted or w["name"] == wanted), None)
    return found[0] if found else None


def describe_pipeline(
    comfy: ComfyService, settings: SettingsService, studio: Studio, override: str | None
) -> tuple[dict, dict]:
    """The describe pipeline to run and its graph, or a ValueError saying why there is none."""
    chosen = _chosen(comfy, settings, studio, override)
    if chosen is None:
        wanted = override or settings.get().get("describe_workflow")
        if wanted:
            raise Invalid(
                "describe.pipeline_gone",
                "no describe pipeline named {name} is set up any more; choose another",
                name=wanted,
            )
        raise Invalid(
            "describe.no_pipeline",
            "no describe pipeline is set up; import a workflow with a Generate Text node"
            " from the pipeline step, or use the bundled starter",
        )
    graph = load_workflow(chosen["path"])
    problem = describe_workflow_ok(graph)
    if problem:
        raise Invalid(
            "describe.pipeline_unfit",
            "{name} cannot describe a picture: {problem}",
            name=chosen["name"],
            problem=problem,
        )
    return chosen, graph


@router.get("/describe.json")
def describe_state(
    studio: Studio = Depends(get_studio),
    comfy: ComfyService = Depends(get_comfy),
    settings: SettingsService = Depends(get_settings),
    describe: DescribeService = Depends(get_describe),
) -> dict:
    chosen = _chosen(comfy, settings, studio, None)
    return {
        "presets": describe.presets(),
        "workflows": _text_workflows(comfy, studio),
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


def _picture(body: DescribeBody, studio: Studio, gallery: GalleryService) -> tuple[bytes, str]:
    """The bytes and a file name of the one picture the request names."""
    named = [
        x for x in (body.render_id, body.library_id, body.upload, body.reference, body.board) if x
    ]
    if len(named) != 1:
        raise Invalid("describe.choose_one", "choose one image to describe")
    if body.board:
        try:
            file = studio.boards.picture_file(body.board)
        except KeyError:
            raise Missing("board.picture.gone", "that picture is no longer on the board") from None
        return file.read_bytes(), f"asset-workbench-describe{file.suffix.lower()}"
    if body.reference:
        try:
            file = resolve_reference(studio.folder, body.reference)
        except KeyError:
            raise Missing(
                "source.not_stored", "that picture is no longer stored in the project"
            ) from None
        return file.read_bytes(), f"asset-workbench-describe{file.suffix.lower() or '.png'}"
    if body.upload is not None:
        try:
            data = base64.b64decode(body.upload.data, validate=True)
        except (binascii.Error, ValueError):
            raise Invalid("source.unreadable", "the dropped file could not be read") from None
        if len(data) > MAX_UPLOAD_BYTES:
            raise Invalid("describe.too_large", "that file is too large to describe")
        suffix = Path(body.upload.name).suffix.lower() or ".png"
        return data, f"asset-workbench-describe{suffix}"
    if body.render_id:
        try:
            file = Path(studio.generate.image(body.render_id)["file"])
        except KeyError:
            raise Missing("render.gone", "that render is no longer held") from None
    else:
        entry = gallery.entry(body.library_id)
        if entry is None:
            raise Missing("library.image_gone", "no such image in the library")
        file = Path(entry["file"])
    if media_of(file.name) != "image":
        raise Invalid(
            "describe.not_a_picture",
            "describe reads a picture, and that is a video clip or an audio track",
        )
    if not file.is_file():
        raise Invalid("source.file_gone", "that image's file is gone")
    return file.read_bytes(), f"asset-workbench-describe{file.suffix.lower() or '.png'}"


@router.post("/prompts/describe")
def describe_image(
    body: DescribeBody,
    studio: Studio = Depends(get_studio),
    comfy: ComfyService = Depends(get_comfy),
    gallery: GalleryService = Depends(get_gallery),
    settings: SettingsService = Depends(get_settings),
    describe: DescribeService = Depends(get_describe),
    board: ProgressBoard = Depends(get_progress_board),
    watch: str | None = Depends(progress_id),
) -> dict:
    return describe_picture(body, studio, comfy, gallery, settings, describe, board, watch)


def describe_picture(
    body: DescribeBody,
    studio: Studio,
    comfy: ComfyService,
    gallery: GalleryService,
    settings: SettingsService,
    describe: DescribeService,
    board: ProgressBoard,
    watch: str | None,
) -> dict:
    """What ``POST /prompts/describe`` does, for a caller that is not a request (the refine runner)."""
    data, filename = _picture(body, studio, gallery)
    chosen, graph = describe_pipeline(comfy, settings, studio, body.workflow)
    comfy.require_reachable()

    job = board.job(watch, "describing image", total=1)
    job.phase("uploading")
    try:
        result = describe.describe(
            comfy.client(),
            graph,
            data,
            filename,
            body.question,
            shape=body.shape,
            detail=body.detail,
            temperature=body.temperature,
            on_node=lambda node: job.phase(
                f"running {graph.get(node, {}).get('class_type', 'node')}"
            ),
        )
    finally:
        job.done()
    # Kept only now that the model answered, so a failed run leaves nothing behind.
    reference = store_reference(studio.folder, data, Path(filename).suffix)
    studio.events.record(
        Described(
            workflow=chosen["ref"],
            count=len(result["items"]),
            snippet=(result["items"][0]["text"] if result["items"] else "")[:160],
        )
    )
    # The pipeline a describe was asked to use is the one every later describe starts from
    # (the dialogs, the likeness check, describe-from-image); there is no other place to set it.
    if body.workflow and settings.get().get("describe_workflow") != chosen["ref"]:
        settings.update({"describe_workflow": chosen["ref"]})
    return {**result, "workflow": chosen["ref"], "reference": reference}


@router.get("/prompts/reference/{name}")
def reference_image(name: str, studio: Studio = Depends(get_studio)) -> Response:
    return image_response(str(_stored(studio, name)), name)


@router.get("/prompts/reference/{name}/thumb")
def reference_thumb(
    name: str,
    w: int = Query(default=160),
    studio: Studio = Depends(get_studio),
    cache: ThumbCache = Depends(get_thumb_cache),
) -> Response:
    return thumb_response(str(_stored(studio, name)), name, w, cache)


def _stored(studio: Studio, name: str) -> Path:
    try:
        return resolve_reference(studio.folder, name)
    except KeyError:
        raise Missing(
            "source.not_stored", "that picture is no longer stored in the project"
        ) from None
