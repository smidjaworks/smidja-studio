"""The persisted projects list: read it, add to it, remove from it, open one."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, field_validator

from sprite_workbench.web.errors import Missing

from .... import activity_days, sources
from ....services.registry import Registry
from ....services.thumbs_cache import ThumbCache
from ....web.deps import get_home, get_registry, get_thumb_cache
from ....web.imaging import thumb_response
from ....web.wire import IdBody
from ..game_merge import GameMerge
from ..summary import preview_files, summarize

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
    # ``active`` is the id the page names in ``X-Game`` (web/same_game.py): "cli" for a folder
    # opened from the command line, which is no entry of the list.
    return {"entries": registry.entries(), "active": registry.active_id}


@router.get("/projects/closed.json")
def closed_projects(registry: Registry = Depends(get_registry)) -> dict:
    """Projects closed from their tab, newest first, for the tabs' open menu."""
    return {"entries": registry.closed()}


@router.get("/projects/summaries.json")
def summaries(registry: Registry = Depends(get_registry)) -> dict:
    """What each game holds, by id, for the landing page's cards: its own folder's counts and
    how many footage folders it reads."""
    return {
        entry["id"]: {
            **summarize(Path(entry["path"]), entry.get("output_root"), entry.get("frames")),
            "sources": len(sources.load(entry["path"])),
        }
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


def merger(registry: Registry = Depends(get_registry), home: Path = Depends(get_home)) -> GameMerge:
    return GameMerge(registry, home)


@router.get("/games/merge.json")
def merge_proposal(merge: GameMerge = Depends(merger)) -> dict:
    """Whether the shared catalog is still to be split into games, and what each project would
    become: a game, or footage of the project whose folder it is in."""
    return merge.proposal()


class MergeBody(BaseModel):
    # Project id -> the id of the game it joins as footage, or None to stay a game.
    becomes: dict[str, str | None]
    # The game that takes the catalog and what no listed project saved; the first game if omitted.
    rest_to: str | None = None


@router.post("/games/merge")
def merge(body: MergeBody, merge: GameMerge = Depends(merger)) -> dict:
    """Split the shared catalog into the games chosen, and file footage under its game."""
    return merge.apply(body.becomes, body.rest_to)


@router.get("/projects/{entry_id}/preview/{index}")
def preview(
    request: Request,
    entry_id: str,
    index: int,
    w: int = 160,
    registry: Registry = Depends(get_registry),
    cache: ThumbCache = Depends(get_thumb_cache),
):
    entry = registry.entry(entry_id)
    files = preview_files(Path(entry["path"])) if entry else []
    if not 0 <= index < len(files):
        raise Missing(
            "project.preview_missing",
            "project {id} has no preview {index}",
            id=entry_id,
            index=index,
        )
    return thumb_response(str(files[index]), f"{entry_id}:{index}", w, cache, request)


@router.post("/projects/add")
def add(body: AddBody, registry: Registry = Depends(get_registry)) -> dict:
    return registry.add(
        Path(body.path),
        label=body.label,
        output_root=Path(body.output_root) if body.output_root else None,
    )


class RenameBody(BaseModel):
    id: str
    label: str


@router.post("/projects/rename")
def rename(body: RenameBody, registry: Registry = Depends(get_registry)) -> dict:
    """Give a game another name, the one on its tab and in lists; its folder stays."""
    return registry.rename(body.id, body.label)


@router.post("/projects/remove")
def remove(body: IdBody, registry: Registry = Depends(get_registry)) -> dict:
    registry.remove(body.id)
    return {"removed": body.id}


@router.post("/projects/open")
def open_project(body: IdBody, registry: Registry = Depends(get_registry)) -> dict:
    return registry.open(body.id).state()
