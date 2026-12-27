"""What each kind of render in a project's line does, for the line's worker to run.

The render routes used to do this inside the request. Now a request (or the page, or a
refine loop) puts the render in the project's :class:`RenderQueue`, and the queue's worker
calls :meth:`RenderJobs.run` when its turn comes, under a board job with the entry's id.
What the render reads -- the prompt list, the last recipe -- is read then, as it was when
the page held the line; :meth:`RenderJobs.validate` reads it once at asking time too, so a
render that cannot run is refused at once instead of failing in the line.

``run`` hands the queue (``keep``) how the render is made and where each image stands, so
a server stopped part-way resumes with exactly the images it had left.
"""

from __future__ import annotations

import random
import secrets
from collections.abc import Callable, Mapping
from contextlib import AbstractContextManager
from pathlib import Path
from typing import Annotated, Any, Literal, TypedDict, cast

from PIL import Image
from pydantic import BaseModel, Field, ValidationError

from comfy_batch import seed_sequence
from sprite_workbench.web.errors import Invalid, Missing
from workbench_audit import audited
from workbench_events import Rendered

from ... import lineage, model_prompts, prompt_outputs
from ...catalog.db import Character
from ...catalog.repository import CatalogRepository
from ...frameset import frame_records, read_set
from ...marks import MAX_TAGS
from ...services.comfy_service import SEED_LIMIT, prompt_enhancer
from ...services.media_knobs import media_knobs
from ...services.pipeline_takes import load_pipeline, mapped
from ...services.progress import Job
from ...services.references import is_ref, ref_id, store_reference
from .backdrop import Backdrop, filled_png, snap_colours, still_asked, with_backdrop
from .clip_canvas import ClipCanvas, canvas_png, check_fits, nearest_aspect
from .edit_slots import check_held, check_slots, slot_sources
from .generate_stage import source_ids
from .made_with import EditMaker, edited, generated
from .palette_use import extract, snap_file
from .sent_size import sent_size
from .sweep import SweepCell
from .variant_service import own_prompt

# Far above any images-per-prompt, so a new tile never shares an (prompt, image) slot
# with a failed one from the original run that a later retry is waiting to fill.
MORE_IMAGE_INDEX = 1000
# An edit's snap moves it back to the original's colours: those that cover it best.
SNAP_ACCENTS = "fold"
# The longest prompt an enhancer's answer is sent back as: they run longer than a person's words.
MAX_WRITTEN = 12000
# An edit's size that is the first picture's own (EditBody.size).
SOURCE_SIZE = "source"
# Knob values patched into a graph: {node id: {widget: value}}.
Overrides = dict[str, dict[str, object]]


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
    # Words put in front of every prompt at render time (a character's description); the page
    # asks for it with ``character`` and the route turns that into these plain values.
    prompt_prefix: str | None = Field(None, max_length=2000)
    # The catalog character the render is for, kept in the recipe so it can be told afterwards.
    character: dict[str, str] | None = None
    # Words put after every prompt (a palette's colours), and the palette itself, kept in the recipe;
    # ``snap`` is the colours to move every finished picture to. Set from ``use_palette`` by the route.
    prompt_suffix: str | None = Field(None, max_length=2000)
    palette: dict | None = None
    snap: list[str] | None = Field(None, max_length=16)
    # The background asked for behind every prompt that names none itself (backdrop.py).
    backdrop: Backdrop = None
    # Which cell of a sweep this render is ({id, axes, values, index, of}), put on every image it
    # makes so the gallery can lay a sweep out as a grid. Set by POST /renders/sweep.
    sweep: dict | None = None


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
    snap: list[str] | None = None
    backdrop: Backdrop = None


class MoreBody(BaseModel):
    image_id: str
    count: int = Field(8, ge=1, le=16)


class PromptsBody(BaseModel):
    indices: list[int] = Field(min_length=1, max_length=64)
    count: int = Field(1, ge=1, le=16)
    # For one prompt only: render these words under its number instead of its saved text, so a
    # refine round can try a proposal without rewriting the row. `seed` pins the first seed,
    # so a change between rounds comes from the words and not the dice.
    text: str | None = Field(None, max_length=4000)
    seed: int | None = Field(None, ge=0, lt=SEED_LIMIT)
    # The background to ask for when the last render says none; what that one said wins.
    backdrop: Backdrop = None


class ExactItem(BaseModel):
    prompt_index: int
    image_index: int
    seed: int
    prompt: str = Field(min_length=1)
    # The words sung with it, for a music pipeline.
    lyrics: str | None = Field(None, max_length=8000)
    # The render it is more of, for "more like this" resumed.
    from_id: str | None = None
    # The ComfyUI prompt it was queued as before a restart: waited on again while ComfyUI has it.
    prompt_id: str | None = Field(None, max_length=200)


class ItemsBody(BaseModel):
    """Exact images: what a render interrupted by a restart resumes as."""

    workflow: str
    items: list[ExactItem] = Field(min_length=1)
    size: str | None = None
    node_map: dict[str, str] | None = None
    overrides: dict[str, dict] | None = None
    sources: dict[str, str | list[str]] | None = None
    snap: list[str] | None = None
    # The background asked for behind each prompt that names none; the images keep their words
    # without it.
    backdrop: Backdrop = None
    images_per_prompt: int | None = None
    # The images the render made before the restart: its answer leads with them.
    made: list[str] | None = None
    # A render asked again (POST /generate/again): no run of the prompts, so how the project was
    # last rendered and its last run stay as they are; and the tab it is filed in, none when it is
    # under no prompt of this project.
    apart: bool = False
    tab: str | None = Field(None, max_length=64)


class EditBody(BaseModel):
    """Frames of a set through an edit pipeline (this set ▾ › edit with a pipeline…): every
    picture the workflow takes is the frame, and the prompt is the instruction. ``images`` instead
    of ``set`` and ``frames`` sends held renders (or kept ``ref:`` pictures): renders edited from
    the gallery, or a picked view as the start frame of a clip (catalog › make the missing
    directions)."""

    workflow: str
    set: str | None = Field(None, min_length=1, max_length=200)
    # Which frames, from 0, in the order they are sent.
    frames: list[int] | None = Field(None, min_length=1, max_length=64)
    images: list[str] | None = Field(None, min_length=1, max_length=64)
    # What each of ``frames`` looks like, a kept ``ref:`` picture per frame (``POST
    # /build/frames/shown``): edit's redraw sends the frames with their hand work, numbered as
    # edit numbers them. Left out, the set's own frames are sent.
    shown: list[str] | None = Field(None, min_length=1, max_length=64)
    instruction: str = Field(min_length=1, max_length=4000)
    # How many seeds each frame is rendered with; every frame takes the same ones, so the
    # frames of one seed stay alike.
    seeds: int = Field(1, ge=1, le=8)
    seed: int | None = Field(None, ge=0, lt=SEED_LIMIT)
    # "increment": each seed after the first takes the next; "random": each its own.
    seed_strategy: Literal["increment", "random"] = "increment"
    # Like 768x768, or "source" for the first picture's own size (as sent, with ``max_side``);
    # the workflow's when left out.
    size: str | None = None
    # The longest side every picture is sent at: one longer is made smaller first (its aspect
    # kept, never larger), so a Qwen edit is not handed a picture too big for it. The held
    # pictures stay as they are. Left out, they are sent as they are; ignored with ``canvas``.
    max_side: int | None = Field(None, ge=64, le=8192)
    # What each Load Image node gets, by node: "picture" (the picture being edited), "none"
    # (a reference taken out of the graph) or another picture (a held render or a kept `ref:`).
    # Sent, a reference it leaves out gets nothing and any other node the picture; left out,
    # every node gets the picture.
    slots: dict[str, Annotated[str, Field(min_length=1, max_length=200)]] | None = Field(
        None, max_length=16
    )
    # How many colours of the set's first frame to move every result to; none leaves them.
    snap: int | None = Field(None, ge=2, le=32)
    # What every result is labelled with in the gallery, instead of `<set> · frame N · edited`
    # (or `<the render's label> · edited`).
    label: str | None = Field(None, min_length=1, max_length=120)
    # The edit's own words (`edited`, `rotate` and a side, `moves` and a move, a character's
    # name): every result carries its picture's tags first, and these after them as the app's.
    tags: list[str] | None = Field(None, max_length=MAX_TAGS)
    # Send the instruction straight to the model when the pipeline would have an LLM rewrite it
    # first (a prompt enhancer); a pipeline without one ignores it.
    skip_enhancer: bool = False
    # The background asked for: its words follow the instruction (which stays as typed) unless
    # that names one, a see-through picture is sent on it, and a snap keeps it.
    backdrop: Backdrop = None
    # The whole prompt the pipeline's enhancer wrote from the instruction, read before the render
    # (``POST /generate/written-prompt``): exactly this is sent, past the enhancer, while the
    # instruction stays what was asked. For one picture of ``images``; kept on each result
    # (``made_with.written``).
    written: str | None = Field(None, min_length=1, max_length=MAX_WRITTEN)
    # A variant (assets › a variant…): the instruction is the whole prompt, the one that made
    # the picture with what should differ changed, so the results are `<label> · variant` and
    # their prompt is their own. Of `images` only.
    variant: bool = False
    # The dialog that asked, kept on every result (``made_with.py``) so it can be asked again
    # there; left out, what the body says: a variant, frames of a set, or an edit.
    maker: EditMaker | None = None
    # Render-knob overrides as {node_id: {widget: value}}: a clip's length when make moves asks
    # each move for its own, the steps or sampler a variant is asked with (the pipeline's saved
    # values otherwise).
    overrides: dict[str, dict] | None = None
    # The canvas each of ``images`` is placed on before it is sent (make moves' clip canvas):
    # the picture at its own size, and the render asked at the canvas's size. Not with ``set``
    # or ``size``.
    canvas: ClipCanvas | None = None
    # Set when a restart cut the edit off and it is resumed: the images (by ``image_index``)
    # that had ended and are not made again, and the ones made, which its answer leads with.
    skip: list[int] | None = Field(None, max_length=512)
    made: list[str] | None = None
    # A catalog character the first result is a picture of (a new variation's, catalog › make ›
    # a variation…): when the render lands, the server keeps it in the library, makes it the
    # character's portrait if it has none and adds it to its gallery as a reference, whether or
    # not the page that asked is still open.
    portrait_of: str | None = Field(None, min_length=1, max_length=8)


BODIES = {
    "queue": QueueBody,
    "retry": RetryBody,
    "more": MoreBody,
    "prompts": PromptsBody,
    "items": ItemsBody,
    "edit": EditBody,
}


def parse_size(value: str | None) -> tuple[int, int] | None:
    if not value:
        return None
    try:
        width, height = (int(part) for part in value.lower().replace("×", "x").split("x", 1))
    except ValueError:
        raise Invalid("render.size_malformed", "size must look like 768×768") from None
    if width < 1 or height < 1:
        raise Invalid("render.size_too_small", "size must be at least 1x1")
    return width, height


def prompt_texts(studio) -> list[str]:
    """The prompts a render uses, in order: the non-blank ones, numbered from zero."""
    return [p["prompt"] for p in studio.prompts.prompts if p["prompt"].strip()]


def prompt_lyrics(studio) -> list[str | None]:
    """Each of :func:`prompt_texts`' prompts' lyrics, or None for one without."""
    return [p.get("lyrics") for p in studio.prompts.prompts if p["prompt"].strip()]


class PromptRow(TypedDict):
    """A row of the batch as a render reads it: its words and the saved prompt it came from."""

    text: str
    library: str | None


def prompt_rows(studio) -> list[PromptRow]:
    """Each of :func:`prompt_texts`' prompts with the saved prompt it came from, if any."""
    return [
        {"text": p["prompt"], "library": p.get("from_library")}
        for p in studio.prompts.prompts
        if p["prompt"].strip()
    ]


def _made(
    image: Mapping[str, object], kind: str, body: BaseModel, rows: list[PromptRow]
) -> prompt_outputs.Made:
    """A render just made, with the batch row it was made from: the row its prompt number names
    (the words a refine round tried instead, for that one row). An edit has no row, and more of
    a render is of that render rather than of the row there now: both are paired by their words
    (more is paired as its render too, `prompt_outputs.inherit`)."""
    index = image.get("prompt_index")
    numbered = kind not in ("edit", "more") and isinstance(index, int) and index < len(rows)
    row = rows[index] if numbered and isinstance(index, int) else None
    text = row["text"] if row is not None else str(image.get("prompt") or "")
    if isinstance(body, PromptsBody) and body.text is not None:
        text = body.text.strip()
    media = image.get("media")
    return {
        "id": str(image["id"]),
        "media": media if isinstance(media, str) else None,
        "text": text,
        "library": row["library"] if row is not None else None,
    }


def _source_of(kind: str, body: BaseModel) -> str:
    """What made the renders, as a pairing says it: render, more, edit or variant."""
    if isinstance(body, EditBody):
        return "variant" if body.variant else "edit"
    return "more" if kind == "more" else "render"


def _sung(lyrics: list[str | None]) -> list[str | None] | None:
    """The lyrics to hand comfy-batch: None when no prompt has any, as for a picture."""
    return lyrics if any(words is not None for words in lyrics) else None


def _name(ref: str) -> str:
    return (ref.partition(":")[2] or ref).removesuffix(".json")


def reused_recipe(studio, comfy, indices: list[int]) -> dict:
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
            same = comfy.resolve_workflow(chosen, studio.folder) == comfy.resolve_workflow(
                recipe["workflow"], studio.folder
            )
        except (KeyError, ValueError, OSError):
            same = True  # one of them is gone; the render itself says which
        if same:
            return recipe
    if not chosen:
        raise Invalid(
            "render.no_settings",
            "render once from the Generate step first; the settings it used are reused",
        )
    # A reference picture is optional (generate_stage.without_unfilled_references): only the
    # pictures a render cannot do without are asked of a prompt.
    wanted = [
        w
        for w in studio.generate.sources(comfy.resolve_workflow(chosen, studio.folder))
        if w.get("role") != "reference"
    ]
    sources = None
    if wanted:
        if len(wanted) > 1:
            raise Invalid(
                "render.many_starts",
                "{pipeline} starts from {count} pictures; render it from the Generate "
                "step, where each is chosen",
                pipeline=_name(chosen),
                count=len(wanted),
            )
        listed = [p for p in studio.prompts.prompts if p["prompt"].strip()]
        ids = [(p.get("source") or {}).get("render_id") for p in listed]
        missing = [i for i in indices if not (0 <= i < len(ids) and ids[i])]
        if missing:
            numbers = ", ".join(str(i + 1).zfill(2) for i in missing)
            raise Invalid(
                "render.prompt_without_start",
                "{pipeline} starts from a picture, and prompt {numbers} has none of its own; "
                "choose its start frame on the Generate step and render it from there",
                pipeline=_name(chosen),
                numbers=numbers,
            )
        filler = next(i for i in ids if i)
        sources = {wanted[0]["node"]: [i or filler for i in ids]}
    return {
        "workflow": chosen,
        "size": None,
        "node_map": None,
        "overrides": None,
        "sources": sources,
    }


def with_own_pictures(
    recipe: Mapping[str, object], own: list[str | None], needed: list[str], indices: list[int]
) -> dict[str, object]:
    """``recipe`` with the picture of each prompt that has one of its own (``own``, by prompt) in
    place of the one the last render gave it: a row handed over with its picture starts from that
    picture, not from what the tab rendered before. Only for a pipeline that needs exactly one
    picture (``needed``, its nodes); with several, which one a prompt's is for cannot be told."""
    kept = dict(recipe)
    if len(needed) != 1 or not any(own[i] for i in indices if 0 <= i < len(own)):
        return kept
    sources = cast("Mapping[str, str | list[str | None]]", recipe.get("sources") or {})
    given = sources.get(needed[0])
    last = [given] * len(own) if isinstance(given, str) else list(given or [])
    last += [None] * (len(own) - len(last))
    picked = [mine or before for mine, before in zip(own, last, strict=False)]
    if not all(picked[i] for i in indices if 0 <= i < len(picked)):
        return kept  # refused by the render, which says which prompt has none
    filler = next(one for one in picked if one)
    return {**kept, "sources": {**sources, needed[0]: [one or filler for one in picked]}}


# An event of a render, as ComfyUI's batch reports it: its keys depend on its kind.
Event = dict[str, Any]  # pyright: ignore[reportExplicitAny] -- keys depend on the kind


def _apply(job: Job, at: int, event: Event) -> None:
    """What an event of a render does to its job's item ``at``."""
    match event["event"]:
        case "queued":
            job.update_item(at, status="running", seed=event.get("seed"))
        case "submitted":
            job.submitted(event["prompt_id"], event["prompt_index"])
            job.update_item(at, prompt_id=event["prompt_id"])
        case "reach":
            job.comfy_reached(event["reachable"])
        case "node":
            job.update_item(
                at, node=event.get("class_type") or event["node"], step=None, steps=None
            )
        case "step":
            job.update_item(at, step=event["step"], steps=event["steps"])
        case "done":
            ids = event.get("image_ids") or [None]
            # What it made, so the live tile marks a clip or a track as one.
            made = (event.get("images") or [{}])[0]
            job.update_item(
                at,
                status="done",
                image_id=ids[0],
                media=made.get("media", "image"),
                step=None,
                steps=None,
            )
        case "failed":
            job.update_item(
                at,
                status="failed",
                error=event["error"],
                failure=event.get("failure"),
                step=None,
                steps=None,
            )
        case "aborted" | "skipped" as ended:
            job.update_item(at, status=ended, step=None, steps=None)


# The events that also tell the queue.
_KEPT = ("queued", "submitted", "done", "failed", "aborted", "skipped")


def track(
    job: Job,
    keep: Callable[..., None] | None = None,
    finish: Callable[[str], None] | None = None,
) -> Callable[[dict[str, object]], None]:
    """Feed a render's events into the job the page is watching, one item per image, and
    tell ``keep`` (the queue) whenever an image starts or ends. ``finish`` is what is still done
    to each image made, before it counts as done: a render cut off after it leaves none half done."""

    def on_event(event: dict) -> None:
        at = event["index"]
        if finish is not None and event["event"] == "done":
            for image_id in event.get("image_ids") or []:
                finish(image_id)
        _apply(job, at, event)
        if keep is not None and event["event"] in _KEPT:
            keep(items=job.items())

    return on_event


def _rendered(answer: dict) -> str:
    made = len(answer.get("run_image_ids") or [])
    failed = len(answer.get("failed") or [])
    said = f"{made} made" + (f", {failed} failed" if failed else "")
    return f"stopped, {said}" if answer.get("stopped") else said


class RenderJobs:
    """The renders of the project ``studio``, made with the app's ComfyUI and board."""

    def __init__(self, state, studio) -> None:
        self.state = state
        self.studio = studio

    @property
    def comfy(self):
        return self.state.comfy

    @property
    def board(self):
        return self.state.progress

    # ---- asking -------------------------------------------------------------------

    def parse(self, kind: str, body: dict) -> BaseModel:
        try:
            return BODIES[kind].model_validate(body)
        except ValidationError as e:
            first = e.errors()[0]
            where = ".".join(str(p) for p in first.get("loc", ()))
            if where:
                raise Invalid(
                    "render.field_invalid",
                    "{field}: {reason}",
                    field=where,
                    reason=first.get("msg"),
                ) from None
            raise Invalid("render.body_invalid", "{reason}", reason=first.get("msg")) from None

    def validate(self, kind: str, body: dict) -> None:
        """Raise a ValueError now for a render that could not run when its turn came."""
        parsed = self.parse(kind, body)
        # A queue has no plan of its own and an edit checked only answers none: the body says it.
        plan = self._prepare(kind, parsed, dry=True).get("plan") or parsed.model_dump()
        path = self.comfy.resolve_workflow(plan["workflow"], self.studio.folder)
        mapped(load_pipeline(path), path.name, plan.get("node_map"))

    def host_of(self, kind: str, body: Mapping[str, object]) -> str | None:
        """The saved ComfyUI host the pipeline of a job runs on, None for the one in use. More
        like one image and some of the prompts name no pipeline: theirs is the tab's, as
        :func:`reused_recipe` has it."""
        ref = body.get("workflow")
        if ref is None and kind in ("more", "prompts"):
            ref = self.studio.pipeline or (self.studio.generate.recipe or {}).get("workflow")
        return self.comfy.host_for(ref, self.studio.folder) if isinstance(ref, str) else None

    def on_host(self, host: str | None) -> AbstractContextManager[None]:
        """What is asked of ComfyUI inside goes to the saved ``host``, or to the one in use."""
        return self.comfy.on(host)

    # ---- running --------------------------------------------------------------------

    # A render runs on the render line's thread: it is audited as a job, its ComfyUI calls under it.
    @audited(
        "job",
        "render",
        target=lambda self, entry_id, kind, body, keep: f"{kind} · {entry_id}",
        scope=lambda self, entry_id, *_: {"job_id": entry_id, "project": str(self.studio.folder)},
        outcome=_rendered,
        announce=True,
    )
    def run(self, entry_id: str, kind: str, body: dict, keep) -> dict:
        parsed = self.parse(kind, body)
        prepared = self._prepare(kind, parsed, dry=False)
        # The batch's rows as the render reads them, for the saved prompts it is made from.
        rows = prompt_rows(self.studio)
        if kind == "queue":
            result = self._run_queue(entry_id, prepared, keep)
        elif kind == "edit":
            result = self._run_edit(entry_id, prepared, keep)
        else:
            result = self._run_items(entry_id, prepared, keep)
        self._pair(kind, parsed, rows, result.get("run_image_ids") or [])
        return result

    def _pair(
        self, kind: str, body: BaseModel, rows: list[PromptRow], image_ids: list[str]
    ) -> None:
        """Pair what the render made with the saved prompts it was made from (prompt_outputs)."""
        made: list[prompt_outputs.Made] = []
        for image_id in image_ids:
            try:
                image = self.studio.generate.image(image_id)
            except Missing:
                continue  # dropped from the index meanwhile
            made.append(_made(image, kind, body, rows))
        folder = self.studio.folder
        if isinstance(body, MoreBody):
            prompt_outputs.inherit(folder, body.image_id, image_ids, source="more")
        prompt_outputs.record(folder, made, source=_source_of(kind, body))

    def _prepare(self, kind: str, body: BaseModel, *, dry: bool) -> dict:
        """What the render will make, read from the project as it is now."""
        if kind == "edit":
            return self._prepare_edit(body, dry=dry)
        if kind == "queue":
            return self._prepare_queue(body)
        readers = {
            "retry": self._retry_items,
            "more": self._more_items,
            "prompts": self._prompt_items,
        }
        items, plan = readers.get(kind, _given_items)(body)
        self.comfy.resolve_workflow(plan["workflow"], self.studio.folder)
        parse_size(plan.get("size"))
        return {"items": items, "plan": plan, "kind": kind, "made": getattr(body, "made", None)}

    def _prepare_queue(self, body: BaseModel) -> dict:
        """Every prompt of the list, with the run's prefix and suffix."""
        studio = self.studio
        prompts = prompt_texts(studio)
        if not prompts:
            raise Invalid("render.no_prompts", "there are no prompts to render; write some first")
        self.comfy.resolve_workflow(body.workflow, studio.folder)
        parse_size(body.size)
        if body.images_per_prompt < 1:
            raise Invalid(
                "render.images_per_prompt_too_small", "images_per_prompt must be at least 1"
            )
        said = body.model_dump()
        prompts = [_as_said(p, said) for p in prompts]
        return {"body": body, "prompts": prompts, "lyrics": _sung(prompt_lyrics(studio))}

    def _retry_items(self, body: RetryBody) -> tuple[list[dict], dict]:
        """The failed or unmade images asked for, each with the text it was asked with, even if
        the list was edited since; rendered as their run was, in the sweep cell it was."""
        studio = self.studio
        if not body.items:
            raise Invalid("render.nothing_to_retry", "there is nothing to retry")
        prompts = prompt_texts(studio)
        lyrics = prompt_lyrics(studio)
        items = []
        for item in body.items:
            asked = studio.generate.asked_item(item.prompt_index, item.image_index)
            if asked is None:
                if not 0 <= item.prompt_index < len(prompts):
                    raise Invalid(
                        "render.prompt_gone",
                        "prompt {number} is no longer in the list",
                        number=item.prompt_index + 1,
                    )
                asked = {
                    "prompt": _as_said(prompts[item.prompt_index], studio.generate.recipe or {}),
                    "lyrics": lyrics[item.prompt_index],
                }
            items.append(
                {**item.model_dump(), "prompt": asked["prompt"], "lyrics": asked.get("lyrics")}
            )
        plan, recipe = _body_plan(body), studio.generate.recipe
        if not recipe or recipe["workflow"] != plan["workflow"]:
            return items, plan  # another pipeline chosen since: its nodes are not the run's
        return items, _in_its_cell(_as_it_ran(plan, recipe), studio.generate.last_sweep())

    def _more_items(self, body: BaseModel) -> tuple[list[dict], dict]:
        """More like one image: its prompt again at new seeds, rendered the way it was."""
        studio = self.studio
        source = studio.generate.image(body.image_id)
        if source.get("prompt_index") is None or not source.get("prompt"):
            raise Invalid("render.no_prompt_known", "this image does not say which prompt made it")
        recipe = reused_recipe(studio, self.comfy, [source["prompt_index"]])
        base = secrets.randbelow(SEED_LIMIT - body.count)
        items = [
            {
                "prompt_index": source["prompt_index"],
                "image_index": MORE_IMAGE_INDEX + k,
                "seed": base + k,
                "prompt": source["prompt"],
                "lyrics": source.get("lyrics"),
                "from_id": source["id"],
            }
            for k in range(body.count)
        ]
        return items, _plan_of(recipe)

    def _prompt_items(self, body: PromptsBody) -> tuple[list[dict[str, object]], dict[str, object]]:
        """``count`` more of each prompt asked for, each image taking the next seed."""
        studio = self.studio
        prompts = prompt_texts(studio)
        lyrics = prompt_lyrics(studio)
        wanted = sorted(set(body.indices))
        recipe = reused_recipe(studio, self.comfy, wanted)
        own = [
            (p.get("source") or {}).get("render_id")
            for p in studio.prompts.prompts
            if p["prompt"].strip()
        ]
        path = self.comfy.resolve_workflow(recipe["workflow"], studio.folder)
        needed = [w["node"] for w in studio.generate.sources(path) if w.get("role") != "reference"]
        recipe = with_own_pictures(recipe, own, needed, wanted)
        _check_prompts_body(body, wanted, len(prompts))
        # A clip or a track is asked for no background: a clip has its start picture's.
        is_picture = self.comfy.media_of(path) == "image"
        asked = (recipe.get("backdrop") or body.backdrop) if is_picture else None
        recipe = {**recipe, "backdrop": asked}
        spread = len(wanted) * body.count
        base = body.seed if body.seed is not None else secrets.randbelow(SEED_LIMIT - spread)
        items = [
            {
                "prompt_index": index,
                "image_index": MORE_IMAGE_INDEX + k,
                "seed": base + at * body.count + k,
                "prompt": _as_said(
                    body.text.strip() if body.text is not None else prompts[index], recipe
                ),
                "lyrics": lyrics[index],
            }
            for at, index in enumerate(wanted)
            for k in range(body.count)
        ]
        return items, _plan_of(recipe)

    def _run_queue(self, entry_id: str, prepared: dict, keep) -> dict:
        studio, comfy, board = self.studio, self.comfy, self.board
        body, prompts = prepared["body"], prepared["prompts"]
        workflow_path = comfy.resolve_workflow(body.workflow, studio.folder)
        size = parse_size(body.size)
        client = comfy.client()
        prompt_overrides = studio.generate.use_sources(
            client, workflow_path, body.sources, len(prompts)
        )
        per = body.images_per_prompt
        # The seeds run_batch will draw, worked out the same way, so each image's is known
        # before it starts: an interrupted render resumes with them.
        seeds = seed_sequence(
            base=body.seed,
            strategy=body.seed_strategy,
            scope=body.seed_scope,
            prompt_count=len(prompts),
            images_per_prompt=per,
            rng=random.Random(body.seed),
        )
        with board.job(entry_id, "rendering", total=len(prompts) * per) as job:
            job.phase("rendering")
            job.attach(getattr(client, "interrupt", None))
            # One item per generation, all queued up front so the page can lay out every
            # prompt's tiles before the first image exists.
            media = comfy.media_of(workflow_path)
            job.set_items(_queued_items(prompts, prepared["lyrics"], seeds, per, media))
            keep(plan=_queue_plan(body), items=job.items())
            result = studio.generate.queue(
                client,
                workflow_path=workflow_path,
                prompts=prompts,
                sent=[_as_sent(prompt, body.backdrop) for prompt in prompts],
                lyrics=prepared["lyrics"],
                size=size,
                seed=body.seed,
                seed_strategy=body.seed_strategy,
                seed_scope=body.seed_scope,
                images_per_prompt=per,
                node_map_overrides=body.node_map,
                overrides=body.overrides,
                prompt_overrides=prompt_overrides,
                # "More like this" later renders the way this run did.
                recipe=_queue_recipe(body),
                source_renders=source_ids(body.sources, len(prompts)),
                made_with=[
                    generated(_body_plan(body), own)
                    for own in source_ids(body.sources, len(prompts))
                ],
                sweep=body.sweep,
                on_progress=lambda done, total: job.counts(done, total),
                on_event=track(
                    job, keep, self._snapping(body.snap, still_asked(prompts, body.backdrop))
                ),
                should_stop=job.should_stop,
                gate=job.gate,
            )
            result = {**result, "last_run": studio.generate.note_job(entry_id)}
            if result.get("stopped") or result.get("aborted") or result.get("not_rendered"):
                studio.generate.note_unfinished(job.items())
                result = {**result, **studio.generate.payload()}
            self._record(result["run_image_ids"], body.seed, body.workflow)
            return result

    def _prepare_edit(self, body: EditBody, *, dry: bool) -> dict:
        """The frames kept as references of the project (a frame set can change or go; a
        reference stays), and one exact image per frame and seed, held under no prompt."""
        studio, comfy = self.studio, self.comfy
        workflow_path = comfy.resolve_workflow(body.workflow, studio.folder)
        wanted = studio.generate.sources(workflow_path)
        if not wanted:
            raise Invalid(
                "render.edit_needs_picture",
                "{pipeline} takes no picture; an edit needs a workflow with a Load Image node",
                pipeline=_name(body.workflow),
            )
        if (body.set is None) == (body.images is None) or (
            body.set is not None and body.frames is None
        ):
            raise Invalid("render.edit_nothing_sent", "send a set and its frames, or images")
        check_slots(studio.generate, body.slots, wanted)
        _check_written(body, workflow_path)
        if dry:
            self._check_portrait_of(body.portrait_of)
        if body.images is not None:
            return self._prepare_pictures(body, wanted, dry=dry)
        if body.canvas is not None:
            raise Invalid("render.canvas_pictures_only", "a canvas is for pictures sent as images")
        sent = self._sent_frames(body)
        frames = list(sent)
        _check_size(body.size)
        _check_edit_seeds(body)
        if dry:
            return {}
        refs = []
        for file in sent.values():
            refs.append(ref_id(store_reference(studio.folder, file.read_bytes(), file.suffix)))
        instruction = body.instruction.strip()
        # A frame as edit shows it is numbered as edit has it, not as the set was made.
        made_from = [] if body.shown else self._frame_renders(body.set)
        items = _edit_items(
            body,
            [
                (
                    f"{body.set} · frame {index + 1} · edited",
                    {"set": body.set, "frame": index, "instruction": instruction},
                    made_from[index] if index < len(made_from) else None,
                )
                for index in frames
            ],
        )
        colors = extract(sent[frames[0]], body.snap, accents=SNAP_ACCENTS) if body.snap else None
        return {
            "items": items,
            "kind": "edit",
            "body": body,
            "colors": colors,
            "frames": len(frames),
            "pictures": refs,
            "plan": {
                "workflow": body.workflow,
                "size": _edit_size(body.size, sent[frames[0]], body.max_side),
                "sources": slot_sources(body.slots, wanted, self._on_backdrop(refs, body.backdrop)),
            },
        }

    def _prepare_pictures(self, body: EditBody, wanted: list[dict], *, dry: bool) -> dict:
        """Held renders (or kept pictures) through the workflow, as frames of a set are: each is
        every picture the workflow takes, and each result names it as what it was made from."""
        studio = self.studio
        images = list(dict.fromkeys(body.images))
        for image_id in images:
            check_held(studio.generate, image_id)
        _check_size(body.size)
        _check_edit_seeds(body)
        if body.canvas is not None:
            self._check_canvas(body.canvas, body.size, images)
        if dry:
            return {}
        instruction = body.instruction.strip()

        # A render is named by its own label (a picture held with one), else by its prompt's.
        labels = {p["prompt"]: p["label"] for p in studio.prompts.prompts}

        word = "variant" if body.variant else "edited"

        def edited(image_id: str) -> str:
            """What an edit of a held render is called: `<its name> · edited` (`· variant`)."""
            if is_ref(image_id):
                return word
            image = studio.generate.image(image_id)
            label = image.get("label") or labels.get(image.get("prompt") or "") or ""
            return f"{label} · {word}" if label else word

        def edit_of(image_id: str) -> dict:
            """What a result keeps of how it was made. An edit's prompt is only its instruction,
            so it keeps the prompt that made its picture; a variant's prompt is its own."""
            edit = {"image": image_id, "instruction": instruction}
            if body.variant:
                return {**edit, "variant": True}
            if is_ref(image_id):
                return edit
            made = own_prompt(studio.generate.image(image_id), studio.generate.image)
            return {**edit, "prompt": made["prompt"]}

        items = _edit_items(
            body,
            [
                (None if body.label else edited(image_id), edit_of(image_id), image_id)
                for image_id in images
            ],
        )
        first = studio.generate.source_file(images[0])
        colors = extract(first, body.snap, accents=SNAP_ACCENTS) if body.snap else None
        sources = slot_sources(body.slots, wanted, images)
        canvas = body.canvas
        return {
            "items": items,
            "kind": "edit",
            "body": body,
            "colors": colors,
            "frames": len(images),
            "pictures": images,
            "plan": {
                "workflow": body.workflow,
                # On a canvas, the picture is sent placed on it and rendered at its size.
                "size": (
                    f"{canvas.w}x{canvas.h}"
                    if canvas
                    else _edit_size(body.size, first, body.max_side)
                ),
                "sources": (
                    slot_sources(body.slots, wanted, self._on_canvas(images, canvas))
                    if canvas
                    else slot_sources(body.slots, wanted, self._on_backdrop(images, body.backdrop))
                ),
            },
            # Each result is linked to every picture it was given, by the node's title.
            "source_renders": [
                {node: ids[at] for node, ids in sources.items()} for at in range(len(images))
            ],
        }

    def _check_canvas(self, canvas: ClipCanvas, size: str | None, images: list[str]) -> None:
        """A canvas decides the render's size itself, and holds every picture whole."""
        if size is not None:
            raise Invalid(
                "render.canvas_with_size", "a canvas sets the size; send one or the other"
            )
        for image_id in images:
            with Image.open(self.studio.generate.source_file(image_id)) as picture:
                check_fits(canvas, picture.size)

    def _on_canvas(self, images: list[str], canvas: ClipCanvas) -> list[str]:
        """Each picture placed on the canvas, kept as a reference of the project (the same
        picture on the same canvas is the same file, so a resumed edit sends it again); what is
        sent in its place. Its results still name the picture itself as what they came from."""
        placed = []
        for image_id in images:
            data = self.studio.generate.source_file(image_id).read_bytes()
            placed.append(
                ref_id(store_reference(self.studio.folder, canvas_png(data, canvas), ".png"))
            )
        return placed

    def _on_backdrop(self, images: list[str], backdrop: str | None) -> list[str]:
        """Each picture as it is sent: a see-through one laid on the background asked for (a kept
        reference, the same file every time), any other as it is."""
        sent = []
        for image_id in images:
            filled = filled_png(self.studio.generate.source_file(image_id), backdrop)
            sent.append(
                ref_id(store_reference(self.studio.folder, filled, ".png")) if filled else image_id
            )
        return sent

    def _canvas_aspect(self, body: EditBody, workflow_path: Path) -> Overrides | None:
        """A pipeline that sizes its clip by an aspect ratio (H3's ResolutionSelector) asked for
        the one nearest the canvas's; one that types a width and height takes the canvas's size
        (the plan's ``size``) instead, and one asked without a canvas keeps its own."""
        if body.canvas is None:
            return None
        size = media_knobs(load_pipeline(workflow_path), self.comfy.object_info())["size"]
        if not size or size["mode"] != "aspect":
            return None
        aspect = size["aspect"]
        chosen = nearest_aspect(aspect["options"], body.canvas.w, body.canvas.h)
        return {size["node"]: {aspect["widget"]: chosen}} if chosen else None

    def _run_edit(self, entry_id: str, prepared: dict, keep) -> dict:
        """Render the edits one image at a time, each held under no prompt and recorded in the
        history as edited from the frame set. One cut off by a restart is resumed from its own
        body (``skip``, ``made``: :meth:`RenderQueue.resume_as`), so only the rest is made."""
        studio, comfy, board = self.studio, self.comfy, self.board
        items, plan, body = prepared["items"], prepared["plan"], prepared["body"]
        workflow_path = comfy.resolve_workflow(plan["workflow"], studio.folder)
        client = comfy.client()
        prompt_overrides = studio.generate.use_sources(
            client,
            workflow_path,
            plan["sources"],
            prepared["frames"],
            # A picture on a canvas is sent at its own size: the canvas decides the render's.
            max_side=None if body.canvas else body.max_side,
        )
        overrides = _merged(
            _edit_overrides(body, workflow_path), self._canvas_aspect(body, workflow_path)
        )
        with board.job(entry_id, "editing", total=len(items)) as job:
            job.phase("editing")
            job.attach(getattr(client, "interrupt", None))
            job.set_items(
                [
                    _job_row(
                        at,
                        None,
                        item,
                        media=comfy.media_of(workflow_path),
                        **(
                            {"frame": item["hold"]["edit"]["frame"]}
                            if "frame" in item["hold"]["edit"]
                            else {}
                        ),
                    )
                    for at, item in enumerate(items)
                ]
            )
            keep(items=job.items())
            snap = self._snapping(
                prepared["colors"], still_asked([body.instruction], body.backdrop)
            )

            def finish(image_id: str) -> None:
                if snap is not None:
                    snap(image_id)
                if body.set is not None:
                    # Pictures are linked as they are held (`source_renders`); frames of a set here.
                    self._link_edit(body.set, image_id)

            result = studio.generate.retry(
                client,
                workflow_path=workflow_path,
                items=_edits_asked(body, items, prepared["pictures"]),
                size=parse_size(plan.get("size")),
                node_map_overrides=None,
                overrides=overrides,
                prompt_overrides=prompt_overrides,
                source_renders=prepared.get("source_renders"),
                on_progress=lambda done, total: job.counts(done, total),
                on_event=track(job, keep, finish),
                should_stop=job.should_stop,
                gate=job.gate,
                merge=False,
            )
            made = result["run_image_ids"]
            self._record(made, items[0]["seed"], plan["workflow"])
            pictured = self._picture_of(body.portrait_of, made)
            if pictured is not None:
                result = {**result, "portrait_of": pictured}
            return _with_earlier(result, body.made)

    def _catalog(self):
        return self.state.catalog_db.for_folder(self.studio.folder)

    def _check_portrait_of(self, character_id: str | None) -> None:
        """A render aimed at a character asks for one the catalog has."""
        if not character_id:
            return
        with self._catalog().reading() as session:
            if session is None or session.get(Character, character_id) is None:
                raise Missing("catalog.missing", "no such {what}", what="character")

    def _picture_of(self, character_id: str | None, image_ids: list[str]) -> dict | None:
        """The first picture a render made, kept in the library and given to the character it
        was aimed at: its portrait when it has none, and a reference in its gallery. None when
        nothing was aimed or made, or the character was removed meanwhile."""
        if not character_id or not image_ids:
            return None
        entry = self.state.save_flow.library_entries(self.studio, [image_ids[0]])[0]
        link = {"kind": "library", "ref": entry["id"], "project": None}
        with self._catalog().writing() as session:
            character = session.get(Character, character_id)
            if character is None:
                return None
            repo = CatalogRepository(session)
            portrait = not character.portrait_ref
            if portrait:
                repo.save_character({"id": character_id, "portrait": link})
            repo.add_references(character_id, [link])
        return {"character_id": character_id, "picture": link, "portrait": portrait}

    def _link_edit(self, name: str, image_id: str) -> None:
        """An edit in the history as made from the frame set (its ``edit`` says which frame)."""
        studio = self.studio
        parent = {**studio.set_node(name), "role": "edited from"}
        try:
            child = studio.generate.history_node(studio.generate.image(image_id))
        except KeyError:
            return  # dropped from the index since; the history has nothing to link
        lineage.link(studio.folder, child, [parent], op="edit")

    def _frame_renders(self, name: str | None) -> list[str | None]:
        """The render each frame of set ``name``'s current version was made from, by frame (None
        for one from no render; empty for a folder opened as a set): whose tags its edits carry."""
        try:
            recorded = frame_records(read_set(self.studio.folder, str(name))["frames"])
        except Missing:
            return []
        made_from = [recorded(f.name).get("render_id") for f in self.studio.frame_files(str(name))]
        return [render if isinstance(render, str) else None for render in made_from]

    def _sent_frames(self, body: EditBody) -> dict[int, Path]:
        """The file each frame asked for is sent as, each once: the current version's, or what
        edit showed of it (``shown``); refused when the set (``frameset.missing``), a frame or a
        shown picture is not there."""
        files = self.studio.frame_files(body.set)
        if body.shown is not None:
            asked = body.frames or []
            if len(body.shown) != len(asked):
                raise Invalid("render.shown_mismatch", "send one shown picture per frame")
            for image_id in body.shown:
                check_held(self.studio.generate, image_id)
            return {
                index: self.studio.generate.source_file(image_id)
                for index, image_id in zip(asked, body.shown, strict=True)
            }
        frames = list(dict.fromkeys(body.frames))
        outside = [i for i in frames if not 0 <= i < len(files)]
        if outside:
            raise Invalid(
                "render.no_such_frame",
                "{set} has {count} frames; there is no frame {number}",
                set=body.set,
                count=len(files),
                number=outside[0] + 1,
            )
        return {index: files[index] for index in frames}

    def _record(self, image_ids: list[str], seed: int, workflow: str) -> None:
        """A row in the activity log for what a render made; one that made nothing (failed again,
        or stopped) is worth no row."""
        if image_ids:
            self.studio.events.record(
                Rendered(count=len(image_ids), seed=seed, workflow=workflow, image_ids=image_ids)
            )

    def _snapping(
        self, colors: list[str] | None, backdrop: str | None
    ) -> Callable[[str], None] | None:
        """What moves a picture the render made to the palette, when it asked for that; the
        background asked for stays the colour it is."""
        if not colors:
            return None
        palette = snap_colours(colors, backdrop)

        def snap(image_id: str) -> None:
            image = self.studio.generate.image(image_id)
            if image.get("media", "image") == "image":
                snap_file(Path(image["file"]), palette)

        return snap

    def _run_items(self, entry_id: str, prepared: dict, keep) -> dict:
        """Render ``items`` one image at a time, each under the prompt it belongs to.

        What a retry, "more like this", a row's render and a resumed render have in common:
        every item is its own one-image batch, so a failure stays with its tile and the
        held image keeps the prompt index it was asked for.
        """
        studio, comfy, board = self.studio, self.comfy, self.board
        items, plan = prepared["items"], prepared["plan"]
        workflow, sources = plan["workflow"], plan.get("sources")
        workflow_path = comfy.resolve_workflow(workflow, studio.folder)
        client = comfy.client()
        count = max(i["prompt_index"] for i in items) + 1
        prompt_overrides = studio.generate.use_sources(
            client, workflow_path, sources, count, exact=False
        )
        if prepared.get("made"):
            studio.generate.carry_on_run(prepared["made"])
        with board.job(entry_id, "rendering", total=len(items)) as job:
            job.phase("rendering")
            job.attach(getattr(client, "interrupt", None))
            job.set_items(
                [
                    _job_row(
                        at,
                        item["prompt_index"],
                        item,
                        media=comfy.media_of(workflow_path),
                        lyrics=item.get("lyrics"),
                        from_id=item.get("from_id"),
                    )
                    for at, item in enumerate(items)
                ]
            )
            keep(plan=plan, items=job.items())
            made_from = source_ids(sources, count)
            is_apart = bool(plan.get("apart"))
            tab = plan.get("tab")
            filed = {} if not is_apart else {"tab": tab} if tab else {"prompt_index": None}
            backdrop = still_asked([i["prompt"] for i in items], plan.get("backdrop"))
            result = studio.generate.retry(
                client,
                workflow_path=workflow_path,
                items=[
                    {
                        **i,
                        "sent": _as_sent(i["prompt"], plan.get("backdrop")),
                        "hold": {
                            **filed,
                            "made_with": generated(plan, made_from[i["prompt_index"]]),
                        },
                    }
                    for i in items
                ],
                size=parse_size(plan.get("size")),
                node_map_overrides=plan.get("node_map"),
                overrides=plan.get("overrides"),
                prompt_overrides=prompt_overrides,
                recipe=None if is_apart else _items_recipe(plan),
                source_renders=made_from,
                sweep=plan.get("sweep"),
                on_progress=lambda done, total: job.counts(done, total),
                on_event=track(job, keep, self._snapping(plan.get("snap"), backdrop)),
                should_stop=job.should_stop,
                gate=job.gate,
                merge=not is_apart,
            )
            if not is_apart:
                result = {**result, "last_run": studio.generate.note_job(entry_id)}
            self._record(result["run_image_ids"], items[0]["seed"], workflow)
            return _with_earlier(result, prepared.get("made"))


def _with_earlier(result: dict, made: list[str] | None) -> dict:
    """A resumed render's answer, led by the images it made before the restart cut it off."""
    if not made:
        return result
    return {**result, "run_image_ids": [*made, *result["run_image_ids"]]}


def _plan_of(recipe: dict) -> dict:
    return {
        key: recipe.get(key)
        for key in ("workflow", "size", "node_map", "overrides", "sources", "snap", "backdrop")
    }


def _body_plan(body: QueueBody | RetryBody | ItemsBody) -> dict[str, object]:
    """The plan a request names itself: its workflow, size, nodes, overrides and sources."""
    return {
        "workflow": body.workflow,
        "size": body.size,
        "node_map": body.node_map,
        "overrides": body.overrides,
        "sources": body.sources,
        "snap": body.snap,
        "backdrop": body.backdrop,
    }


def _as_it_ran(plan: dict[str, object], recipe: Mapping[str, object]) -> dict[str, object]:
    """A retry's ``plan`` with what the page cannot say again, from how the run was rendered: a
    character's references, the palette's strip and the colours to snap to. A picture the plan
    names wins."""
    ran = cast("Mapping[str, object]", recipe.get("sources") or {})
    named = cast("Mapping[str, object]", plan["sources"] or {})
    sources = {**ran, **{node: picked for node, picked in named.items() if picked}}
    return {
        **plan,
        "sources": sources or None,
        "snap": plan["snap"] or recipe.get("snap"),
        "backdrop": plan["backdrop"] or recipe.get("backdrop"),
    }


def _in_its_cell(plan: dict[str, object], sweep: SweepCell | None) -> dict[str, object]:
    """A retry's ``plan`` with the values of the sweep cell the run was: the page's form holds
    the settings the sweep started from, not the cell's."""
    if not sweep:
        return plan
    cell: Overrides = {}
    for axis, value in zip(sweep["axes"], sweep["values"], strict=True):
        cell.setdefault(axis["node"], {})[axis["widget"]] = value
    given = cast("Overrides | None", plan["overrides"])
    return {**plan, "overrides": _merged(given, cell), "sweep": sweep}


def _given_items(body: ItemsBody) -> tuple[list[dict], dict]:
    """The items a request lists, rendered by the plan it names."""
    apart = (
        {"apart": True, "tab": getattr(body, "tab", None)} if getattr(body, "apart", False) else {}
    )
    return [item.model_dump() for item in body.items], {**_body_plan(body), **apart}


def _check_prompts_body(body: BaseModel, wanted: list[int], prompt_count: int) -> None:
    """Every prompt asked for is listed, a text replaces exactly one, and the last image's
    seed (each takes the next) still fits a seed's range."""
    for index in wanted:
        if not 0 <= index < prompt_count:
            raise Invalid(
                "render.prompt_not_listed", "prompt {number} is not in the list", number=index + 1
            )
    if body.text is not None and (len(wanted) != 1 or not body.text.strip()):
        raise Invalid("render.text_for_one", "text replaces the words of exactly one prompt")
    spread = len(wanted) * body.count
    if body.seed is not None and body.seed + spread > SEED_LIMIT:
        raise Invalid(
            "render.seed_too_high",
            "seed is too high for {count} {things}; the highest is {highest}",
            count=spread,
            things="images",
            highest=SEED_LIMIT - spread,
        )


def _queued_items(prompts: list[str], lyrics, seeds, per: int, media: str) -> list[dict]:
    """One item per generation, all queued up front so the page can lay out every prompt's
    tiles before the first image exists. ``media`` is what the pipeline makes, so the count can
    say clip or track before the first one is done."""
    return [
        {
            "index": p * per + i,
            "prompt_index": p,
            "image_index": i,
            "status": "queued",
            "step": None,
            "steps": None,
            "node": None,
            "image_id": None,
            "error": None,
            "seed": seeds[p][i],
            "prompt": prompts[p],
            "media": media,
            **({"lyrics": lyrics[p]} if lyrics else {}),
        }
        for p in range(len(prompts))
        for i in range(per)
    ]


def _queue_common(body: QueueBody) -> dict:
    return {
        "workflow": body.workflow,
        "size": body.size,
        "node_map": body.node_map,
        "overrides": body.overrides,
        "sources": body.sources,
        "images_per_prompt": body.images_per_prompt,
        **({"character": body.character} if body.character else {}),
        **({"backdrop": body.backdrop} if body.backdrop else {}),
    }


def _queue_plan(body: QueueBody) -> dict:
    """What a queued render keeps of how it runs, so an interrupted one can resume."""
    return {
        **_queue_common(body),
        **({"snap": body.snap} if body.snap else {}),
        **({"sweep": body.sweep} if body.sweep else {}),
    }


def _queue_recipe(body: QueueBody) -> dict:
    """The project's recipe after a queued render: how "more like this" renders later."""
    return {
        **_queue_common(body),
        **({"palette": body.palette} if body.palette else {}),
        **({"snap": body.snap} if body.snap else {}),
        # What was said round every prompt, so a row rendered alone is asked for the same way.
        **({"prompt_prefix": body.prompt_prefix} if body.prompt_prefix else {}),
        **({"prompt_suffix": body.prompt_suffix} if body.prompt_suffix else {}),
    }


def _as_said(prompt: str, said: Mapping[str, object]) -> str:
    """A prompt with what its run says round it, as its images keep it: the character before, the
    palette after. ``said`` is a queue body or the recipe kept of one."""
    if said.get("prompt_prefix"):
        prompt = f"{said['prompt_prefix']}, {prompt}"
    if said.get("prompt_suffix"):
        prompt = f"{prompt}, {said['prompt_suffix']}"
    return prompt


def _as_sent(prompt: str, backdrop: object) -> str:
    """A prompt as ComfyUI is sent it: with the background asked for. An image keeps its prompt
    without those words, so it still reads as the prompt it was made from (``coverage``)."""
    return with_backdrop(prompt, cast("str | None", backdrop), prompts=model_prompts.render)


def _instruction_sent(body: EditBody) -> str:
    """An edit's words as the pipeline is sent them: the instruction, then the background."""
    return _as_sent(body.instruction.strip(), body.backdrop)


def _check_written(body: EditBody, workflow_path: Path) -> None:
    """A written prompt is of one picture, and goes where the pipeline's enhancer would put it."""
    if not body.written:
        return
    if len(set(body.images or ())) != 1 or body.variant or not prompt_enhancer(workflow_path):
        raise Invalid(
            "render.written_unfit",
            "a written prompt is for a change to one picture, through a pipeline with a"
            " prompt enhancer",
        )


def _check_edit_seeds(body: EditBody) -> None:
    """Each seed of an edit takes the next, so the last one must still fit a seed's range."""
    if body.seed is not None and body.seed + body.seeds > SEED_LIMIT:
        raise Invalid(
            "render.seed_too_high",
            "seed is too high for {count} {things}; the highest is {highest}",
            count=body.seeds,
            things="seeds",
            highest=SEED_LIMIT - body.seeds,
        )


def _check_size(size: str | None) -> None:
    """An edit's size is a WxH, or the first picture's own."""
    if size != SOURCE_SIZE:
        parse_size(size)


def _edit_size(size: str | None, first: Path, max_side: int | None = None) -> str | None:
    """The size an edit renders at: for ``"source"`` the first picture's own, as it is sent
    (its longest side ``max_side`` at most)."""
    if size != SOURCE_SIZE:
        return size
    width, height = sent_size(first, max_side)
    return f"{width}x{height}"


def _edit_seeds(body: EditBody) -> list[int]:
    """The seeds every picture of an edit is rendered with: from the first, each the next, or
    each a random one (``seed_strategy``). The random ones are drawn from the first, so the first
    alone gives them all back when the edit is resumed or asked again (``rest_of_edit``)."""
    base = body.seed if body.seed is not None else secrets.randbelow(SEED_LIMIT - body.seeds)
    if body.seed_strategy == "random":
        drawn = random.Random(base)
        return [base, *(drawn.randrange(SEED_LIMIT) for _ in range(body.seeds - 1))]
    return [base + k for k in range(body.seeds)]


def _edit_items(
    body: EditBody, pictures: list[tuple[str | None, dict[str, object], str | None]]
) -> list[dict[str, object]]:
    """One exact image per picture and seed, held under no prompt: each picture is
    ``(the name its edits get, its edit, the picture whose tags they carry)``, and ``body.label``
    names them all when given. The hold's ``tags`` are the edit's own words, and ``tags_from``
    the picture (a render, ``ref:<name>``, None) whose tags come first (``GenerateStage._hold``)."""
    seeds = _edit_seeds(body)
    items = [
        {
            "prompt_index": None,
            "image_index": at * body.seeds + k,
            "slot": at,
            "seed": seeds[k],
            "prompt": edit["instruction"],
            "sent": _instruction_sent(body),
            "hold": {
                "label": body.label or name,
                **({"tags": list(body.tags)} if body.tags else {}),
                "tags_from": tags_from,
                "edit": edit,
            },
        }
        for at, (name, edit, tags_from) in enumerate(pictures)
        for k in range(body.seeds)
    ]
    # Resumed after a restart, it leaves out what had ended (a skip of everything asks it whole).
    left = [item for item in items if item["image_index"] not in (body.skip or ())]
    return left or items


def _edits_asked(
    body: EditBody, items: list[dict[str, object]], pictures: list[str]
) -> list[dict[str, object]]:
    """The edit's items, each held with what it was asked with (``made_with.py``); ``pictures``
    are the ones edited, by an item's ``slot``."""
    asked = body.model_dump()

    def kept(item: dict[str, object]) -> dict[str, object]:
        hold = cast("dict[str, object]", item["hold"])
        edit = cast("dict[str, object]", hold["edit"])
        made = edited(asked, pictures[cast("int", item["slot"])], edit)
        return {**item, "hold": {**hold, "made_with": made}}

    return [kept(item) for item in items]


def _edit_overrides(body: EditBody, workflow_path: Path) -> dict | None:
    """The body's overrides, and the prompt enhancer bypassed with the instruction as its text
    when the edit asks to skip it, or with the prompt it wrote before (``written``)."""
    overrides = {node: dict(values) for node, values in (body.overrides or {}).items()}
    skips = body.skip_enhancer or body.written
    enhancer = prompt_enhancer(workflow_path) if skips else None
    if enhancer:
        sent = body.written.strip() if body.written else _instruction_sent(body)
        overrides.setdefault(enhancer["node"], {}).update(
            {enhancer["widget"]: enhancer["bypass"], enhancer["text"]: sent}
        )
    return overrides or None


def _merged(*all_overrides: Overrides | None) -> Overrides | None:
    """Overrides folded into one, node by node; None when there are none."""
    merged: Overrides = {}
    for overrides in all_overrides:
        for node, values in (overrides or {}).items():
            merged.setdefault(node, {}).update(values)
    return merged or None


def _job_row(index: int, prompt_index: int | None, item: dict, **extra) -> dict:
    """A job's row for an item, queued before it starts."""
    return {
        "index": index,
        "prompt_index": prompt_index,
        "image_index": item["image_index"],
        "status": "queued",
        "step": None,
        "steps": None,
        "node": None,
        "image_id": None,
        "error": None,
        "seed": item["seed"],
        "prompt": item["prompt"],
        **extra,
    }


def _items_recipe(plan: dict) -> dict:
    """The project's recipe after a render of items: how "more like this" renders later."""
    return {
        "workflow": plan["workflow"],
        "size": plan.get("size"),
        "node_map": plan.get("node_map"),
        "overrides": plan.get("overrides"),
        "sources": plan.get("sources"),
        # Said when there is none too: it is merged over the last recipe, whose colours may be
        # another pipeline's.
        "snap": plan.get("snap"),
        "backdrop": plan.get("backdrop"),
    }
