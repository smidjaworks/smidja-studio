"""The prompt library: prompts saved from one project, ready to insert into another."""

from __future__ import annotations

from typing import Literal, TypedDict

from fastapi import APIRouter, Depends, Query

from .... import prompt_outputs
from ....catalog.prompt_models import (
    EditBody,
    ParentBody,
    RestoreBody,
    SaveBody,
    SearchBody,
    StyleBody,
    TagBody,
)
from ....catalog.repository.library import KEPT
from ....catalog.repository.prompt_outputs import Output, PromptBehind
from ....services.asset_search import AssetSearch
from ....services.prompt_library import PromptLibrary
from ....services.registry import Registry
from ....studio import Studio
from ....web.deps import (
    get_assets,
    get_prompt_library,
    get_prompt_library_writer,
    get_registry,
    get_studio,
)
from ....web.wire import IdBody

router = APIRouter()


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
    library: PromptLibrary = Depends(get_prompt_library_writer),
) -> dict:
    # The same label the image library files a project's renders under.
    _, label = registry.project_identity(studio.folder.name)
    return library.add(body.prompts, project=label)


@router.post("/prompt-library/tag")
def tag(body: TagBody, library: PromptLibrary = Depends(get_prompt_library_writer)) -> dict:
    return library.tag(body.id, add=body.add_tags, remove=body.remove_tags)


@router.post("/prompt-library/parent")
def set_parent(
    body: ParentBody, library: PromptLibrary = Depends(get_prompt_library_writer)
) -> dict:
    """Make a saved prompt a variation of another, or a root again with no ``parent_id``."""
    return library.set_parent(body.id, body.parent_id)


@router.post("/prompt-library/edit")
def edit(body: EditBody, library: PromptLibrary = Depends(get_prompt_library_writer)) -> dict:
    """Change a saved prompt's text (and label); the text it had is kept as a version. Tags and
    a parent sent with it land with the text, or nothing does."""
    return library.edit(
        body.id, body.prompt, body.label, add_tags=body.add_tags, parent_id=body.parent_id
    )


@router.get("/prompt-library/versions")
def versions(
    id: str = Query(..., max_length=8), library: PromptLibrary = Depends(get_prompt_library)
) -> dict:
    """The current text first, then the earlier ones, newest first."""
    return {"versions": library.versions(id)}


class OutputsAnswer(TypedDict):
    outputs: list[Output]


class PromptsOfAnswer(TypedDict):
    prompts: list[PromptBehind]


@router.get("/prompt-library/outputs", response_model=None)
def outputs(
    id: str = Query(..., max_length=8), library: PromptLibrary = Depends(get_prompt_library)
) -> OutputsAnswer:
    """What was made from a saved prompt: renders of any project, and the library entries kept
    from them, newest first."""
    return {"outputs": library.outputs(id)}


@router.get("/prompt-library/prompts-of", response_model=None)
def prompts_of(
    kind: Literal["render", "library"],
    id: str = Query(..., min_length=1, max_length=100),
    studio: Studio = Depends(get_studio),
    library: PromptLibrary = Depends(get_prompt_library),
) -> PromptsOfAnswer:
    """The saved prompts a render of the open project, or a library entry, was made from."""
    project = prompt_outputs.projects_of(studio.folder) if kind == "render" else ""
    return {"prompts": library.prompts_of(kind, project, id)}


@router.post("/prompt-library/restore")
def restore(body: RestoreBody, library: PromptLibrary = Depends(get_prompt_library_writer)) -> dict:
    """Make an earlier text current again; the one it replaces becomes a version."""
    return library.restore(body.id, body.version_id)


@router.get("/prompt-styles.json")
def styles(library: PromptLibrary = Depends(get_prompt_library)) -> dict:
    return {"styles": library.styles()}


@router.post("/prompt-styles/save")
def save_style(
    body: StyleBody,
    studio: Studio = Depends(get_studio),
    registry: Registry = Depends(get_registry),
    library: PromptLibrary = Depends(get_prompt_library_writer),
) -> dict:
    _, label = registry.project_identity(studio.folder.name)
    return library.save_style(body.name, body.line, project=label)


@router.post("/prompt-styles/remove")
def remove_style(body: IdBody, library: PromptLibrary = Depends(get_prompt_library_writer)) -> dict:
    library.remove_style(body.id)
    return {"removed": body.id}


@router.get("/prompt-searches.json")
def searches(library: PromptLibrary = Depends(get_prompt_library)) -> dict:
    return {"searches": library.searches()}


@router.post("/prompt-searches/save")
def save_search(
    body: SearchBody, library: PromptLibrary = Depends(get_prompt_library_writer)
) -> dict:
    return library.save_search(body.name, body.query)


@router.post("/prompt-searches/remove")
def remove_search(
    body: IdBody, library: PromptLibrary = Depends(get_prompt_library_writer)
) -> dict:
    library.remove_search(body.id)
    return {"removed": body.id}


@router.post("/prompt-library/remove")
def remove(body: IdBody, library: PromptLibrary = Depends(get_prompt_library_writer)) -> dict:
    library.remove(body.id)
    return {"removed": body.id}


@router.get("/library-collections.json")
def collections(
    library: PromptLibrary = Depends(get_prompt_library),
    assets: AssetSearch = Depends(get_assets),
    studio: Studio = Depends(get_studio),
) -> dict:
    """Each collection with how many of the kept assets its query finds now."""
    return {
        "collections": [
            {**c, "count": assets.count(c["query"], studio=studio, states=(KEPT,))}
            for c in library.collections()
        ]
    }


@router.post("/library-collections/save")
def save_collection(
    body: SearchBody, library: PromptLibrary = Depends(get_prompt_library_writer)
) -> dict:
    return library.save_collection(body.name, body.query)


@router.post("/library-collections/remove")
def remove_collection(
    body: IdBody, library: PromptLibrary = Depends(get_prompt_library_writer)
) -> dict:
    library.remove_collection(body.id)
    return {"removed": body.id}
