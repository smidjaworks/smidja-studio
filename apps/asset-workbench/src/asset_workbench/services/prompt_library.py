"""Prompts worth keeping across projects: saved from a batch, inserted into another.

They live in the workbench catalog (``catalog.sqlite3`` in the home), beside the
tables it already holds, so a large library is searched in the database and not
re-read and re-written whole. Earlier versions kept them in two JSON files,
``prompt_library.json`` and ``prompt_styles.json``; ``import_json`` brings those in once
and leaves them alone.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from workbench_core.jsonstore import read_list, write_atomic

from ..catalog.repository import PromptRepository
from ..catalog.repository.prompts import MAX_NAME as MAX_STYLE_NAME  # noqa: F401
from ..catalog.repository.prompts import MAX_PROMPT_LENGTH  # noqa: F401

MARKER = "prompts-imported-to-catalog.json"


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
        self, query: str = "", *, limit: int | None = None, offset: int = 0,
        parent: str | None = None, roots: bool = False,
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

    def edit(self, entry_id: str, prompt: str, label: str | None = None) -> dict:
        return self._writer.edit(entry_id, prompt, label)

    def versions(self, entry_id: str) -> list[dict]:
        def nothing():
            raise KeyError(entry_id)

        return self._read(lambda r: r.versions(entry_id), nothing)

    def restore(self, entry_id: str, version_id: str) -> dict:
        return self._writer.restore(entry_id, version_id)

    def entries(self) -> list[dict]:
        return self.search()["entries"]

    def facets(self) -> dict:
        return self._read(lambda r: r.facets(), lambda: {"tags": [], "projects": []})

    def add(self, prompts: list[dict], *, project: str) -> dict:
        """Save prompts; returns the entries added and how many were already there."""
        return self._writer.add(prompts, project=project)

    def tag(self, entry_id: str, *, add: list[str] | None = None, remove: list[str] | None = None) -> dict:
        return self._writer.tag(entry_id, add=add, remove=remove)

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

    # ---- the JSON files of earlier versions ---------------------------------------------

    @staticmethod
    def has_import(home: Path) -> bool:
        """Is there an old JSON library to bring in? Asked first so that no catalog is made for nothing."""
        if (home / MARKER).exists():
            return False
        return bool(read_list(home / "prompt_library.json") or read_list(home / "prompt_styles.json"))

    def import_json(self) -> dict | None:
        """Bring the old JSON library and styles into the catalog, once.

        Nothing to import, or already done (the marker file), answers ``None`` and leaves
        no catalog behind. The JSON files stay where they are; the marker is written only
        after the rows are committed, so an interrupted import runs again.
        """
        marker = self._home / MARKER
        if marker.exists():
            return None
        prompts = read_list(self._home / "prompt_library.json")
        styles = read_list(self._home / "prompt_styles.json")
        if not prompts and not styles:
            return None
        counts = self._writer.import_entries(prompts, styles)
        write_atomic(
            marker,
            json.dumps({"at": datetime.now(timezone.utc).isoformat(timespec="seconds"), **counts}, indent=2),
        )
        return counts
