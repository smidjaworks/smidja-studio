"""A game's renders as its catalog keeps them: every one, however many there are.

``images.json`` holds the newest renders (``generate_stage.MAX_IMAGES``), read whole and written
whole at each render, so it stays short. Each render has its assets row from when it was held
(``TagService.renders``), and the row outlives its place in ``images.json``. This reads a render
back from its row, by id or a page at a time, so one that left ``images.json`` is still shown,
edited, tagged and deleted as any other.
"""

from __future__ import annotations

from collections.abc import Callable, Collection, Mapping
from pathlib import Path

from comfy_batch import media_of

from ...catalog.repository import LibraryRepository
from ...services.catalog_database import CatalogDatabase
from ...sources import norm_file

# What a row says of its render as ``images.json`` said it, and only when it has it.
_KEPT_AS_IS = ("lyrics", "file_size", "label", "imported", "edit", "tab")


def render_of(row: Mapping[str, object]) -> dict[str, object]:
    """The render an assets row is of, as ``GenerateStage`` holds one (no tags: they are read
    from the row, ``with_tags``). A kept row's history starts at the keeping, which is not how
    the render was made, so that ``origin`` is left out."""
    origin = row.get("origin")
    made = isinstance(origin, Mapping) and origin.get("op") != "keep"
    return {
        "id": row["render_id"],
        "prompt_index": row.get("prompt_index"),
        "prompt": row.get("prompt") or "",
        "seed": row.get("seed"),
        "file": row["file"],
        "media": row.get("media") or media_of(str(row["file"])),
        "params": row.get("params") or {},
        "starred": bool(row.get("starred")),
        **{key: row[key] for key in _KEPT_AS_IS if row.get(key)},
        **({"origin": origin} if made else {}),
    }


class FiledRenders:
    """The renders of the game in ``folder`` that have an assets row, in any review state."""

    def __init__(self, folder: Path, catalog: Callable[[], CatalogDatabase]) -> None:
        self._folder = Path(folder)
        self._catalog = catalog

    @property
    def _here(self) -> str:
        return str(self._folder.resolve())

    def get(self, render_ids: Collection[str]) -> dict[str, dict[str, object]]:
        """``{render id: render}`` of those there are, their files still on disk."""
        if not render_ids:
            return {}
        with self._catalog().reading() as session:
            if session is None:
                return {}
            repo = LibraryRepository(session)
            rows = repo.rows(list(repo.rows_of_renders(list(render_ids), self._here).values()))
        return {str(row["render_id"]): render_of(row) for row in rows if _is_there(row)}

    def at(self, file: Path) -> dict[str, object] | None:
        """The render whose kept row is ``file`` itself (a picture brought in from the disk)."""
        with self._catalog().reading() as session:
            if session is None:
                return None
            repo = LibraryRepository(session)
            found = repo.id_of(str(file))
            rows = repo.rows([found] if found else [])
        return next((render_of(r) for r in rows if r.get("render_id") and _is_there(r)), None)

    def page(
        self, skip: Collection[str], *, limit: int | None = None, offset: int = 0
    ) -> list[dict[str, object]]:
        """The renders but those in ``skip``, the newest first, ``limit`` rows from ``offset``.
        One whose file is gone is left out of its page, so a page can be shorter than asked."""
        with self._catalog().reading() as session:
            if session is None:
                return []
            rows = LibraryRepository(session).renders(
                self._here, skip=skip, limit=limit, offset=offset
            )
        return [render_of(row) for row in rows if _is_there(row)]

    def ids(self) -> set[str]:
        """Every render id that has a row, its file there or not."""
        with self._catalog().reading() as session:
            return set() if session is None else LibraryRepository(session).render_ids(self._here)

    def star(self, render_ids: Collection[str], starred: bool) -> None:
        """Star the rows of ``render_ids``, or take their star off."""
        with self._catalog().writing() as session:
            repo = LibraryRepository(session)
            for row_id in repo.rows_of_renders(list(render_ids), self._here).values():
                repo.set_star(row_id, starred)

    def forget(self, render_ids: Collection[str], files: Collection[str]) -> None:
        """The renders ``render_ids`` are deleted, their own ``files`` with them: a row of such a
        file goes too. A kept one, or one that holds the library's copy (kept once and sent
        back), stays an asset, marked so its render is not listed again."""
        if not self._catalog().exists():
            return
        own = {norm_file(file) for file in files}
        with self._catalog().writing() as session:
            repo = LibraryRepository(session)
            found = repo.rows_of_renders(list(render_ids), self._here)
            for row in repo.rows(list(found.values())):
                if row["state"] != "kept" and norm_file(str(row["file"])) in own:
                    repo.remove(str(row["id"]))
                else:
                    repo.render_deleted(str(row["id"]))


def _is_there(row: Mapping[str, object]) -> bool:
    """Whether the row's render can still be shown: not deleted, its file on the disk."""
    return not row.get("render_deleted") and Path(str(row["file"])).is_file()
