"""The model prompts: `GET /model-prompts` answers each prompt's words, its text as the user
edited it, its default and its variables; `POST /model-prompts` changes some (settings › model
prompts). The page also builds some of what a model reads itself (a side's view, a move, an edit
preset, the board's describe question) and reads those words from here as it starts, rather than
holding them in its code, so an edit reaches what the page builds too. These routes are the only
way to change a prompt: the settings form does not take ``model_prompts``."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict

from ....services.prompt_service import PromptService
from ....web.deps import get_prompts

router = APIRouter()


class ModelPromptsBody(BaseModel):
    """The texts to set, ``{id or id@variant: text}``, or ``null`` to go back to the default; a
    prompt left out keeps its text."""

    model_config = ConfigDict(extra="forbid")

    # Each text is checked by the service, so a wrong one is refused with its prompt's id.
    changes: dict[str, object]


@router.get("/model-prompts")
def model_prompts(prompts: PromptService = Depends(get_prompts)) -> dict:
    return prompts.answer()


@router.post("/model-prompts")
def change(body: ModelPromptsBody, prompts: PromptService = Depends(get_prompts)) -> dict:
    return prompts.change(body.changes)
