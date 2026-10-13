"""The prompts stage: write a batch of variation prompts, edit it, save it."""

from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, model_validator

from ...services.llm_service import LlmService
from ...services.progress import ProgressBoard
from ...services.refine_service import improve
from ...studio import Studio
from ..deps import get_llm, get_progress_board, get_studio, progress_id
from ..wire import json_attachment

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
    temperature: float = 0.9

    @model_validator(mode="after")
    def _needs_a_subject(self) -> "GenerateBody":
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
def prompts(
    studio: Studio = Depends(get_studio), llm: LlmService = Depends(get_llm)
) -> dict:
    return {**studio.prompts.payload(), "defaults": llm.defaults()}


@router.post("/prompts/generate")
def generate(
    body: GenerateBody,
    studio: Studio = Depends(get_studio),
    llm: LlmService = Depends(get_llm),
    board: ProgressBoard = Depends(get_progress_board),
    watch: str | None = Depends(progress_id),
) -> dict:
    defaults = llm.defaults()
    completer = llm.completer()
    job = board.job(watch, "writing prompts", total=body.count)

    def on_partial(done, writing) -> None:
        # The finished prompts, then the one still being written, so the page can
        # show the rows filling in rather than all of them at the end.
        items = [
            {"index": v.index, "label": v.label, "prompt": v.prompt,
             "axes": list(v.axes), "status": "done"}
            for v in done
        ]
        if writing is not None:
            items.append({"index": len(done), "label": writing["label"],
                          "prompt": writing["prompt"], "axes": [], "status": "writing"})
        job.set_items(items)
        job.counts(len(done), body.count)

    try:
        with llm.explaining():
            return studio.prompts.generate(
                completer,
                anchor=body.anchor,
                idea=body.idea,
                count=body.count,
                target_model=body.target_model or defaults["target_model"],
                axes=body.axes,
                rules=body.rules,
                existing=body.existing,
                nudge=body.nudge,
                model=defaults["model"],
                base_url=defaults["base_url"],
                temperature=body.temperature,
                on_partial=on_partial,
                on_phase=job.phase,
                should_stop=job.should_stop,
            )
    finally:
        job.done()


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
    completer = llm.completer()
    job = board.job(watch, "improving the prompt", total=1)
    job.phase("asking the writer")
    try:
        with llm.explaining():
            return improve(
                completer, target=body.target, prompt=body.prompt,
                seen=[[line.model_dump() for line in group] for group in body.seen],
                keep=body.keep, rules=body.rules,
                reference=None if body.reference is None else [line.model_dump() for line in body.reference],
            )
    finally:
        job.done()


@router.post("/prompts/edit")
def edit(body: EditBody, studio: Studio = Depends(get_studio)) -> dict:
    if "image" in body.model_fields_set:
        return studio.prompts.set_prompts(body.prompts, image=body.image)
    return studio.prompts.set_prompts(body.prompts)


@router.get("/prompts/export")
def export(studio: Studio = Depends(get_studio)):
    """The batch as a prompts.json to download, for forge-prompts and comfy-batch."""
    try:
        manifest = studio.prompts.manifest()
    except ValueError as e:
        raise HTTPException(400, str(e)) from None
    return json_attachment(json.dumps(manifest, indent=2), "prompts.json")


@router.post("/prompts/save")
def save(studio: Studio = Depends(get_studio)) -> dict:
    output = studio.prompts.save()
    # The first prompt rides along so the activity rail can show what was written.
    studio.events.record(
        "prompts",
        count=studio.prompts.count,
        target=studio.prompts.request.get("target_model"),
        snippet=studio.prompts.prompts[0]["prompt"][:160],
    )
    return {"output": str(output), "count": studio.prompts.count}
