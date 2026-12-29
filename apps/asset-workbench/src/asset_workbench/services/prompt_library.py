"""Prompts worth keeping: saved from a batch, inserted into another.

They live in the game's catalog (its ``catalog.sqlite3``), beside the
tables it already holds, so a large library is searched in the database and not
re-read and re-written whole.
"""

from __future__ import annotations

from pathlib import Path
from typing import NoReturn

from sprite_workbench.web.errors import Missing

from ..catalog.db import SavedPrompt
from ..catalog.repository import PromptOutputRepository, PromptRepository
from ..catalog.repository.prompt_outputs import Output, Project, PromptBehind
from ..catalog.repository.prompts import MAX_PROMPT_LENGTH  # noqa: F401
from .tag_service import Owner, TagService


class PromptLibrary:
    """The saved prompts, styles and searches, over the repository a request was given.

    ``repo`` is ``None`` while there is no file and the request only reads.
    """

    def __init__(self, repo: PromptRepository | None, home: Path) -> None:
        self._repo = repo
        self._home = home

    @property
    def home(self) -> Path:
        return self._home

    def _read(self, work, empty):
        return empty() if self._repo is None else work(self._repo)

    @property
    def _writer(self) -> PromptRepository:
        if self._repo is None:
            raise RuntimeError("a write needs the writing session")
        return self._repo

    # ---- prompts -----------------------------------------------------------------------

    def search(
        self,
        query: str = "",
        *,
        limit: int | None = None,
        offset: int = 0,
        parent: str | None = None,
        roots: bool = False,
    ) -> dict:
        """``{"entries", "total"}``: newest first, the ones that fit ``query`` (see ``catalog.prompt_query``).

        ``parent`` narrows to one prompt's variations, ``roots`` to the prompts that are not a variation.
        """
        return self._read(
            lambda r: r.search(query, limit=limit, offset=offset, parent=parent, roots=roots),
            lambda: {"entries": [], "total": 0},
        )

    def set_parent(self, entry_id: str, parent_id: str | None) -> dict:
        return self._writer.set_parent(entry_id, parent_id)

    def edit(
        self,
        entry_id: str,
        prompt: str,
        label: str | None = None,
        *,
        add_tags: list[str] | None = None,
        parent_id: str | None = None,
    ) -> dict[str, object]:
        """Change a saved prompt's text (and label), put tags on it and make it a variation of
        ``parent_id``, each when given: all of it or, when one is refused, none of it."""
        self._writer.edit(entry_id, prompt, label)
        if parent_id is not None:
            self._writer.set_parent(entry_id, parent_id)
        return self.tag(entry_id, add=add_tags)

    def versions(self, entry_id: str) -> list[dict]:
        def nothing():
            raise Missing("prompts.missing", "no saved prompt {id}", id=entry_id)

        return self._read(lambda r: r.versions(entry_id), nothing)

    def restore(self, entry_id: str, version_id: str) -> dict:
        return self._writer.restore(entry_id, version_id)

    # ---- what was made from a prompt ---------------------------------------------------

    def outputs(self, entry_id: str) -> list[Output]:
        """The renders and library entries made from the prompt, newest first."""

        def nothing() -> NoReturn:
            raise Missing("prompts.missing", "no saved prompt {id}", id=entry_id)

        def read(repo: PromptRepository) -> list[Output]:
            if repo.session.get(SavedPrompt, entry_id) is None:
                nothing()
            return PromptOutputRepository(repo.session).outputs(entry_id)

        return self._read(read, nothing)

    def prompts_of(self, kind: str, project: Project, item_id: str) -> list[PromptBehind]:
        """The saved prompts a render (of ``project``) or a library entry was made from."""
        return self._read(
            lambda r: PromptOutputRepository(r.session).prompts_of(kind, project, item_id), list
        )

    def entries(self) -> list[dict]:
        return self.search()["entries"]

    def facets(self) -> dict:
        return self._read(lambda r: r.facets(), lambda: {"tags": [], "projects": []})

    def add(self, prompts: list[dict], *, project: str) -> dict:
        """Save prompts; returns the entries added and how many were already there."""
        return self._writer.add(prompts, project=project)

    def tag(
        self, entry_id: str, *, add: list[str] | None = None, remove: list[str] | None = None
    ) -> dict:
        """Take tags off one saved prompt and put some on (``TagService.tag``); an unknown id or a
        bad tag changes nothing."""
        repo = self._writer
        repo.entry(entry_id)  # an unknown id is refused before anything
        TagService(repo.session).tag([Owner("prompt", entry_id)], add=add, remove=remove)
        return repo.entry(entry_id)

    def remove(self, entry_id: str) -> None:
        self._writer.remove(entry_id)

    # ---- styles ------------------------------------------------------------------------

    def styles(self) -> list[dict]:
        return self._read(lambda r: r.styles(), list)

    def save_style(self, name: str, line: str, *, project: str) -> dict:
        return self._writer.save_style(name, line, project=project)

    def remove_style(self, style_id: str) -> None:
        self._writer.remove_style(style_id)

    # ---- saved searches ----------------------------------------------------------------

    def searches(self) -> list[dict]:
        return self._read(lambda r: r.searches(), list)

    def save_search(self, name: str, query: str) -> dict:
        return self._writer.save_search(name, query)

    def remove_search(self, search_id: str) -> None:
        self._writer.remove_search(search_id)

    # ---- library collections -----------------------------------------------------------

    def collections(self) -> list[dict]:
        return self._read(lambda r: r.collections(), list)

    def save_collection(self, name: str, query: str) -> dict:
        return self._writer.save_collection(name, query)

    def remove_collection(self, collection_id: str) -> None:
        self._writer.remove_collection(collection_id)
