"""The prompt library: prompts saved from one project, ready to insert into another."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel

from ...services.prompt_library import PromptLibrary
from ...services.registry import Registry
from ...studio import Studio
from ..deps import get_prompt_library, get_registry, get_studio
from ..wire import IdBody

router = APIRouter()


class SaveBody(BaseModel):
    # Each {prompt, label, tags, parent_id}; tags and the saved prompt this is a variation of are optional.
    prompts: list[dict]


class StyleBody(BaseModel):
    name: str
    line: str


class SearchBody(BaseModel):
    name: str
    query: str


class ParentBody(BaseModel):
    id: str
    parent_id: str | None = None


class TagBody(BaseModel):
    id: str
    add_tags: list[str] | None = None
    remove_tags: list[str] | None = None


@router.get("/prompt-library.json")
def entries(
    q: str = Query("", max_length=500),
    limit: int | None = Query(None, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    parent: str | None = Query(None, max_length=8),
    roots: bool = False,
    library: PromptLibrary = Depends(get_prompt_library),
) -> dict:
    """Newest first; ``q`` narrows them (``tag:idle project:fox-girl "fox girl"``), ``limit`` pages them.

    ``parent`` is one prompt's variations, ``roots`` the prompts that are not a variation of another.
    """
    return library.search(q, limit=limit, offset=offset, parent=parent, roots=roots)


@router.get("/prompt-library/facets")
def facets(library: PromptLibrary = Depends(get_prompt_library)) -> dict:
    return library.facets()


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


@router.post("/prompt-library/parent")
def set_parent(body: ParentBody, library: PromptLibrary = Depends(get_prompt_library)) -> dict:
    """Make a saved prompt a variation of another, or a root again with no ``parent_id``."""
    return library.set_parent(body.id, body.parent_id)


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


@router.get("/prompt-searches.json")
def searches(library: PromptLibrary = Depends(get_prompt_library)) -> dict:
    return {"searches": library.searches()}


@router.post("/prompt-searches/save")
def save_search(body: SearchBody, library: PromptLibrary = Depends(get_prompt_library)) -> dict:
    return library.save_search(body.name, body.query)


@router.post("/prompt-searches/remove")
def remove_search(body: IdBody, library: PromptLibrary = Depends(get_prompt_library)) -> dict:
    library.remove_search(body.id)
    return {"ok": True}


@router.post("/prompt-library/remove")
def remove(body: IdBody, library: PromptLibrary = Depends(get_prompt_library)) -> dict:
    library.remove(body.id)
    return {"ok": True}
