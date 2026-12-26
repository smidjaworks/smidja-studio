"""What a pipeline's prompt enhancer writes from a change, read before it renders (the ask bar's
*write it with my change*). It takes its turn on the render line, as a describe does."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from .... import model_prompts
from ....jobs.comfy_turn import DESCRIBE, in_turn, taken_off
from ....services.comfy_service import ComfyService
from ....services.progress import ProgressBoard
from ....studio import Studio
from ....web.deps import get_comfy, get_progress_board, get_studio, progress_id
from ....web.leaving import Leaving, Left, working_until_left
from ..backdrop import Backdrop, with_backdrop
from ..written_prompt import writing

router = APIRouter()


class WrittenBody(BaseModel):
    """What the edit would be asked with (``EditBody``'s, for one picture)."""

    workflow: str
    # A held render, or a kept ``ref:`` picture.
    image: str = Field(min_length=1, max_length=200)
    instruction: str = Field(min_length=1, max_length=4000)
    slots: dict[str, Annotated[str, Field(min_length=1, max_length=200)]] | None = Field(
        None, max_length=16
    )
    max_side: int | None = Field(None, ge=64, le=8192)
    # The background the edit asks for: the enhancer is told it with the instruction.
    backdrop: Backdrop = None


@router.post("/generate/written-prompt")
async def written_prompt(
    body: WrittenBody,
    request: Request,
    studio: Studio = Depends(get_studio),
    comfy: ComfyService = Depends(get_comfy),
    board: ProgressBoard = Depends(get_progress_board),
    watch: str | None = Depends(progress_id),
) -> dict[str, str]:
    """The whole prompt the pipeline's enhancer writes from a change to one picture; nothing is
    rendered or kept. A page that leaves takes it off the line, or stops it."""

    def run(leaving: Leaving) -> dict[str, str]:
        name = body.workflow.partition(":")[2] or body.workflow
        work = writing(
            studio.generate,
            comfy.resolve_workflow(body.workflow, studio.folder),
            name,
            image=body.image,
            instruction=with_backdrop(
                body.instruction.strip(), body.backdrop, prompts=model_prompts.render
            ),
            slots=body.slots,
            max_side=body.max_side,
        )
        comfy.require_reachable(comfy.host_for(body.workflow, studio.folder))
        answer = in_turn(
            studio,
            comfy,
            board,
            work,
            kind=DESCRIBE,
            label=f"write a prompt · {body.instruction.strip()}"[:80],
            body={"picture": body.image, "workflow": body.workflow},
            entry_id=watch,
            gave_up=leaving.left,
        )
        if leaving.left():
            raise Left()
        if answer is None:
            raise taken_off()
        return {"written": str(answer["written"])}

    return await working_until_left(request, run)
