"""What make's routes do, for a caller that is not a request (the refine runner, a recipe step)
and for the routes themselves: render and wait, describe a picture, write and improve prompts,
write clip prompts from pictures.

The routes stay thin: they read the request and hand it here. Another area imports these, never
a route module (``tests/core/test_boundaries.py``).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Literal, TypedDict, cast

from pydantic import BaseModel, Field, model_validator

from prompt_forge import Variation
from sprite_workbench.web.errors import Gone, Invalid, Missing, error_of
from workbench_events import Described

from ... import model_prompts
from ...jobs.comfy_turn import DESCRIBE, in_turn, taken_off
from ...jobs.line import Filed
from ...services.comfy_service import ComfyService, StoppableClient
from ...services.describe_service import DescribeService, describe_pipeline
from ...services.gallery_service import GalleryService
from ...services.llm_service import LlmService
from ...services.picture_in import picture_to_describe
from ...services.progress import Job, ProgressBoard
from ...services.references import (
    is_ref,
    ref_name,
    resolve_reference,
    store_reference,
    stored_or_gone,
)
from ...services.settings_service import SettingsService
from ...studio import Studio
from ...web.leaving import Leaving, Left
from ...web.wire import Upload
from .motion_service import MAX_NOTE, MAX_STILL, write_motion
from .prompts_stage import PromptsStage
from .refine_service import improve

# -- render ---------------------------------------------------------------------------------


def render_host(
    studio: Studio,
    comfy: ComfyService,
    kind: str,
    body: Mapping[str, object],
    asked: str | None = None,
) -> Filed:
    """The saved ComfyUI host a render is put in line for, as the line files it (``{"host": id}``,
    empty for the one in use): the one ``asked``, else the one its pipeline runs on. A host that
    is not saved, or does not answer, is refused before anything is put in line."""
    host = comfy.host_for(None, asked=asked) if asked else studio.renders.host_of(kind, body)
    comfy.require_reachable(host)
    return {"host": host} if host else {}


def render_and_wait(
    studio: Studio,
    comfy: ComfyService,
    kind: str,
    body: dict[str, object],
    watch: str | None,
    label: str = "rendering",
    gave_up: Callable[[], bool] | None = None,
) -> dict[str, object]:
    """Put a render in the project's line and answer when it is over, with what it made.

    The render is the line's to run: a request that goes away (a dropped connection, a
    reload) leaves it running, and one asked for while another runs waits its turn instead
    of being refused. The id the page watches (``X-Progress-Id``) is the render's own. A
    ComfyUI that does not answer is refused at once, before anything is put in line.
    """
    filed = render_host(studio, comfy, kind, body)
    entry = studio.renders.submit(kind, body, label, entry_id=watch, filed=filed)
    return studio.renders.wait(str(entry["id"]), gave_up=gave_up)


# -- describe -------------------------------------------------------------------------------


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


class DescribeAnswer(TypedDict):
    """What a describe answers: the model's words as read off the picture
    (``describe_service.parse_characteristics``), the pipeline and the picture's stored copy."""

    raw: str
    instruction: str
    items: list[dict[str, str]]
    prose: bool
    workflow: str
    reference: str


def _described_picture(
    body: DescribeBody, studio: Studio, gallery: GalleryService
) -> tuple[bytes, str, str]:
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
        file = stored_or_gone(studio.folder, body.reference)
        return (
            file.read_bytes(),
            f"asset-workbench-describe{file.suffix.lower() or '.png'}",
            file.name,
        )
    picture = picture_to_describe(
        gallery,
        studio.generate.image,
        render_id=body.render_id,
        library_id=body.library_id,
        upload=body.upload,
        prefix="asset-workbench-describe",
    )
    return picture.data, picture.filename, picture.shown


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
) -> DescribeAnswer:
    """What ``POST /prompts/describe`` does. The run takes its turn on the render line as a
    ``describe`` job under the id ``watch``. ``leaving`` is the request's: when its page goes the
    job is taken off the line, or stopped, and keeps nothing; so it is when ``gave_up`` says so
    (a refine loop or a recipe run stopped). Taken off the line or stopped otherwise, it is
    refused (``line.taken_off``)."""
    data, filename, shown = _described_picture(body, studio, gallery)
    chosen, graph = describe_pipeline(comfy, settings, studio, body.workflow)
    comfy.require_reachable(chosen["host"])

    run = describe.turn(
        graph,
        data,
        filename,
        body.question,
        shape=body.shape,
        detail=body.detail,
        temperature=body.temperature,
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
    return cast("DescribeAnswer", {**result, "workflow": chosen["ref"], "reference": reference})


# -- write and improve prompts --------------------------------------------------------------


class GenerateBody(BaseModel):
    anchor: str | None = None
    idea: str | None = None
    count: int = 8
    target_model: str | None = None
    axes: list[str] = []
    rules: str | None = None
    # The prompts to keep (add, or refill the culled): the new ones go after them
    # and the writer is told not to repeat them. Absent, the batch is replaced.
    existing: list[dict[str, object]] | None = None
    # A one-off instruction for this call, e.g. what to change in one prompt.
    nudge: str | None = None
    # The saved library prompt the anchor came from: what is written is marked a variation of it.
    parent: str | None = Field(None, max_length=8)
    # For the music writer: what the anchor is (an idea, the person's own lyrics) or that every
    # song is instrumental.
    song: Literal["idea", "lyrics", "instrumental"] | None = None
    temperature: float = 0.9

    @model_validator(mode="after")
    def _needs_a_subject(self) -> GenerateBody:
        if not self.anchor and not self.idea:
            raise ValueError("give an anchor prompt or an idea")
        if self.count < 1:
            raise ValueError("count must be at least 1")
        return self


def _written_rows(
    done: list[Variation], writing: dict[str, object] | None
) -> list[dict[str, object]]:
    """The finished prompts, then the one still being written, so the page can show the rows
    filling in rather than all of them at the end."""
    items: list[dict[str, object]] = [
        {
            "index": v.index,
            "label": v.label,
            "prompt": v.prompt,
            **({"lyrics": v.lyrics} if v.lyrics is not None else {}),
            "axes": list(v.axes),
            "status": "done",
        }
        for v in done
    ]
    if writing is not None:
        items.append(
            {
                "index": len(done),
                "label": writing["label"],
                "prompt": writing["prompt"],
                **({"lyrics": writing["lyrics"]} if "lyrics" in writing else {}),
                "axes": [],
                "status": "writing",
            }
        )
    return items


def write_prompts(
    body: GenerateBody,
    stage: PromptsStage,
    llm: LlmService,
    board: ProgressBoard,
    watch: str | None,
    leaving: Leaving,
) -> dict[str, object]:
    """What ``POST /prompts/generate`` does, on a thread."""
    defaults = llm.defaults()
    completer = llm.completer(use="prompts.write")
    with board.job(watch, "writing prompts", total=body.count) as job:

        def on_partial(done: list[Variation], writing: dict[str, object] | None) -> None:
            job.set_items(_written_rows(done, writing))
            job.counts(len(done), body.count)

        with llm.explaining():
            return stage.generate(
                completer,
                anchor=body.anchor,
                idea=body.idea,
                count=body.count,
                target_model=body.target_model or defaults["target_model"],
                axes=body.axes,
                rules=body.rules,
                existing=body.existing,
                nudge=body.nudge,
                parent=body.parent,
                song=body.song,
                model=defaults["model"],
                base_url=defaults["base_url"],
                temperature=body.temperature,
                on_partial=on_partial,
                on_phase=job.phase,
                should_stop=lambda: job.should_stop() or leaving.left(),
                prompts=model_prompts.render,
            )


def improve_prompt(
    llm: LlmService,
    board: ProgressBoard,
    watch: str | None,
    *,
    target: str,
    prompt: str,
    seen: list[list[dict[str, str]]],
    keep: list[str],
    rules: str,
    reference: list[dict[str, str]] | None,
) -> dict[str, object]:
    """What ``POST /prompts/refine`` does: a better prompt from what the renders showed."""
    completer = llm.completer(use="prompts.improve")
    with board.job(watch, "improving the prompt", total=1) as job:
        job.phase("asking the writer")
        with llm.explaining():
            return improve(
                completer,
                target=target,
                prompt=prompt,
                seen=seen,
                keep=keep,
                rules=rules,
                reference=reference,
                prompts=model_prompts.render,
            )


# -- clip prompts from pictures -------------------------------------------------------------


class FromSourcesBody(BaseModel):
    # This project's renders, one clip prompt each, in this order. An id `ref:<name>` is a
    # picture kept in the project from disk or the library (POST /generate/sources/keep).
    render_ids: list[str] = Field(min_length=1, max_length=64)
    # {kept picture's id: the name it is shown by}, kept on the row's source.
    labels: dict[str, str] | None = None
    # What should happen in every clip; optional.
    note: str = Field("", max_length=MAX_NOTE)
    rules: str | None = None
    # The prompts to keep, as for /prompts/generate: the new ones go after them. Absent, the
    # batch is replaced.
    existing: list[dict[str, object]] | None = None
    # {render id: text}: what to write a picture's clip from instead of its own prompt, as the
    # person edited it. A blank one falls back to the picture's prompt.
    bases: dict[str, str] | None = None

    @model_validator(mode="after")
    def _bases_fit(self) -> FromSourcesBody:
        for render_id, text in (self.bases or {}).items():
            if render_id not in self.render_ids:
                raise ValueError("a base was given for a render that was not chosen")
            if len(text) > MAX_STILL:
                raise ValueError(f"a base prompt is longer than {MAX_STILL} characters")
        return self


# Asked of a picture that has no prompt of its own, so there is something to write the clip from.
DESCRIBE_FOR_CLIP = (
    "Describe this image so that someone could recreate it with an image generator: the subject, "
    "its features and pose, the art style, the palette and the lighting, in one paragraph."
)

# ``turn(run, name)``: a describe run in its turn on the render line, see ``jobs/comfy_turn.py``.
Turn = Callable[
    [Callable[[StoppableClient, Job], dict[str, object]], str, str],
    dict[str, list[dict[str, str]]] | None,
]
# ``show(at, **fields)``: updates the picture's row on the progress board.
Show = Callable[..., None]


def still_prompt(
    image: dict[str, str],
    describe: DescribeService,
    comfy: ComfyService,
    settings: SettingsService,
    studio: Studio,
    show: Show,
    at: int,
    turn: Turn,
) -> str:
    """What the picture shows, in words: its own prompt, else what the describe pipeline reads off
    it, in its turn on the render line (``turn(run, name, pipeline)``, see ``jobs/comfy_turn.py``).

    ``show(at, **fields)`` updates the picture's row on the progress board."""
    if (image.get("prompt") or "").strip():
        return image["prompt"]
    try:
        chosen, graph = describe_pipeline(comfy, settings, studio, None)
    except ValueError as e:
        raise Invalid(
            "clip.undescribable",
            "a picture you chose has no prompt, and it cannot be described: {reason}",
            reason=str(e),
        ) from None
    show(at, label="describing the picture")
    file = Path(image["file"])
    result = turn(
        lambda client, _job: describe.describe(
            client,
            graph,
            file.read_bytes(),
            f"asset-workbench-describe{file.suffix.lower() or '.png'}",
            DESCRIBE_FOR_CLIP,
            shape="free",
            temperature=0.2,
        ),
        file.name,
        str(chosen["ref"]),
    )
    if result is None:
        raise taken_off()
    text = " ".join(item["text"] for item in result["items"]).strip()
    if not text:
        raise Invalid(
            "clip.described_nothing",
            "{name} described a picture you chose with nothing; try again",
            name=chosen["name"],
        )
    return text


def _chosen_picture(studio: Studio, render_id: str) -> dict[str, str]:
    """A picture chosen for a clip: a held render, or a reference stored in the project."""
    if is_ref(render_id):
        try:
            file = resolve_reference(studio.folder, ref_name(render_id))
        except KeyError:
            raise Gone(
                "clip.picture_not_stored",
                "a picture you chose is no longer stored in the project",
            ) from None
        return {"id": render_id, "prompt": "", "file": str(file)}
    try:
        return studio.generate.picture(render_id, "a clip starts from a picture")
    except KeyError:
        raise Missing("clip.render_gone", "a render you chose is no longer held") from None


def _clip_row(
    image: dict[str, str],
    still: str,
    made: dict[str, str],
    labels: dict[str, str],
    names: dict[str, str],
) -> dict[str, object]:
    """The clip's row, keeping its picture as the ``source``. It is named after the prompt that
    made the picture, when that is still in the batch; an edited base does not change which
    picture it is."""
    own = image.get("prompt") or ""
    label = f"{labels[own]} · clip" if own in labels else made["label"]
    source = {"render_id": image["id"], "prompt": still}
    if names.get(image["id"]):
        source["label"] = names[image["id"]]
    return {"label": label, "prompt": made["prompt"], "axes": [], "source": source}


class _ClipRows:
    """The progress board's rows while clip prompts are written: one per picture as it is
    reached, the way /prompts/generate fills its rows in."""

    def __init__(self, job: Job) -> None:
        self.job = job
        self.items: list[dict[str, object]] = []

    def show(self, at: int, **fields: object) -> None:
        if at == len(self.items):
            self.items.append(
                {"index": at, "label": "", "prompt": "", "axes": [], "status": "writing"}
            )
        self.items[at].update(fields)
        self.job.set_items(self.items)


def write_clip_prompts(
    body: FromSourcesBody,
    studio: Studio,
    llm: LlmService,
    comfy: ComfyService,
    settings: SettingsService,
    describe: DescribeService,
    board: ProgressBoard,
    watch: str | None,
) -> dict[str, object]:
    """What ``POST /prompts/from-sources`` does: clip prompts for a picture-to-video pipeline, one
    per chosen render, each written from the prompt that made its picture (or the base the person
    edited it into) and keeping that render as the row's ``source``."""
    # Every picture is checked before the writer is asked anything, so a clip in the list
    # costs nothing.
    images = [_chosen_picture(studio, render_id) for render_id in body.render_ids]
    labels = {p["prompt"]: p["label"] for p in studio.prompts.prompts}
    completer = llm.completer(use="prompts.from_sources")
    with board.job(watch, "writing clip prompts", total=len(images)) as job:
        rows = _ClipRows(job)
        written: list[dict[str, object]] = []
        incomplete = None

        def turn(
            run: Callable[[StoppableClient, Job], dict[str, object]], name: str, pipeline: str
        ) -> dict[str, list[dict[str, str]]] | None:
            return in_turn(
                studio,
                comfy,
                board,
                run,
                kind=DESCRIBE,
                label=f"describe · {name}"[:80],
                body={"picture": name, "workflow": pipeline},
                entry_id=watch,
                job=job,
            )

        try:
            for at, image in enumerate(images):
                if job.should_stop():
                    break
                rows.show(at, label=f"picture {at + 1}", status="writing")
                base = ((body.bases or {}).get(image["id"]) or "").strip()
                still = base or still_prompt(
                    image, describe, comfy, settings, studio, rows.show, at, turn
                )
                rows.show(at, label=f"picture {at + 1}", prompt=still)
                with llm.explaining():
                    made = write_motion(
                        completer,
                        still_prompt=still,
                        note=body.note,
                        rules=body.rules or "",
                        prompts=model_prompts.render,
                    )
                row = _clip_row(image, still, made, labels, body.labels or {})
                written.append(row)
                rows.show(at, status="done", label=row["label"], prompt=row["prompt"])
                job.counts(at + 1, len(images))
        except Exception as e:
            # As /prompts/generate does: what was written is kept and the failure is said, unless
            # nothing was, when the failure is the answer.
            if not written:
                raise
            incomplete = {"reason": "error", "error": error_of(e, "write.failed")}
    if incomplete is None and len(written) < len(images):
        incomplete = {"reason": "stopped", "error": None}
    result = studio.prompts.add_written(written, body.existing)
    if incomplete:
        result["incomplete"] = incomplete
    return result
