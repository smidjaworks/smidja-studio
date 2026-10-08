"""The prompt library: prompts saved from one project, ready to insert into another."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from ...services.prompt_library import PromptLibrary
from ...services.registry import Registry
from ...studio import Studio
from ..deps import get_prompt_library, get_registry, get_studio
from ..wire import IdBody

router = APIRouter()


class SaveBody(BaseModel):
    prompts: list[dict]


@router.get("/prompt-library.json")
def entries(library: PromptLibrary = Depends(get_prompt_library)) -> dict:
    return {"entries": library.entries()}


@router.post("/prompt-library/add")
def add(
    body: SaveBody,
    studio: Studio = Depends(get_studio),
    registry: Registry = Depends(get_registry),
    library: PromptLibrary = Depends(get_prompt_library),
) -> dict:
    # The same label the image library files a project's renders under.
    _, label = registry.project_identity(studio.folder.name)
    return library.add(body.prompts, project=label)


@router.post("/prompt-library/remove")
def remove(body: IdBody, library: PromptLibrary = Depends(get_prompt_library)) -> dict:
    library.remove(body.id)
    return {"ok": True}
