"""The generate stage: list workflows, render the prompts, serve the images."""

from __future__ import annotations

import os
import secrets
from pathlib import Path

from comfy_batch import load_workflow
from comfy_batch.client import ComfyError
from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from pydantic import BaseModel, Field

from ...generate_stage import Busy, source_ids
from ...services.media_knobs import media_knobs
from ...services.backgrounds import BackgroundCheck
from ...services.comfy_service import ComfyService
from ...services.gallery_service import GalleryService
from ...services.exporter import contact_sheet, export_folder, export_zip
from ...services.progress import ProgressBoard
from ...services.thumbs_cache import ThumbCache
from ...studio import Studio
from ..deps import get_backgrounds, get_comfy, get_gallery, get_progress_board, get_studio, get_thumb_cache, progress_id
from ..imaging import image_response, thumb_response
from ..wire import FolderExportBody, IdsBody, MarkBody, zip_response

router = APIRouter()


class QueueBody(BaseModel):
    workflow: str
    size: str | None = None
    seed: int = 0
    seed_strategy: str = "increment"
    seed_scope: str = "image"
    images_per_prompt: int = Field(1, le=64)
    node_map: dict[str, str] | None = None
    # Render-knob overrides as {node_id: {widget: value}}, from the "edit
    # optional parameters" panel; left off when the panel is closed.
    overrides: dict[str, dict] | None = None
    # {LoadImage node id: held image id, or one per prompt}: what an img2img workflow starts from.
    sources: dict[str, str | list[str]] | None = None


class RetryItem(BaseModel):
    prompt_index: int
    image_index: int = 0
    seed: int


class RetryBody(BaseModel):
    workflow: str
    items: list[RetryItem]
    size: str | None = None
    node_map: dict[str, str] | None = None
    overrides: dict[str, dict] | None = None
    sources: dict[str, str | list[str]] | None = None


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


class KindBody(BaseModel):
    ref: str
    kind: str | None = None


class ChoiceBody(BaseModel):
    pipeline: str | None = None


def _track(job):
    """Feed a render's events into the job the page is watching, one item per image."""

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
            # What it made, so the live tile marks a clip or a track as one.
            made = (event.get("images") or [{}])[0]
            job.update_item(at, status="done", image_id=ids[0], media=made.get("media", "image"),
                            step=None, steps=None)
        elif kind == "failed":
            job.update_item(at, status="failed", error=event["error"], step=None, steps=None)

    return on_event


@router.get("/generate/workflows")
def workflows(
    studio: Studio = Depends(get_studio), comfy: ComfyService = Depends(get_comfy)
) -> dict:
    return {"workflows": comfy.workflows(studio.folder)}


@router.get("/generate/compat")
def compat(
    studio: Studio = Depends(get_studio), comfy: ComfyService = Depends(get_comfy)
) -> dict:
    """Presets that use a node ComfyUI does not have (nothing is claimed when it is offline)."""
    return comfy.compatibility(studio.folder)


@router.post("/generate/import")
def import_workflow(
    body: ImportBody,
    studio: Studio = Depends(get_studio),
    comfy: ComfyService = Depends(get_comfy),
) -> dict:
    entry = comfy.import_workflow(Path(body.path), body.scope, studio.folder)
    return {"imported": entry, "workflows": comfy.workflows(studio.folder)}


@router.put("/generate/workflows/kind")
def set_workflow_kind(
    body: KindBody,
    studio: Studio = Depends(get_studio),
    comfy: ComfyService = Depends(get_comfy),
) -> dict:
    """Correct a preset's guessed kind (image, video, audio, text); a null kind clears it."""
    entry = comfy.set_kind(body.ref, body.kind, studio.folder)
    return {"workflow": entry, "workflows": comfy.workflows(studio.folder)}


@router.delete("/generate/workflows")
def remove_workflow(
    ref: str,
    studio: Studio = Depends(get_studio),
    comfy: ComfyService = Depends(get_comfy),
) -> dict:
    comfy.remove_workflow(ref, studio.folder)
    # A project whose chosen preset was just removed has nothing to render with;
    # saying so now beats a "no such workflow" error at the first render.
    chosen = studio.pipeline
    if chosen is not None:
        try:
            comfy.resolve_workflow(chosen, studio.folder)
        except ValueError:
            studio.pipeline = None
    return {"workflows": comfy.workflows(studio.folder), "pipeline": studio.pipeline}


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


class WaitingBody(BaseModel):
    id: str
    kind: str
    body: dict
    label: str = ""


@router.get("/generate/waiting")
def waiting_renders(studio: Studio = Depends(get_studio)) -> dict:
    """The renders that were queued behind another and had not started, kept across a reload."""
    return {"waiting": studio.waiting.list()}


@router.post("/generate/waiting")
def keep_waiting(body: WaitingBody, studio: Studio = Depends(get_studio)) -> dict:
    studio.waiting.add(body.id, body.kind, body.body, body.label)
    return {"waiting": studio.waiting.list()}


@router.delete("/generate/waiting")
def drop_waiting(id: str | None = None, studio: Studio = Depends(get_studio)) -> dict:
    """One render that started or was cancelled, or with no id the whole list."""
    if id is None:
        studio.waiting.clear()
    else:
        studio.waiting.remove(id)
    return {"waiting": studio.waiting.list()}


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


@router.get("/generate/knobs")
def knobs(
    workflow: str,
    studio: Studio = Depends(get_studio),
    comfy: ComfyService = Depends(get_comfy),
) -> dict:
    """A video pipeline's own arguments, where its graph holds them: size (an aspect ratio and
    megapixels, or a width and height), length (seconds or frames), frame rate and steps.

    Each names its node and widget, so the page sends a change as an override. ComfyUI is
    asked for its node info for the aspect ratios it offers; offline, only the saved one is.
    """
    workflow_path = comfy.resolve_workflow(workflow, studio.folder)
    try:
        object_info = comfy.client().object_info()
    except (ComfyError, OSError, ValueError):  # ComfyUI being down must not hide the knobs
        object_info = None
    return {**media_knobs(load_workflow(workflow_path), object_info), "live": object_info is not None}


@router.get("/generate/sources")
def sources(
    workflow: str,
    studio: Studio = Depends(get_studio),
    comfy: ComfyService = Depends(get_comfy),
) -> dict:
    """The source images a workflow asks for, so the page can ask for them."""
    return {"sources": studio.generate.sources(comfy.resolve_workflow(workflow, studio.folder))}


@router.get("/generate/images.json")
def images(studio: Studio = Depends(get_studio)) -> dict:
    # `rendering` lets a page that was reloaded mid-render see it is still going.
    # Read the flag first: a render that ends in between then shows up as one more
    # poll, never as "not rendering" beside an image list from before it finished.
    rendering = studio.generate.running
    payload = studio.generate.payload()
    held = {image["id"] for image in payload["images"]}
    # The kept ids ride along so a reloaded page shows what was already kept.
    kept = sorted(studio.review.kept & held)
    return {**payload, "rendering": rendering, "kept": kept}


@router.get("/generate/backgrounds.json")
def backgrounds(
    studio: Studio = Depends(get_studio), check: BackgroundCheck = Depends(get_backgrounds)
) -> dict:
    """Each picture's border: how much is off its main colour, and whether that is busy."""
    return {"backgrounds": check.check(studio.generate.snapshot())}


@router.post("/generate/mark")
def mark(body: MarkBody, studio: Studio = Depends(get_studio)) -> dict:
    return {"items": studio.generate.mark(body.ids, **body.change())}


@router.post("/generate/delete")
def delete(
    body: IdsBody,
    studio: Studio = Depends(get_studio),
    library: GalleryService = Depends(get_gallery),
) -> dict:
    """Renders gone for good: out of the gallery, the kept set and off the disk.
    Copies already saved to the library are files of their own and stay; so does a
    render's own file when a library entry is that file (saved with no library folder),
    and ``in_library`` counts those."""
    protected = library.files()
    kept_files = {
        os.path.normcase(str(Path(image["file"]).resolve()))
        for image in (studio.generate.image(i) for i in set(body.ids))
    } & protected
    left = studio.generate.delete(body.ids, keep_files=protected)
    studio.review.keep_all(body.ids, False)
    deleted = len(set(body.ids))
    studio.events.record("deleted", count=deleted)
    return {"deleted": deleted, "kept": studio.review.count, "left": left, "in_library": len(kept_files)}


@router.post("/generate/export")
def export(body: IdsBody, studio: Studio = Depends(get_studio)) -> Response:
    chosen = [studio.generate.image(image_id) for image_id in body.ids]
    return zip_response(export_zip(chosen, source=studio.folder.name), "renders.zip")


class ContactBody(BaseModel):
    ids: list[str] = Field(min_length=1)
    columns: int = 4
    tile: int = 256
    caption: str = "prompt"


@router.post("/generate/export-contact")
def export_contact(body: ContactBody, studio: Studio = Depends(get_studio)) -> Response:
    """The chosen pictures on one PNG, each with its prompt and seed under it."""
    chosen = [studio.generate.image(image_id) for image_id in body.ids]
    png, _ = contact_sheet(
        chosen, source=studio.folder.name, columns=body.columns, tile=body.tile, caption=body.caption
    )
    return Response(
        png, media_type="image/png",
        headers={"Content-Disposition": 'attachment; filename="contact-sheet.png"'},
    )


@router.post("/generate/export-folder")
def export_to_folder(body: FolderExportBody, studio: Studio = Depends(get_studio)) -> dict:
    chosen = [studio.generate.image(image_id) for image_id in body.ids]
    return export_folder(chosen, body.folder, source=studio.folder.name)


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
    prompt_overrides = studio.generate.use_sources(client, workflow_path, body.sources, len(prompts))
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

    on_event = _track(job)

    try:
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
            prompt_overrides=prompt_overrides,
            # "More like this" later renders the way this run did.
            recipe={"workflow": body.workflow, "size": body.size, "node_map": body.node_map,
                    "overrides": body.overrides, "sources": body.sources,
                    "images_per_prompt": body.images_per_prompt},
            source_renders=source_ids(body.sources, len(prompts)),
            on_progress=lambda done, total: job.counts(done, total),
            on_event=on_event,
            should_stop=job.should_stop,
        )
        studio.events.record(
            "rendered",
            count=len(result["run_image_ids"]),  # the image total is capped, a run is not
            seed=body.seed,
            workflow=body.workflow,
            image_ids=result["run_image_ids"],
        )
        return result
    finally:
        job.done()


def _render_items(
    studio: Studio, comfy: ComfyService, board: ProgressBoard, watch: str | None,
    *, workflow: str, items: list[dict], size: str | None, node_map: dict | None,
    overrides: dict | None, sources: dict | None,
) -> dict:
    """Render ``items`` one image at a time, each under the prompt it belongs to.

    What a retry and "more like this" have in common: every item is its own
    one-image batch, so a failure stays with its tile and the held image keeps
    the prompt index it was asked for.
    """
    workflow_path = comfy.resolve_workflow(workflow, studio.folder)
    parsed_size = _parse_size(size)

    if studio.generate.running:  # before the job below, which would clobber the live one
        raise Busy("a render is already running for this project; wait for it or stop it")

    client = comfy.client()
    prompt_overrides = studio.generate.use_sources(
        client, workflow_path, sources, max(i["prompt_index"] for i in items) + 1, exact=False
    )
    job = board.job(watch, "rendering", total=len(items))
    job.phase("rendering")
    job.set_items(
        [
            {"index": at, "prompt_index": item["prompt_index"], "image_index": item["image_index"],
             "status": "queued", "step": None, "steps": None, "node": None, "image_id": None,
             "error": None}
            for at, item in enumerate(items)
        ]
    )
    try:
        result = studio.generate.retry(
            client,
            workflow_path=workflow_path,
            items=items,
            size=parsed_size,
            node_map_overrides=node_map,
            overrides=overrides,
            prompt_overrides=prompt_overrides,
            recipe={"workflow": workflow, "size": size, "node_map": node_map,
                    "overrides": overrides, "sources": sources},
            source_renders=source_ids(sources, max(i["prompt_index"] for i in items) + 1),
            on_progress=lambda done, total: job.counts(done, total),
            on_event=_track(job),
            should_stop=job.should_stop,
        )
        # A render that failed again (or was stopped) made nothing worth a row.
        if result["run_image_ids"]:
            studio.events.record(
                "rendered",
                count=len(result["run_image_ids"]),
                seed=items[0]["seed"],
                workflow=workflow,
                image_ids=result["run_image_ids"],
            )
        return result
    finally:
        job.done()


@router.post("/generate/retry")
def retry(
    body: RetryBody,
    studio: Studio = Depends(get_studio),
    comfy: ComfyService = Depends(get_comfy),
    board: ProgressBoard = Depends(get_progress_board),
    watch: str | None = Depends(progress_id),
) -> dict:
    """Render the failed images of the last run again, with the seeds they failed on."""
    if not body.items:
        raise ValueError("there is nothing to retry")
    prompts = [p["prompt"] for p in studio.prompts.prompts if p["prompt"].strip()]
    items = []
    for item in body.items:
        # What failed is what is retried, even if the list was edited since.
        text = studio.generate.failed_prompt(item.prompt_index, item.image_index)
        if text is None:
            if not 0 <= item.prompt_index < len(prompts):
                raise ValueError(f"prompt {item.prompt_index + 1} is no longer in the list")
            text = prompts[item.prompt_index]
        items.append({**item.model_dump(), "prompt": text})
    return _render_items(
        studio, comfy, board, watch, workflow=body.workflow, items=items, size=body.size,
        node_map=body.node_map, overrides=body.overrides, sources=body.sources,
    )


class MoreBody(BaseModel):
    image_id: str
    count: int = Field(8, ge=1, le=16)


# Far above any images-per-prompt, so a new tile never shares an (prompt, image) slot
# with a failed one from the original run that a later retry is waiting to fill.
_MORE_IMAGE_INDEX = 1000


def _name(ref: str) -> str:
    return (ref.partition(":")[2] or ref).removesuffix(".json")


def _reused_recipe(studio: Studio, comfy: ComfyService, indices: list[int]) -> dict:
    """How a render that is not the Generate step's own renders (a row's render, more like
    this, a refine round): the way the project was last rendered, when that was with the
    pipeline chosen now.

    When the pipeline has changed since (or nothing was rendered yet), the last recipe's size,
    node map, knobs and pictures belong to another workflow. The chosen pipeline is used
    instead, with its saved values, and a pipeline that starts from a picture takes each
    prompt's own (``source``, from a clip prompt written from a picture). A prompt in
    ``indices`` without one is refused by number, since there is nothing to start it from.
    """
    recipe = studio.generate.recipe
    chosen = studio.pipeline
    if recipe is not None and not chosen:
        return recipe
    if recipe is not None:
        try:
            same = (comfy.resolve_workflow(chosen, studio.folder)
                    == comfy.resolve_workflow(recipe["workflow"], studio.folder))
        except (KeyError, ValueError, OSError):
            same = True  # one of them is gone; the render itself says which
        if same:
            return recipe
    if not chosen:
        raise ValueError("render once from the Generate step first; the settings it used are reused")
    wanted = studio.generate.sources(comfy.resolve_workflow(chosen, studio.folder))
    sources = None
    if wanted:
        if len(wanted) > 1:
            raise ValueError(f"{_name(chosen)} starts from {len(wanted)} pictures; render it from the Generate "
                             "step, where each is chosen")
        listed = [p for p in studio.prompts.prompts if p["prompt"].strip()]
        ids = [(p.get("source") or {}).get("render_id") for p in listed]
        missing = [i for i in indices if not (0 <= i < len(ids) and ids[i])]
        if missing:
            numbers = ", ".join(str(i + 1).zfill(2) for i in missing)
            raise ValueError(f"{_name(chosen)} starts from a picture, and prompt {numbers} has none of its own; "
                             "choose its start frame on the Generate step and render it from there")
        filler = next(i for i in ids if i)
        sources = {wanted[0]["node"]: [i or filler for i in ids]}
    return {"workflow": chosen, "size": None, "node_map": None, "overrides": None, "sources": sources}


@router.post("/generate/more")
def more_like_this(
    body: MoreBody,
    studio: Studio = Depends(get_studio),
    comfy: ComfyService = Depends(get_comfy),
    board: ProgressBoard = Depends(get_progress_board),
    watch: str | None = Depends(progress_id),
) -> dict:
    """Render ``count`` more images from one image's prompt, with fresh seeds.

    They are rendered the way the project was last rendered and held under the
    source image's prompt, so they sit with it in the gallery.
    """
    source = studio.generate.image(body.image_id)
    if source.get("prompt_index") is None or not source.get("prompt"):
        raise ValueError("this image does not say which prompt made it")
    recipe = _reused_recipe(studio, comfy, [source["prompt_index"]])
    base = secrets.randbelow(2**31 - body.count)
    items = [
        {"prompt_index": source["prompt_index"], "image_index": _MORE_IMAGE_INDEX + k,
         "seed": base + k, "prompt": source["prompt"], "from_id": source["id"]}
        for k in range(body.count)
    ]
    return _render_items(
        studio, comfy, board, watch, workflow=recipe["workflow"], items=items,
        size=recipe.get("size"), node_map=recipe.get("node_map"),
        overrides=recipe.get("overrides"), sources=recipe.get("sources"),
    )


def _prompt_texts(studio: Studio) -> list[str]:
    """The prompts a render uses, in order: the non-blank ones, numbered from zero."""
    return [p["prompt"] for p in studio.prompts.prompts if p["prompt"].strip()]


@router.get("/generate/coverage.json")
def coverage(studio: Studio = Depends(get_studio)) -> dict:
    """Which prompts have renders, which were edited since, and how they were last rendered."""
    recipe = studio.generate.recipe
    summary = None
    if recipe:
        summary = {key: recipe.get(key) for key in ("workflow", "size", "images_per_prompt", "overrides")}
    return {**studio.generate.coverage(_prompt_texts(studio)), "recipe": summary}


class PromptsBody(BaseModel):
    indices: list[int] = Field(min_length=1, max_length=64)
    count: int = Field(1, ge=1, le=16)
    # For one prompt only: render these words under its number instead of its saved text, so a
    # refine round can try a proposal without rewriting the row. `seed` pins the first seed,
    # so a change between rounds comes from the words and not the dice.
    text: str | None = Field(None, max_length=4000)
    seed: int | None = Field(None, ge=0, lt=2**31)


@router.post("/generate/prompts")
def render_prompts(
    body: PromptsBody,
    studio: Studio = Depends(get_studio),
    comfy: ComfyService = Depends(get_comfy),
    board: ProgressBoard = Depends(get_progress_board),
    watch: str | None = Depends(progress_id),
) -> dict:
    """Render only some of the prompts, the way the project was last rendered.

    The settings are the saved recipe, so nothing is retyped and the other prompts'
    renders are left alone; the new images are held under each prompt's number.
    """
    return render_prompts_for(studio, comfy, board, watch, indices=body.indices, count=body.count,
                              text=body.text, seed=body.seed)


def render_prompts_for(
    studio: Studio, comfy: ComfyService, board: ProgressBoard, watch: str | None,
    *, indices: list[int], count: int, text: str | None = None, seed: int | None = None,
) -> dict:
    """What ``POST /generate/prompts`` does, for a caller that is not a request (the refine runner)."""
    prompts = _prompt_texts(studio)
    wanted = sorted(set(indices))
    recipe = _reused_recipe(studio, comfy, wanted)
    for index in wanted:
        if not 0 <= index < len(prompts):
            raise ValueError(f"prompt {index + 1} is not in the list")
    if text is not None and (len(wanted) != 1 or not text.strip()):
        raise ValueError("text replaces the words of exactly one prompt")
    spread = len(wanted) * count
    if seed is not None and seed + spread > 2**31:
        # Each image takes the next seed, so the last one must still fit a seed's range.
        raise ValueError(f"seed is too high for {spread} images; the highest is {2**31 - spread}")
    base = seed if seed is not None else secrets.randbelow(2**31 - spread)
    items = [
        {"prompt_index": index, "image_index": _MORE_IMAGE_INDEX + k,
         "seed": base + at * count + k,
         "prompt": text.strip() if text is not None else prompts[index]}
        for at, index in enumerate(wanted)
        for k in range(count)
    ]
    return _render_items(
        studio, comfy, board, watch, workflow=recipe["workflow"], items=items,
        size=recipe.get("size"), node_map=recipe.get("node_map"),
        overrides=recipe.get("overrides"), sources=recipe.get("sources"),
    )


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
