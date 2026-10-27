"""The generate place's tabs: list, open, switch, close, reopen, and prompts copied to one.

A tab is a run setup with its own pipeline, prompts and recipe (``tabs.py``). The routes of
the pipeline, prompts and render steps act on the active one.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from ...services.comfy_service import ComfyService
from ...studio import Studio
from ..deps import get_comfy, get_studio

router = APIRouter()

# A render of a tab still to finish: closing the tab would leave it rendering for nothing shown.
LIVE = ("waiting", "running", "interrupted")


class NewTabBody(BaseModel):
    # "this" duplicates the active tab (pipeline, prompts, recipe, knobs); "blank" starts empty.
    start: str = Field("blank", pattern="^(blank|this)$")
    # A blank tab's pipeline and prompts, when it starts on some.
    pipeline: str | None = None
    prompts: list[dict] | None = Field(None, max_length=200)


class ActiveBody(BaseModel):
    id: str


class CopyPromptsBody(BaseModel):
    prompts: list[dict] = Field(min_length=1, max_length=200)


@router.get("/generate/tabs")
def list_tabs(studio: Studio = Depends(get_studio)) -> dict:
    return studio.tabs.payload()


@router.post("/generate/tabs")
def new_tab(
    body: NewTabBody, studio: Studio = Depends(get_studio), comfy: ComfyService = Depends(get_comfy)
) -> dict:
    if body.pipeline is not None:
        comfy.resolve_workflow(body.pipeline, studio.folder)  # refuse a ref that is not there
    if body.start == "this":
        return studio.tabs.create(copy_of=studio.tabs.active_id)
    return studio.tabs.create(pipeline=body.pipeline, prompts=body.prompts)


@router.put("/generate/tabs/active")
def activate_tab(body: ActiveBody, studio: Studio = Depends(get_studio)) -> dict:
    return studio.tabs.activate(body.id)


@router.delete("/generate/tabs/{tab_id}")
def close_tab(tab_id: str, studio: Studio = Depends(get_studio)) -> dict:
    busy = any(
        e.get("tab", "1") == tab_id and e["state"] in LIVE
        for e in studio.renders.state()["entries"]
    )
    return studio.tabs.close(tab_id, busy=busy)


@router.post("/generate/tabs/{tab_id}/reopen")
def reopen_tab(tab_id: str, studio: Studio = Depends(get_studio)) -> dict:
    return studio.tabs.reopen(tab_id)


@router.post("/generate/tabs/{tab_id}/prompts")
def copy_prompts(tab_id: str, body: CopyPromptsBody, studio: Studio = Depends(get_studio)) -> dict:
    """Put copies of the prompts after another tab's own; the active tab is left as it is."""
    return studio.tabs.add_prompts(tab_id, body.prompts)
