"""What was made from each saved prompt: the pairings between the prompt library and the renders
(pictures, clips, tracks) and the library entries kept from them.

A render is paired when it is made, from the batch row that rendered it: a row put in from the
library or written as a variation of a saved prompt names it (``from_library``, ``link:
"library"``); any other row is paired when its words are a saved prompt's own, case and spacing
aside (``link: "text"``). A row that is neither is made from free words, and nothing is recorded.
More of a render is paired as that render was; a render kept in the library pairs its entry too
(``catalog/repository/library.py``).

The pairings are rows of the game's catalog (``prompt_outputs``, beside the library). Like the
history they are a record beside the thing, never part of it: one that cannot be written leaves
the render as it is.
"""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path
from typing import TypedDict

from sqlalchemy.exc import SQLAlchemyError

from . import game_keys
from .catalog.db import CatalogUnreadable
from .catalog.db.base import now
from .catalog.repository import PromptOutputRepository
from .catalog.repository.prompt_outputs import Pairing
from .catalog.repository.prompts import same
from .services.catalog_database import for_project

# What a pairing that cannot be written raises; the render stands without it.
NOT_WRITTEN = (OSError, SQLAlchemyError, CatalogUnreadable)


class Made(TypedDict):
    """A render just made, and the batch row it was made from."""

    id: str
    media: str | None
    # The row's words, before a character's or a palette's were put around them.
    text: str
    # The saved prompt the row came from (its ``from_library``), if any.
    library: str | None


def project_of(folder: str | Path) -> str:
    """How a pairing names a render's game: the game's id, as the history does (``game_keys``)."""
    return game_keys.key_of(folder)


def projects_of(folder: str | Path) -> tuple[str, ...]:
    """Every way a pairing may name the game at ``folder``: its id, and its folder as pairings
    recorded before games had ids did."""
    return game_keys.forms_of(folder)


def _pairings(
    repo: PromptOutputRepository, project: str, made: list[Made], source: str
) -> list[Pairing]:
    known = repo.keys_of(m["library"] for m in made if m["library"])
    by_key = repo.ids_by_key(m["text"] for m in made)
    pairings: list[Pairing] = []
    for m in made:
        if m["library"] in known:
            prompt_id, link = m["library"], "library"
        elif same(m["text"]) in by_key:
            prompt_id, link = by_key[same(m["text"])], "text"
        else:
            continue
        pairings.append(
            {
                "prompt_id": str(prompt_id),
                "kind": "render",
                "project": project,
                "item_id": m["id"],
                "media": m["media"],
                "text": m["text"],
                "exact": None,
                "link": link,
                "source": source,
            }
        )
    return pairings


def record(folder: str | Path, made: list[Made], *, source: str) -> int:
    """Pair each render ``folder``'s project just made with the saved prompt it was made from.
    How many were paired; 0 when the game has no catalog yet (so no saved prompt either)."""
    db = for_project(folder)
    if not made or not db.exists():
        return 0
    try:
        with db.writing() as session:
            repo = PromptOutputRepository(session)
            return repo.record(_pairings(repo, project_of(folder), made, source), now())
    except NOT_WRITTEN:
        return 0


def inherit(folder: str | Path, origin: str, made: Iterable[str], *, source: str) -> int:
    """Pair renders made as more of ``origin`` (a render of the same project) as it was paired."""
    db = for_project(folder)
    ids = list(made)
    if not ids or not db.exists():
        return 0
    project, held_as = project_of(folder), projects_of(folder)
    try:
        with db.writing() as session:
            repo = PromptOutputRepository(session)
            return sum(
                repo.copy(
                    ("render", held_as, origin), ("render", project, i), source=source, at=now()
                )
                for i in ids
            )
    except NOT_WRITTEN:
        return 0


def forget(folder: str | Path, render_ids: Iterable[str]) -> None:
    """Renders of ``folder``'s project removed for good: their pairings go."""
    db = for_project(folder)
    ids = list(render_ids)
    if not ids or not db.exists():
        return
    try:
        with db.writing() as session:
            PromptOutputRepository(session).forget("render", projects_of(folder), ids)
    except NOT_WRITTEN:
        return
