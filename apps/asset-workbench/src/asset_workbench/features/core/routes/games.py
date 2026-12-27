"""Copying another game's library entries and saved prompts into the request's game: each game
keeps its own, so "copy from another game…" is the way one game's pictures or prompts reach
another. A picture comes with a copy of its file (``SaveFlow.copied_entries``), so nothing done to
it in either game reaches the other. The other game's library and prompts are read under its own prefix
(``/games/<id>/library.json``, ``/games/<id>/prompt-library.json``, web/game_scope.py), which
answer what its window reads (ADR 0009)."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from sprite_workbench.web.errors import Invalid, Missing

from .... import projects
from ....catalog.repository import PromptRepository
from ....services.catalog_database import for_project
from ....services.gallery_service import GalleryService
from ....services.prompt_library import PromptLibrary
from ....services.registry import Registry
from ....services.saves import Copied, SaveFlow
from ....studio import Studio
from ....web.deps import (
    get_home,
    get_prompt_library_writer,
    get_registry,
    get_save_flow,
    get_studio,
)

router = APIRouter()


def other_game(registry: Registry, game_id: str) -> dict:
    """A listed game that is not the request's. KeyError (a 404) for anything else."""
    entry = registry.entry(game_id)
    if entry is None:
        raise Missing("game.missing", "no game {id}", id=game_id)
    if entry["id"] == registry.current_id():
        raise Invalid("game.is_open", "that is the open game")
    return entry


def library_of(entry: dict) -> GalleryService:
    return GalleryService(for_project(projects.work_root(entry)))


def prompts_of(entry: dict, home: Path, query: str = "", limit: int | None = None) -> dict:
    """Another game's saved prompts, as its own prompt library answers a search."""
    with for_project(projects.work_root(entry)).reading() as session:
        library = PromptLibrary(PromptRepository(session) if session is not None else None, home)
        return library.search(query, limit=limit)


class CopyBody(BaseModel):
    game: str
    ids: list[str]


@router.post("/library/copy", response_model=None)
def copy_library(
    body: CopyBody,
    registry: Registry = Depends(get_registry),
    studio: Studio = Depends(get_studio),
    flow: SaveFlow = Depends(get_save_flow),
) -> Copied:
    """Copy entries of another game's library into the open game's: a copy of each file, with its
    label, prompt, star and tags. A picture the open game already has is skipped and left as it
    is, and one whose file is gone is left out; the answer counts each."""
    entry = other_game(registry, body.game)
    source = library_of(entry)
    entries = [source.require(entry_id) for entry_id in dict.fromkeys(body.ids)]
    return flow.copied_entries(studio, entries, projects.work_root(entry))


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
