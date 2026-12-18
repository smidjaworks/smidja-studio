"""The prompts stage: write a batch of variation prompts, edit it, save it."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field, model_validator

from prompt_forge import Variation
from sprite_workbench.web.errors import Gone, Invalid, Missing, error_of
from workbench_events import Prompts

from .... import model_prompts
from ....jobs.comfy_turn import DESCRIBE, in_turn, taken_off
from ....services.comfy_service import ComfyService, StoppableClient
from ....services.describe_service import DescribeService, describe_pipeline
from ....services.llm_service import LlmService
from ....services.progress import Job, ProgressBoard
from ....services.references import is_ref, ref_name, resolve_reference
from ....services.settings_service import SettingsService
from ....studio import Studio
from ....web.deps import (
    get_comfy,
    get_describe,
    get_llm,
    get_progress_board,
    get_settings,
    get_studio,
    progress_id,
)
from ....web.leaving import Leaving, working_until_left
from ....web.wire import json_attachment
from .. import prompt_chat
from ..motion_service import MAX_KEEP, MAX_KEEPS, MAX_NOTE, MAX_STILL, write_motion
from ..prompts_stage import PromptsStage
from ..refine_service import improve
from ..variant_service import MAX_PROMPT, write_variant

router = APIRouter()


class GenerateBody(BaseModel):
    anchor: str | None = None
    idea: str | None = None
    count: int = 8
    target_model: str | None = None
    axes: list[str] = []
    rules: str | None = None
    # The prompts to keep (add, or refill the culled): the new ones go after them
    # and the writer is told not to repeat them. Absent, the batch is replaced.
    existing: list[dict] | None = None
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


class EditBody(BaseModel):
    prompts: list[dict]
    # The picture the batch was made from. Absent leaves it as it is; null clears it.
    image: dict | None = None


@router.get("/prompts.json")
def prompts(studio: Studio = Depends(get_studio), llm: LlmService = Depends(get_llm)) -> dict:
    return {**studio.prompts.payload(), "defaults": llm.defaults()}


@router.post("/prompts/generate")
async def generate(
    body: GenerateBody,
    request: Request,
    studio: Studio = Depends(get_studio),
    llm: LlmService = Depends(get_llm),
    board: ProgressBoard = Depends(get_progress_board),
    watch: str | None = Depends(progress_id),
) -> dict:
    """The writer's batch, held in the tab's list. A page that leaves stops the writer as a stop
    does: the model is asked for nothing more, and what it had written stays in the list."""
    # The tab's prompts are read here, before the thread: the writer writes into the tab that
    # was active when it was asked.
    stage = studio.prompts

    def run(leaving: Leaving) -> dict:
        return _write_prompts(body, stage, llm, board, watch, leaving)

    return await working_until_left(request, run)


def _write_prompts(
    body: GenerateBody,
    stage: PromptsStage,
    llm: LlmService,
    board: ProgressBoard,
    watch: str | None,
    leaving: Leaving,
) -> dict:
    """What ``POST /prompts/generate`` does, on a thread."""
    defaults = llm.defaults()
    completer = llm.completer(use="prompts.write")
    with board.job(watch, "writing prompts", total=body.count) as job:

        def on_partial(done: list[Variation], writing: dict[str, object] | None) -> None:
            # The finished prompts, then the one still being written, so the page can
            # show the rows filling in rather than all of them at the end.
            items = [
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
            job.set_items(items)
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


class Line(BaseModel):
    """One ``label: text`` line a vision model produced."""

    label: str
    text: str


class RefineBody(BaseModel):
    target: str = ""
    prompt: str
    # One list of lines per described render, and the same for a picture to match. Sizes are
    # checked by the service, which names what was too big.
    seen: list[list[Line]]
    reference: list[Line] | None = None
    keep: list[str] = []
    rules: str = ""


@router.post("/prompts/refine")
def refine(
    body: RefineBody,
    llm: LlmService = Depends(get_llm),
    board: ProgressBoard = Depends(get_progress_board),
    watch: str | None = Depends(progress_id),
) -> dict:
    """The improve step of the refine loop: a better prompt from what the renders showed."""
    return improve_prompt(
        llm,
        board,
        watch,
        target=body.target,
        prompt=body.prompt,
        seen=[[line.model_dump() for line in group] for group in body.seen],
        keep=body.keep,
        rules=body.rules,
        reference=None
        if body.reference is None
        else [line.model_dump() for line in body.reference],
    )


class ChatTurn(BaseModel):
    """One earlier change of a chat-edit thread: what was asked and the prompt it gave."""

    ask: str
    prompt: str


class ChatEditBody(BaseModel):
    prompt: str
    ask: str
    # The thread so far, oldest first; the answer builds on the last one's prompt.
    turns: list[ChatTurn] = []
    target_model: str | None = None
    rules: str = ""


@router.post("/prompts/chat-edit")
def chat_edit(
    body: ChatEditBody,
    llm: LlmService = Depends(get_llm),
    board: ProgressBoard = Depends(get_progress_board),
    watch: str | None = Depends(progress_id),
) -> dict:
    """One prompt with only the change asked for made; the page keeps the thread and sends it each time."""
    completer = llm.completer(use="prompts.chat")
    with board.job(watch, "editing the prompt", total=1) as job:
        job.phase("asking the writer")
        with llm.explaining():
            return prompt_chat.edit(
                completer,
                prompt=body.prompt,
                ask=body.ask,
                turns=[t.model_dump() for t in body.turns],
                target=body.target_model or llm.defaults()["target_model"],
                rules=body.rules,
                prompts=model_prompts.render,
            )


def improve_prompt(
    llm: LlmService,
    board: ProgressBoard,
    watch: str | None,
    *,
    target: str,
    prompt: str,
    seen: list[list[dict]],
    keep: list[str],
    rules: str,
    reference: list[dict] | None,
) -> dict:
    """What ``POST /prompts/refine`` does, for a caller that is not a request (the refine runner)."""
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
    existing: list[dict] | None = None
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


def _still_prompt(
    image: dict,
    describe: DescribeService,
    comfy: ComfyService,
    settings: SettingsService,
    studio: Studio,
    show,
    at: int,
    turn: Callable[[Callable[[StoppableClient, Job], dict], str], dict | None],
) -> str:
    """What the picture shows, in words: its own prompt, else what the describe pipeline reads off
    it, in its turn on the render line (``turn(run, name)``, see ``jobs/comfy_turn.py``).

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


@router.post("/prompts/from-sources")
def from_sources(
    body: FromSourcesBody,
    studio: Studio = Depends(get_studio),
    llm: LlmService = Depends(get_llm),
    comfy: ComfyService = Depends(get_comfy),
    settings: SettingsService = Depends(get_settings),
    describe: DescribeService = Depends(get_describe),
    board: ProgressBoard = Depends(get_progress_board),
    watch: str | None = Depends(progress_id),
) -> dict:
    """Clip prompts for a picture-to-video pipeline, one per chosen render, each written from
    the prompt that made its picture (or the base the person edited it into) and keeping that
    render as the row's ``source``."""
    # Every picture is checked before the writer is asked anything, so a clip in the list
    # costs nothing.
    images = [_chosen_picture(studio, render_id) for render_id in body.render_ids]
    labels = {p["prompt"]: p["label"] for p in studio.prompts.prompts}
    completer = llm.completer(use="prompts.from_sources")
    with board.job(watch, "writing clip prompts", total=len(images)) as job:
        # One item per picture as it is reached, the way /prompts/generate fills its rows in.
        items: list[dict[str, object]] = []

        def show(at: int, **fields: object) -> None:
            if at == len(items):
                items.append(
                    {"index": at, "label": "", "prompt": "", "axes": [], "status": "writing"}
                )
            items[at].update(fields)
            job.set_items(items)

        written: list[dict[str, object]] = []
        incomplete = None

        def turn(
            run: Callable[[StoppableClient, Job], dict[str, object]], name: str
        ) -> dict[str, object] | None:
            return in_turn(
                studio,
                comfy,
                board,
                run,
                kind=DESCRIBE,
                label=f"describe · {name}"[:80],
                body={"picture": name},
                entry_id=watch,
                job=job,
            )

        try:
            for at, image in enumerate(images):
                if job.should_stop():
                    break
                show(at, label=f"picture {at + 1}", status="writing")
                base = ((body.bases or {}).get(image["id"]) or "").strip()
                still = base or _still_prompt(
                    image, describe, comfy, settings, studio, show, at, turn
                )
                show(at, label=f"picture {at + 1}", prompt=still)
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
                show(at, status="done", label=row["label"], prompt=row["prompt"])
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


def _chosen_picture(studio: Studio, render_id: str) -> dict:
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


def _clip_row(image: dict, still: str, made: dict, labels: dict, names: dict) -> dict:
    """The clip's row, keeping its picture as the ``source``. It is named after the prompt that
    made the picture, when that is still in the batch; an edited base does not change which
    picture it is."""
    own = image.get("prompt") or ""
    label = f"{labels[own]} · clip" if own in labels else made["label"]
    source = {"render_id": image["id"], "prompt": still}
    if names.get(image["id"]):
        source["label"] = names[image["id"]]
    return {"label": label, "prompt": made["prompt"], "axes": [], "source": source}


class MotionBody(BaseModel):
    # What the picture shows, which the clip starts from.
    still: str = Field(min_length=1, max_length=MAX_STILL)
    # What should happen in the clip.
    note: str = Field("", max_length=MAX_NOTE)
    rules: str | None = None
    # What the clip must keep, one phrase each (make moves' ticks): said inside the prompt.
    keeps: list[Annotated[str, Field(max_length=MAX_KEEP)]] = Field(
        default_factory=list, max_length=MAX_KEEPS
    )


@router.post("/prompts/motion")
def motion(body: MotionBody, llm: LlmService = Depends(get_llm)) -> dict:
    """One clip prompt for a picture, from what it shows and what should move, without adding
    it to the batch (catalog › make the missing directions drafts each direction's clip)."""
    with llm.explaining():
        return write_motion(
            llm.completer(use="prompts.motion"),
            still_prompt=body.still,
            note=body.note,
            rules=body.rules or "",
            keeps=body.keeps,
            prompts=model_prompts.render,
        )


class VariantBody(BaseModel):
    # The prompt that made the picture, as it stands in the dialog.
    prompt: str = Field(min_length=1, max_length=MAX_PROMPT)


@router.post("/prompts/variant")
def variant(body: VariantBody, llm: LlmService = Depends(get_llm)) -> dict:
    """One variant's prompt drafted from the prompt that made a picture, without adding it to
    the batch (assets › a variant… › draft with the writer)."""
    with llm.explaining():
        return dict(
            write_variant(
                llm.completer(use="prompts.variant"),
                original=body.prompt,
                prompts=model_prompts.render,
            )
        )


@router.post("/prompts/edit")
def edit(body: EditBody, studio: Studio = Depends(get_studio)) -> dict:
    """The page's list as edited, kept at once in the tab's prompts.json (saved as you edit)."""
    if "image" in body.model_fields_set:
        answer = studio.prompts.set_prompts(body.prompts, image=body.image)
    else:
        answer = studio.prompts.set_prompts(body.prompts)
    studio.prompts.keep()
    return answer


@router.get("/prompts/export")
def export(studio: Studio = Depends(get_studio)):
    """The batch as a prompts.json to download, for forge-prompts and comfy-batch."""
    manifest = studio.prompts.manifest()
    return json_attachment(json.dumps(manifest, indent=2), "prompts.json")


@router.post("/prompts/save")
def save(studio: Studio = Depends(get_studio)) -> dict:
    output = studio.prompts.save()
    # The first prompt rides along so the activity rail can show what was written.
    studio.events.record(
        Prompts(
            count=studio.prompts.count,
            target=studio.prompts.request.get("target_model"),
            snippet=studio.prompts.prompts[0]["prompt"][:160],
        )
    )
    return {"output": str(output), "count": studio.prompts.count}
