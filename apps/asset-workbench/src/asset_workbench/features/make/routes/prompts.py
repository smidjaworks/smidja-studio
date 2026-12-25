"""The prompts stage: write a batch of variation prompts, edit it, save it."""

from __future__ import annotations

import json
from typing import Annotated

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from workbench_events import Prompts

from .... import model_prompts
from ....services.comfy_service import ComfyService
from ....services.describe_service import DescribeService
from ....services.llm_service import LlmService
from ....services.progress import ProgressBoard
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
from ..flows import (
    FromSourcesBody,
    GenerateBody,
    improve_prompt,
    write_clip_prompts,
    write_prompts,
)
from ..motion_service import MAX_KEEP, MAX_KEEPS, MAX_NOTE, MAX_STILL, write_motion
from ..variant_service import MAX_PROMPT, write_variant

router = APIRouter()


class EditBody(BaseModel):
    prompts: list[dict]
    # The picture the batch was made from. Absent leaves it as it is; null clears it.
    image: dict | None = None
    # The generate tab the list was edited in; the active one when left out. A page that leaves a
    # tab sends its last edits after the server has moved to the next one.
    tab: str | None = None


@router.get("/prompts.json")
def prompts(
    tab: str | None = None,
    studio: Studio = Depends(get_studio),
    llm: LlmService = Depends(get_llm),
) -> dict[str, object]:
    """The prompts of ``tab``, or of the active one when none is named."""
    with studio.tabs.using(tab):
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
        return write_prompts(body, stage, llm, board, watch, leaving)

    return await working_until_left(request, run)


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
    return write_clip_prompts(body, studio, llm, comfy, settings, describe, board, watch)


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
    with studio.tabs.using(body.tab):
        stage = studio.prompts
    if "image" in body.model_fields_set:
        answer = stage.set_prompts(body.prompts, image=body.image)
    else:
        answer = stage.set_prompts(body.prompts)
    stage.keep()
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
