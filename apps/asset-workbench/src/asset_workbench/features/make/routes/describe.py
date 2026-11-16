"""Describe a picture: ask a vision model in ComfyUI what is in it, for the prompts stage.

A describe takes its turn on the project's render line (``jobs/comfy_turn.py``), as a job of its
own under the page's progress id: behind the renders asked before it, ahead of those asked after.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import Response
from pydantic import BaseModel

from comfy_batch import media_of
from sprite_workbench.web.errors import Invalid, Missing, Refusal
from workbench_events import Described
from workbench_files import Reason, Refused

from .... import uploads
from ....jobs.comfy_turn import DESCRIBE, in_turn, taken_off
from ....services.comfy_service import ComfyService
from ....services.describe_service import (
    DescribeService,
    chosen_pipeline,
    describe_pipeline,
    text_workflows,
)
from ....services.gallery_service import GalleryService
from ....services.progress import ProgressBoard
from ....services.references import resolve_reference, store_reference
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
from ....web.leaving import Leaving, Left, working_until_left
from ....web.wire import Upload

router = APIRouter()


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


def _not_read(refused: Refused) -> Refusal:
    """Why a dropped file is not read to be described, in the API's codes."""
    if refused.reason is Reason.TOO_LARGE:
        return Invalid("describe.too_large", "that file is too large to describe")
    return Invalid("source.unreadable", "the dropped file could not be read")


def _picture(body: DescribeBody, studio: Studio, gallery: GalleryService) -> tuple[bytes, str, str]:
    """The bytes, a file name for ComfyUI and the name shown of the one picture the request names."""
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
        return file.read_bytes(), f"asset-workbench-describe{file.suffix.lower()}", file.name
    if body.reference:
        try:
            file = resolve_reference(studio.folder, body.reference)
        except KeyError:
            raise Missing(
                "source.not_stored", "that picture is no longer stored in the project"
            ) from None
        return (
            file.read_bytes(),
            f"asset-workbench-describe{file.suffix.lower() or '.png'}",
            file.name,
        )
    if body.upload is not None:
        upload = body.upload
        data = uploads.read(uploads.DROPPED_FILE, upload.name, upload.data, _not_read).data
        suffix = Path(upload.name).suffix.lower() or ".png"
        return data, f"asset-workbench-describe{suffix}", upload.name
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
    return file.read_bytes(), f"asset-workbench-describe{file.suffix.lower() or '.png'}", file.name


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

    def run(leaving: Leaving) -> dict:
        return describe_picture(
            body, studio, comfy, gallery, settings, describe, board, watch, leaving
        )

    return await working_until_left(request, run)


def describe_picture(
    body: DescribeBody,
    studio: Studio,
    comfy: ComfyService,
    gallery: GalleryService,
    settings: SettingsService,
    describe: DescribeService,
    board: ProgressBoard,
    watch: str | None,
    leaving: Leaving | None = None,
    gave_up: Callable[[], bool] | None = None,
) -> dict:
    """What ``POST /prompts/describe`` does, for a caller that is not a request (the refine runner,
    a recipe step). The run takes its turn on the render line as a ``describe`` job under the id
    ``watch``. ``leaving`` is the request's: when its page goes the job is taken off the line, or
    stopped, and keeps nothing; so it is when ``gave_up`` says so (a refine loop or a recipe run
    stopped). Taken off the line or stopped otherwise, it is refused (``line.taken_off``)."""
    data, filename, shown = _picture(body, studio, gallery)
    chosen, graph = describe_pipeline(comfy, settings, studio, body.workflow)
    comfy.require_reachable()

    def run(client, job) -> dict:
        return describe.describe(
            client,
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

    result = in_turn(
        studio,
        comfy,
        board,
        run,
        kind=DESCRIBE,
        label=f"describe · {shown}"[:80],
        body={"picture": shown, "workflow": chosen["ref"]},
        entry_id=watch,
        gave_up=lambda: (leaving is not None and leaving.left()) or bool(gave_up and gave_up()),
    )
    if leaving is not None and leaving.left():  # nobody waits for the answer: nothing is kept
        raise Left()
    if result is None:
        raise taken_off()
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
    request: Request,
    name: str,
    w: int = Query(default=160),
    studio: Studio = Depends(get_studio),
    cache: ThumbCache = Depends(get_thumb_cache),
) -> Response:
    return thumb_response(str(_stored(studio, name)), name, w, cache, request)


def _stored(studio: Studio, name: str) -> Path:
    try:
        return resolve_reference(studio.folder, name)
    except KeyError:
        raise Missing(
            "source.not_stored", "that picture is no longer stored in the project"
        ) from None
