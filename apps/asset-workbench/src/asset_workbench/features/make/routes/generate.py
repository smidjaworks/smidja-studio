"""The generate stage: list workflows, render the prompts, serve the images."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field

from sprite_workbench.web.errors import Invalid, Missing
from workbench_events import Deleted
from workbench_fs import current

from .... import model_prompts
from ....backdrops import hex_of
from ....exports.bundle import contact_sheet, export_folder, export_zip
from ....services.comfy_service import SEED_LIMIT, ComfyService
from ....services.gallery_service import GalleryService, shown_elsewhere
from ....services.media_knobs import media_knobs
from ....services.pipeline_takes import Takes, load_pipeline
from ....services.references import (
    is_ref,
    ref_id,
    ref_name,
    stored_or_gone,
)
from ....services.registry import Registry
from ....services.thumbs_cache import ThumbCache
from ....sources import norm_file
from ....studio import Studio
from ....web.deps import (
    get_backgrounds,
    get_catalog,
    get_comfy,
    get_gallery,
    get_registry,
    get_studio,
    get_thumb_cache,
    progress_id,
)
from ....web.imaging import (
    clip_response,
    frame_response,
    image_response,
    peaks_response,
    thumb_response,
)
from ....web.wire import (
    FolderExportBody,
    IdsBody,
    MarkBody,
    Upload,
    attachment,
    zip_response,
)
from ...catalog.catalog_service import CatalogService
from ..backgrounds import BackgroundCheck
from ..character_use import CharacterUse, resolved_body
from ..flows import render_and_wait, render_host
from ..generate_stage import RenderPage
from ..made_with import MadeAnswer, backdrop_of, written_of
from ..more_like import FROM_ASSET
from ..palette_use import PaletteUse, extract
from ..render_asks import (
    again_asked,
    asset_named,
    dropped_picture,
    held_render,
    is_here,
    library_picture,
    made_with_answer,
)
from ..render_jobs import MoreBody, PromptsBody, QueueBody, RetryBody, prompt_texts
from ..variant_service import OwnPrompt, own_prompt

router = APIRouter()


class ImportBody(BaseModel):
    path: str
    scope: str = "global"


class KindBody(BaseModel):
    ref: str
    kind: str | None = None


class HostBody(BaseModel):
    ref: str
    # The saved ComfyUI host's id; None follows the one in use.
    host: str | None = Field(None, min_length=1, max_length=80)


class TakesBody(BaseModel):
    ref: str
    # An input of the graph, "<node>.<input>"; None finds it by itself again.
    prompt: str | None = Field(None, min_length=3, max_length=200)
    lyrics: str | None = Field(None, min_length=3, max_length=200)


class ChoiceBody(BaseModel):
    pipeline: str | None = None


@router.get("/generate/workflows")
def workflows(
    studio: Studio = Depends(get_studio), comfy: ComfyService = Depends(get_comfy)
) -> dict:
    return {"workflows": comfy.workflows(studio.folder)}


@router.get("/generate/compat")
def compat(studio: Studio = Depends(get_studio), comfy: ComfyService = Depends(get_comfy)) -> dict:
    """Presets that use a node ComfyUI does not have (nothing is claimed when it is offline)."""
    return comfy.compatibility(studio.folder)


@router.post("/generate/import")
def import_workflow(
    body: ImportBody,
    studio: Studio = Depends(get_studio),
    comfy: ComfyService = Depends(get_comfy),
) -> dict:
    """Copy a workflow in, and say what this ComfyUI lacks to run it; it is kept either way."""
    entry = comfy.import_workflow(current().typed(body.path), body.scope, studio.folder)
    return {
        "imported": entry,
        "check": comfy.check(Path(entry["path"])),
        "workflows": comfy.workflows(studio.folder),
    }


@router.put("/generate/workflows/kind")
def set_workflow_kind(
    body: KindBody,
    studio: Studio = Depends(get_studio),
    comfy: ComfyService = Depends(get_comfy),
) -> dict:
    """Correct a preset's guessed kind (image, video, audio, text); a null kind clears it."""
    entry = comfy.set_kind(body.ref, body.kind, studio.folder)
    return {"workflow": entry, "workflows": comfy.workflows(studio.folder)}


@router.get("/generate/workflows/takes", response_model=None)
def workflow_takes(
    workflow: str,
    studio: Studio = Depends(get_studio),
    comfy: ComfyService = Depends(get_comfy),
) -> Takes:
    """Which inputs of a preset take the prompt and the lyrics, and which others could."""
    return comfy.takes(workflow, studio.folder)


@router.put("/generate/workflows/takes", response_model=None)
def set_workflow_takes(
    body: TakesBody,
    studio: Studio = Depends(get_studio),
    comfy: ComfyService = Depends(get_comfy),
) -> Takes:
    """Say which input takes the prompt, and which the lyrics; a null one is found by itself."""
    return comfy.set_takes(body.ref, body.prompt, body.lyrics, studio.folder)


@router.put("/generate/workflows/host")
def set_workflow_host(
    body: HostBody,
    studio: Studio = Depends(get_studio),
    comfy: ComfyService = Depends(get_comfy),
) -> dict[str, object]:
    """Say which saved ComfyUI host a preset runs on; a null host follows the one in use."""
    entry = comfy.set_host(body.ref, body.host, studio.folder)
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


@router.get("/generate/params")
def params(
    workflow: str,
    studio: Studio = Depends(get_studio),
    comfy: ComfyService = Depends(get_comfy),
) -> dict:
    """The overridable render fields of a workflow, prefilled from its graph: the sampler's
    and the negative prompt (``fields``), and every other value it holds (``more``).

    ComfyUI is asked for its node info so enum fields (sampler, scheduler) carry
    the install's real choices; if it can't be reached the fields fall back to
    free text and ``live`` is false, so the panel still opens offline.
    """
    workflow_path = comfy.resolve_workflow(workflow, studio.folder)
    # Asked after the short health check, so a host that is not there does not hold the
    # panel; None (never an error) when ComfyUI cannot be asked.
    with comfy.on(comfy.host_for(workflow, studio.folder)):
        object_info = comfy.object_info()
    return {
        "fields": studio.generate.params(workflow_path, object_info),
        "more": studio.generate.more_params(workflow_path, object_info),
        "live": object_info is not None,
    }


@router.get("/generate/knobs")
def knobs(
    workflow: str,
    studio: Studio = Depends(get_studio),
    comfy: ComfyService = Depends(get_comfy),
) -> dict:
    """A video pipeline's own arguments, where its graph holds them: size (an aspect ratio and
    megapixels, or a width and height), length (seconds or frames), frame rate and steps; and
    a music pipeline's, under ``track``: its length cap and its tiled decode.

    Each names its node and widget, so the page sends a change as an override. ComfyUI is
    asked for its node info for the aspect ratios it offers; offline, only the saved one is.
    """
    workflow_path = comfy.resolve_workflow(workflow, studio.folder)
    with comfy.on(comfy.host_for(workflow, studio.folder)):
        object_info = comfy.object_info()  # None while ComfyUI cannot be asked
    return {
        **media_knobs(load_pipeline(workflow_path), object_info),
        "live": object_info is not None,
    }


@router.get("/generate/sources")
def sources(
    workflow: str,
    studio: Studio = Depends(get_studio),
    comfy: ComfyService = Depends(get_comfy),
) -> dict:
    """The source images a workflow asks for, so the page can ask for them."""
    return {"sources": studio.generate.sources(comfy.resolve_workflow(workflow, studio.folder))}


class KeepSourceBody(BaseModel):
    # Exactly one: a file from disk, or a picture kept in the library.
    upload: Upload | None = None
    library_id: str | None = None


@router.post("/generate/sources/keep")
def keep_source(
    body: KeepSourceBody,
    studio: Studio = Depends(get_studio),
    gallery: GalleryService = Depends(get_gallery),
) -> dict:
    """Copy a source picture that is not a render into the project's ``references/``, so a
    render, its retry and a resume after a restart can all load it. Answers the source id
    (``ref:<name>``) to choose it by, and the name to show. A library picture's copy remembers
    the entry, so what is made from it is linked back to it (or to its render, when this project
    holds it) in the history."""
    if (body.upload is None) == (body.library_id is None):
        raise Invalid(
            "source.choose_one", "choose one picture: a file from disk or one from the library"
        )
    if body.upload is None:
        stored, label = library_picture(studio, gallery, body.library_id or "")
        return {"id": ref_id(stored), "file": stored, "label": label, "from": "library"}
    upload = body.upload
    stored = dropped_picture(studio.folder, upload)
    return {"id": ref_id(stored), "file": stored, "label": Path(upload.name).name, "from": "disk"}


def _own(found: OwnPrompt) -> dict[str, str]:
    return {"prompt": found["prompt"], "origin": found["origin"]}


@router.get("/generate/made-with", response_model=None)
def made_with(
    render: str | None = None,
    library: str | None = None,
    studio: Studio = Depends(get_studio),
    gallery: GalleryService = Depends(get_gallery),
) -> MadeAnswer:
    """What a picture, clip or track was asked with, so it can be asked again: a held render's,
    or a library entry's (``made_with.py``). One from before it was kept answers what its entry
    still says, ``recorded`` false."""
    entry = asset_named(render, library, studio, gallery)
    return made_with_answer(entry, studio, held_render(entry, render, studio))


class AgainBody(BaseModel):
    # Exactly one: a held render of the open project, or a library entry.
    render: str | None = None
    library: str | None = None
    # The words to ask with; left out, the ones it was made with.
    prompt: str | None = Field(None, min_length=1, max_length=4000)
    lyrics: str | None = Field(None, max_length=8000)
    seed: int = Field(ge=0, lt=SEED_LIMIT)
    # A saved ComfyUI host (its id) to render on instead of the one its pipeline runs on.
    host: str | None = Field(None, min_length=1, max_length=80)


@router.post("/generate/again")
def again(
    body: AgainBody,
    studio: Studio = Depends(get_studio),
    comfy: ComfyService = Depends(get_comfy),
    gallery: GalleryService = Depends(get_gallery),
) -> dict[str, object]:
    """One more render of an asset, asked as it was (its ``made_with``) with another seed, or with
    the words sent, put in the project's render line (``again.py``), filed beside the asset and
    saying what it renders (``filed_again``). Answers at once with the line's entry."""
    asked = again_asked(
        studio,
        gallery,
        render=body.render,
        library=body.library,
        seed=body.seed,
        prompt=body.prompt,
        lyrics=body.lyrics,
    )
    filed = render_host(studio, comfy, asked["kind"], asked["body"], body.host)
    entry = studio.renders.submit(
        asked["kind"], asked["body"], asked["label"], filed={**asked["filed"], **filed}
    )
    return {"render": entry}


@router.get("/generate/own-prompt")
def prompt_of(
    render: str | None = None,
    library: str | None = None,
    studio: Studio = Depends(get_studio),
    gallery: GalleryService = Depends(get_gallery),
) -> dict[str, str]:
    """The prompt that made a picture (a variant starts from it): a held render's, or a library
    entry's. The result of an edit with a pipeline answers the prompt of the picture it was
    edited from (``origin`` ``source``), since its own is only the instruction; a picture with
    none (brought in from disk) answers ``none``."""
    if (render is None) == (library is None):
        raise Invalid("variant.choose_one", "name one picture: a render or a library entry")
    held = studio.generate.image
    if render is not None:
        return _own(own_prompt(held(render), held))
    entry = gallery.require(library or "")
    if is_here(entry, studio):
        try:
            return _own(own_prompt(held(entry["render_id"]), held))
        except Missing:
            pass  # no longer held here: the entry's own words are what is left
    text = written_of(entry) or entry.get("prompt") or ""
    return {"prompt": text, "origin": "own" if text else "none"}


class ToGalleryBody(BaseModel):
    id: str  # a kept source, ref:<name>
    label: str = ""


@router.post("/generate/sources/to-gallery")
def source_to_gallery(body: ToGalleryBody, studio: Studio = Depends(get_studio)) -> dict:
    """Hold a kept source picture in the gallery too, as an image of its own (``imported``)."""
    if not is_ref(body.id):
        raise Invalid(
            "source.not_addable",
            "only a picture from disk or the library can be added to the gallery",
        )
    file = stored_or_gone(studio.folder, ref_name(body.id))
    image = studio.generate.add_picture(file, body.label or file.name)
    return {"image": studio.generate.with_tags([image])[0]}


class PaletteExtractBody(BaseModel):
    image_id: str
    colors: int = Field(5, ge=1, le=16)
    # keep: a small bright colour (eyes, a gem) is one of them; fold: what covers it best.
    accents: Literal["keep", "fold"] = "keep"


@router.post("/generate/palette/extract")
def palette_extract(body: PaletteExtractBody, studio: Studio = Depends(get_studio)) -> dict:
    """The colours that stand for a held picture, for the palette's "from an image"."""
    picture = studio.generate.picture(body.image_id, "choose a picture to take colours from")
    asked = hex_of(backdrop_of(picture))
    return {
        "colors": extract(Path(picture["file"]), body.colors, accents=body.accents, without=asked)
    }


@router.get("/generate/images.json")
def images(
    ids: str | None = Query(None, max_length=20000),
    limit: int = Query(500, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    studio: Studio = Depends(get_studio),
    library: GalleryService = Depends(get_gallery),
) -> dict:
    """The game's renders, a page of them oldest first: ``limit``, past the newest ``offset``.
    ``ids`` (with commas) asks for those alone, however old, in that order."""
    # `rendering` lets a page that was reloaded mid-render see it is still going.
    # Read the flag first: a render that ends in between then shows up as one more
    # poll, never as "not rendering" beside an image list from before it finished.
    rendering = studio.generate.running
    payload = studio.generate.payload(limit, offset) if ids is None else _asked(studio, ids)
    held = {image["id"] for image in payload["images"]}
    # The renders the library holds (kept in the assets) ride along.
    kept = sorted(library.kept_renders(studio.folder) & held)
    return {**payload, "rendering": rendering, "kept": kept}


def _asked(studio: Studio, ids: str) -> RenderPage:
    """The renders ``ids`` names, as a page is answered; one the game has not is left out."""
    stage = studio.generate
    images = stage.with_tags(stage.found([i for i in ids.split(",") if i]))
    return {**stage.payload(limit=0), "count": len(images), "next": None, "images": images}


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
    """Renders gone for good: out of the assets and off the disk.
    Copies already saved to the library are files of their own and stay; so does a
    render's own file when a library entry is that file (saved with no library folder, or
    listed by another game it was copied into), and ``in_library`` counts those."""
    files = [studio.generate.image(i)["file"] for i in set(body.ids)]
    protected = library.files() | shown_elsewhere(studio.folder, files)
    kept_files = {norm_file(file) for file in files} & protected
    left = studio.generate.delete(body.ids, keep_files=protected)
    deleted = len(set(body.ids))
    studio.events.record(Deleted(count=deleted))
    return {
        "deleted": deleted,
        "left": left,
        "in_library": len(kept_files),
    }


@router.post("/generate/export")
def export(
    body: IdsBody,
    studio: Studio = Depends(get_studio),
    registry: Registry = Depends(get_registry),
) -> Response:
    chosen = studio.generate.with_tags([studio.generate.image(i) for i in body.ids])
    return zip_response(export_zip(chosen, source=registry.name_of(studio)), "renders.zip")


class ContactBody(BaseModel):
    ids: list[str] = Field(min_length=1)
    columns: int = 4
    tile: int = 256
    caption: str = "prompt"


@router.post("/generate/export-contact")
def export_contact(
    body: ContactBody,
    studio: Studio = Depends(get_studio),
    registry: Registry = Depends(get_registry),
) -> Response:
    """The chosen pictures on one PNG, each with its prompt and seed under it."""
    chosen = studio.generate.with_tags([studio.generate.image(i) for i in body.ids])
    png, _ = contact_sheet(
        chosen,
        source=registry.name_of(studio),
        columns=body.columns,
        tile=body.tile,
        caption=body.caption,
    )
    return attachment(png, "image/png", "contact-sheet.png")


@router.post("/generate/export-folder")
def export_to_folder(
    body: FolderExportBody,
    studio: Studio = Depends(get_studio),
    registry: Registry = Depends(get_registry),
) -> dict[str, object]:
    chosen = studio.generate.with_tags([studio.generate.image(i) for i in body.ids])
    return dict(export_folder(chosen, body.folder, source=registry.name_of(studio)))


class CharacterQueueBody(QueueBody):
    # A catalog character to render for: its description before every prompt and/or its
    # references as the pipeline's source pictures (see features/make/character_use.py).
    use_character: CharacterUse | None = None
    # A colour palette to put in the prompts, a "palette" source picture and/or snap the results to
    # (see features/make/palette_use.py).
    use_palette: PaletteUse | None = None


@router.post("/generate/queue")
def queue(
    body: CharacterQueueBody,
    studio: Studio = Depends(get_studio),
    comfy: ComfyService = Depends(get_comfy),
    catalog: CatalogService = Depends(get_catalog),
    gallery: GalleryService = Depends(get_gallery),
    watch: str | None = Depends(progress_id),
) -> dict:
    """Render every prompt: put in the project's render line and answered when it is over."""
    plain = resolved_body(
        body.model_dump(),
        studio=studio,
        comfy=comfy,
        catalog=catalog,
        gallery=gallery,
        prompts=model_prompts.render,
    )
    return render_and_wait(studio, comfy, "queue", plain, watch)


@router.post("/generate/retry")
def retry(
    body: RetryBody,
    studio: Studio = Depends(get_studio),
    comfy: ComfyService = Depends(get_comfy),
    watch: str | None = Depends(progress_id),
) -> dict:
    """Render the failed images of the last run again, with the seeds they failed on."""
    return render_and_wait(studio, comfy, "retry", body.model_dump(), watch)


@router.post("/generate/more")
def more_like_this(
    body: MoreBody,
    studio: Studio = Depends(get_studio),
    comfy: ComfyService = Depends(get_comfy),
    watch: str | None = Depends(progress_id),
) -> dict:
    """Render ``count`` more images from one image's prompt, with fresh seeds.

    They are rendered the way the project was last rendered and held under the
    source image's prompt, so they sit with it in the gallery.
    """
    return render_and_wait(studio, comfy, "more", body.model_dump(), watch)


@router.get("/generate/coverage.json")
def coverage(studio: Studio = Depends(get_studio)) -> dict:
    """Which prompts have renders, which were edited since, and how they were last rendered."""
    recipe = studio.generate.recipe
    summary = None
    if recipe:
        summary = {
            key: recipe.get(key) for key in ("workflow", "size", "images_per_prompt", "overrides")
        }
        # Taken from an asset ("more like this"): the generate step starts on its pictures too.
        if recipe.get(FROM_ASSET):
            summary |= {FROM_ASSET: True, "sources": recipe.get("sources")}
    return {**studio.generate.coverage(prompt_texts(studio)), "recipe": summary}


@router.post("/generate/prompts")
def render_prompts(
    body: PromptsBody,
    studio: Studio = Depends(get_studio),
    comfy: ComfyService = Depends(get_comfy),
    watch: str | None = Depends(progress_id),
) -> dict:
    """Render only some of the prompts, the way the project was last rendered.

    The settings are the saved recipe, so nothing is retyped and the other prompts'
    renders are left alone; the new images are held under each prompt's number.
    """
    return render_and_wait(studio, comfy, "prompts", body.model_dump(), watch)


@router.get("/generate/thumb/{image_id}")
def thumb(
    request: Request,
    image_id: str,
    w: int = Query(default=320),
    studio: Studio = Depends(get_studio),
    cache: ThumbCache = Depends(get_thumb_cache),
) -> Response:
    image = studio.generate.image(image_id)
    return thumb_response(image["file"], image_id, w, cache, request)


@router.get("/generate/peaks/{image_id}")
def track_peaks(
    request: Request,
    image_id: str,
    bars: int = Query(default=160),
    studio: Studio = Depends(get_studio),
    cache: ThumbCache = Depends(get_thumb_cache),
) -> Response:
    """A track's length and its loudness in ``bars`` steps, for the page to draw its waveform."""
    image = studio.generate.image(image_id)
    return peaks_response(image["file"], image_id, bars, cache, request)


@router.get("/generate/clip/{image_id}")
def clip_facts(
    request: Request,
    image_id: str,
    studio: Studio = Depends(get_studio),
    cache: ThumbCache = Depends(get_thumb_cache),
) -> Response:
    """A clip's frame count, frame rate, length and size, for the player to step it by frame."""
    image = studio.generate.image(image_id)
    return clip_response(image["file"], image_id, cache, request)


@router.get("/generate/frame/{image_id}")
def clip_frame_picture(
    request: Request,
    image_id: str,
    at: int = Query(default=0, ge=0),
    w: int = Query(default=160),
    studio: Studio = Depends(get_studio),
    cache: ThumbCache = Depends(get_thumb_cache),
) -> Response:
    """Frame ``at`` of a clip (from 0) as a JPEG, for the clip player's seek bar preview."""
    image = studio.generate.image(image_id)
    return frame_response(image["file"], image_id, at, w, cache, request)


@router.get("/generate/image/{image_id}")
def image(image_id: str, studio: Studio = Depends(get_studio)) -> Response:
    image = studio.generate.image(image_id)
    return image_response(image["file"], image_id)
