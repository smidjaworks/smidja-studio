"""The persisted projects list: read it, add to it, remove from it, open one."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, field_validator

from ... import activity_days
from ...services.game_merge import GameMerge
from ...services.prompt_library import PromptLibrary
from ...services.registry import Registry
from ...services.thumbs_cache import ThumbCache
from ...summary import preview_files, saved_prompts, summarize
from ..deps import get_prompt_library_writer, get_registry, get_thumb_cache
from ..imaging import thumb_response
from ..wire import IdBody

router = APIRouter()


class AddBody(BaseModel):
    path: str
    label: str | None = None
    # Where the build half writes its output; the project's out/ when omitted.
    output_root: str | None = None

    @field_validator("path")
    @classmethod
    def _path_must_be_there(cls, value: str) -> str:
        if not value:
            raise ValueError("path is required")
        return value


@router.get("/projects.json")
def list_projects(registry: Registry = Depends(get_registry)) -> dict:
    return {"entries": registry.entries()}


@router.get("/projects/closed.json")
def closed_projects(registry: Registry = Depends(get_registry)) -> dict:
    """Projects closed from their tab, newest first, for the tabs' open menu."""
    return {"entries": registry.closed()}


@router.get("/projects/summaries.json")
def summaries(registry: Registry = Depends(get_registry)) -> dict:
    """What each saved project holds, by id, for the landing page's cards."""
    return {
        entry["id"]: summarize(Path(entry["path"]), entry.get("output_root"), entry.get("frames"))
        for entry in registry.entries()
    }


@router.get("/projects/activity.json")
def activity(days: int = 182, registry: Registry = Depends(get_registry)) -> dict:
    """What was done on each recent day across the saved projects, for the landing page's
    calendar. Quiet days are left out; each busy day says how much of what kind, and in
    which projects (by id)."""
    days = max(1, min(days, 366))
    by_path = {entry["path"]: entry["id"] for entry in registry.entries()}
    window = activity_days.window([Path(p) for p in by_path], days)
    return {
        "days": [
            {
                "date": day["date"],
                "total": day["total"],
                "kinds": day["kinds"],
                "projects": [by_path[p] for p in day["projects"] if p in by_path],
            }
            for day in window
        ]
    }


@router.get("/projects/{entry_id}/prompts.json")
def project_prompts(entry_id: str, registry: Registry = Depends(get_registry)) -> dict:
    """The prompts a saved project holds, for the prompts place; read from its folder, so
    the project need not be open."""
    entry = next((e for e in registry.entries() if e["id"] == entry_id), None)
    if entry is None:
        raise KeyError(entry_id)  # reaches the page as a 404
    prompts = saved_prompts(Path(entry["path"]))
    return {"project": entry["label"], "count": len(prompts), "prompts": prompts}


def merger(request: Request) -> GameMerge:
    return GameMerge(request.app.state.registry, request.app.state.home)


@router.get("/games/merge.json")
def merge_proposal(request: Request) -> dict:
    """Whether the shared catalog is still to be split into games, and what each project would
    become: a game, or footage of the project whose folder it is in."""
    return merger(request).proposal()


class MergeBody(BaseModel):
    # Project id -> the id of the game it joins as footage, or None to stay a game.
    becomes: dict[str, str | None]
    # The game that takes the catalog and what no listed project saved; the first game if omitted.
    rest_to: str | None = None


@router.post("/games/merge")
def merge(body: MergeBody, request: Request) -> dict:
    """Split the shared catalog into the games chosen, and file footage under its game."""
    return merger(request).apply(body.becomes, body.rest_to)


class LibraryBody(BaseModel):
    # Each {prompt, label, tags}; tags are optional.
    prompts: list[dict]


@router.post("/projects/{entry_id}/prompts/save-to-library")
def save_project_prompts(
    entry_id: str,
    body: LibraryBody,
    registry: Registry = Depends(get_registry),
    library: PromptLibrary = Depends(get_prompt_library_writer),
) -> dict:
    """Save some of a project's prompts to the shared library, filed under that project.

    The prompts place can do this for a project that is not open, which
    /prompt-library/add (the open project's own bookmark) cannot.
    """
    entry = next((e for e in registry.entries() if e["id"] == entry_id), None)
    if entry is None:
        raise KeyError(entry_id)  # reaches the page as a 404
    return library.add(body.prompts, project=entry["label"])


@router.get("/projects/{entry_id}/preview/{index}")
def preview(
    entry_id: str,
    index: int,
    w: int = 160,
    registry: Registry = Depends(get_registry),
    cache: ThumbCache = Depends(get_thumb_cache),
):
    entry = next((e for e in registry.entries() if e["id"] == entry_id), None)
    files = preview_files(Path(entry["path"])) if entry else []
    if not 0 <= index < len(files):
        raise KeyError(entry_id)  # reaches the page as a 404
    return thumb_response(str(files[index]), f"{entry_id}:{index}", w, cache)


@router.post("/projects/add")
def add(body: AddBody, registry: Registry = Depends(get_registry)) -> dict:
    return registry.add(
        Path(body.path),
        label=body.label,
        output_root=Path(body.output_root) if body.output_root else None,
    )


@router.post("/projects/remove")
def remove(body: IdBody, registry: Registry = Depends(get_registry)) -> dict:
    registry.remove(body.id)
    return {"ok": True}


@router.post("/projects/open")
def open_project(body: IdBody, registry: Registry = Depends(get_registry)) -> dict:
    return registry.open(body.id).state()
