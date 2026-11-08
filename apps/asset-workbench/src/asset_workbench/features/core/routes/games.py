"""Another game's library and saved prompts, read to copy from: each game keeps its own, so
"copy from another game…" is the way one game's pictures or prompts reach the open one."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import Response
from pydantic import BaseModel

from sprite_workbench.web.errors import Invalid, Missing

from ....catalog.repository import PromptRepository
from ....services.catalog_database import for_project
from ....services.gallery_service import GalleryService
from ....services.prompt_library import PromptLibrary
from ....services.registry import Registry
from ....services.thumbs_cache import ThumbCache
from ....web.deps import (
    get_gallery,
    get_home,
    get_prompt_library_writer,
    get_registry,
    get_thumb_cache,
)
from ....web.imaging import thumb_response

router = APIRouter()


def other_game(registry: Registry, game_id: str) -> dict:
    """A listed game that is not the open one. KeyError (a 404) for anything else."""
    entry = registry.entry(game_id)
    if entry is None:
        raise Missing("game.missing", "no game {id}", id=game_id)
    if entry["id"] == registry.active_id:
        raise Invalid("game.is_open", "that is the open game")
    return entry


def library_of(entry: dict) -> GalleryService:
    return GalleryService(for_project(entry["path"]))


def prompts_of(entry: dict, home: Path, query: str = "", limit: int | None = None) -> dict:
    """Another game's saved prompts, as its own prompt library answers a search."""
    with for_project(entry["path"]).reading() as session:
        library = PromptLibrary(PromptRepository(session) if session is not None else None, home)
        return library.search(query, limit=limit)


class CopyBody(BaseModel):
    game: str
    ids: list[str]


@router.get("/games/{game_id}/library.json")
def game_library(
    game_id: str,
    q: str = Query("", max_length=500),
    limit: int = Query(120, ge=1, le=1000),
    registry: Registry = Depends(get_registry),
) -> dict:
    """Another game's library, newest first; ``q`` narrows it as the library's own search does."""
    return library_of(other_game(registry, game_id)).search(q, sort="newest", limit=limit)


@router.get("/games/{game_id}/library/thumb/{entry_id}")
def game_library_thumb(
    request: Request,
    game_id: str,
    entry_id: str,
    w: int = Query(default=320),
    registry: Registry = Depends(get_registry),
    cache: ThumbCache = Depends(get_thumb_cache),
) -> Response:
    entry = library_of(other_game(registry, game_id)).entry(entry_id)
    if entry is None:
        raise Missing("library.missing", "no library entry {id}", id=entry_id)
    return thumb_response(entry["file"], f"{game_id}:{entry_id}", w, cache, request)


@router.post("/library/copy")
def copy_library(
    body: CopyBody,
    registry: Registry = Depends(get_registry),
    gallery: GalleryService = Depends(get_gallery),
) -> dict:
    """Copy entries of another game's library into the open game's: the same file, prompt, stars and
    tags. An entry for a file the open game already holds is left as it is."""
    source = library_of(other_game(registry, body.game))
    entries = []
    for entry_id in body.ids:
        entry = source.entry(entry_id)
        if entry is None:
            raise Missing("library.missing", "no library entry {id}", id=entry_id)
        entries.append(entry)
    gallery.append(entries)
    return {"copied": len(entries)}


@router.get("/games/{game_id}/prompts.json")
def game_prompts(
    game_id: str,
    q: str = Query("", max_length=500),
    registry: Registry = Depends(get_registry),
    home: Path = Depends(get_home),
) -> dict:
    """Another game's saved prompts, newest first."""
    return prompts_of(other_game(registry, game_id), home, q, limit=200)


@router.post("/prompt-library/copy")
def copy_prompts(
    body: CopyBody,
    registry: Registry = Depends(get_registry),
    home: Path = Depends(get_home),
    library: PromptLibrary = Depends(get_prompt_library_writer),
) -> dict:
    """Save prompts of another game in the open game's library; one already saved is not saved twice."""
    entry = other_game(registry, body.game)
    found = prompts_of(entry, home)["entries"]
    chosen = [p for p in found if p["id"] in set(body.ids)]
    if len(chosen) != len(set(body.ids)):
        raise Missing("game.prompt_missing", "a prompt chosen is not in that game")
    items = [
        {
            "prompt": p["prompt"],
            "label": p.get("label"),
            "tags": p.get("tags") or [],
            "lyrics": p.get("lyrics"),
        }
        for p in chosen
    ]
    return library.add(items, project=entry["label"])
