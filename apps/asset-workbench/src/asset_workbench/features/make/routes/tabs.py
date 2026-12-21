"""The generate place's tabs: list, open, switch, rename, close, reopen, and prompts copied to one.

A tab is a run setup with its own pipeline, prompts and recipe (``tabs.py``). The routes of
the pipeline, prompts and render steps act on the active one.
"""

from __future__ import annotations

from typing import TypedDict

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from ....services.comfy_service import ComfyService
from ....services.gallery_service import GalleryService
from ....studio import Studio
from ....web.deps import get_comfy, get_gallery, get_studio
from ..more_like import recipe_like
from ..render_asks import asset_named, held_render, made_with_answer
from ..render_queue import CALLED

router = APIRouter()

# A render of a tab still to finish: closing the tab would leave it rendering for nothing shown.
LIVE = ("waiting", "running", "interrupted")


class NewTabBody(BaseModel):
    # "this" duplicates the active tab (pipeline, prompts, recipe, knobs); "blank" starts empty.
    start: str = Field("blank", pattern="^(blank|this)$")
    # A blank tab's pipeline and prompts, when it starts on some.
    pipeline: str | None = None
    prompts: list[dict] | None = Field(None, max_length=200)
    # Its name; else `tab <id>`, or `<name> copy` for a duplicate.
    name: str | None = Field(None, max_length=40)


class ActiveBody(BaseModel):
    id: str


class NameBody(BaseModel):
    name: str = Field(min_length=1, max_length=40)


class CopyPromptsBody(BaseModel):
    prompts: list[dict] = Field(min_length=1, max_length=200)


class SettingsLikeBody(BaseModel):
    # Exactly one: a held render of the open project, or a library entry.
    render: str | None = None
    library: str | None = None


class SettingsTaken(TypedDict):
    # Whether the asset's settings were recorded, so the tab took them; and its size.
    taken: bool
    size: str | None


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
        return studio.tabs.create(copy_of=studio.tabs.active_id, name=body.name)
    return studio.tabs.create(pipeline=body.pipeline, prompts=body.prompts, name=body.name)


@router.put("/generate/tabs/active")
def activate_tab(body: ActiveBody, studio: Studio = Depends(get_studio)) -> dict:
    return studio.tabs.activate(body.id)


@router.put("/generate/tabs/{tab_id}/name")
def rename_tab(tab_id: str, body: NameBody, studio: Studio = Depends(get_studio)) -> dict:
    return studio.tabs.rename(tab_id, body.name)


@router.delete("/generate/tabs/{tab_id}")
def close_tab(tab_id: str, studio: Studio = Depends(get_studio)) -> dict:
    # A describe or a split on the line is no render of the tab's.
    busy = any(
        e.get("tab", "1") == tab_id and e["state"] in LIVE and e["kind"] not in CALLED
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


@router.post("/generate/tabs/{tab_id}/settings", response_model=None)
def take_settings(
    tab_id: str,
    body: SettingsLikeBody,
    studio: Studio = Depends(get_studio),
    gallery: GalleryService = Depends(get_gallery),
) -> SettingsTaken:
    """The tab renders from now on as the asset did (``more_like.py``): its next render starts on
    the asset's size, knobs and pictures. One whose settings were not recorded changes nothing."""
    tab = studio.tabs.tab(tab_id)
    entry = asset_named(body.render, body.library, studio, gallery)
    answer = made_with_answer(entry, studio, held_render(entry, body.render, studio))
    before = tab.recipe_file.read()
    recipe = recipe_like(answer, tab.pipeline, before) if tab.pipeline else None
    if recipe is None:
        return {"taken": False, "size": None}
    tab.recipe_file.write(recipe)
    size = recipe["size"]
    return {"taken": True, "size": size if isinstance(size, str) else None}
