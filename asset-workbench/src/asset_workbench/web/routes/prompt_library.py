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
    # Each {prompt, label, tags}; tags are optional.
    prompts: list[dict]


class StyleBody(BaseModel):
    name: str
    line: str


class TagBody(BaseModel):
    id: str
    add_tags: list[str] | None = None
    remove_tags: list[str] | None = None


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


@router.post("/prompt-library/tag")
def tag(body: TagBody, library: PromptLibrary = Depends(get_prompt_library)) -> dict:
    return library.tag(body.id, add=body.add_tags, remove=body.remove_tags)


@router.get("/prompt-styles.json")
def styles(library: PromptLibrary = Depends(get_prompt_library)) -> dict:
    return {"styles": library.styles()}


@router.post("/prompt-styles/save")
def save_style(
    body: StyleBody,
    studio: Studio = Depends(get_studio),
    registry: Registry = Depends(get_registry),
    library: PromptLibrary = Depends(get_prompt_library),
) -> dict:
    _, label = registry.project_identity(studio.folder.name)
    return library.save_style(body.name, body.line, project=label)


@router.post("/prompt-styles/remove")
def remove_style(body: IdBody, library: PromptLibrary = Depends(get_prompt_library)) -> dict:
    library.remove_style(body.id)
    return {"ok": True}


@router.post("/prompt-library/remove")
def remove(body: IdBody, library: PromptLibrary = Depends(get_prompt_library)) -> dict:
    library.remove(body.id)
    return {"ok": True}
