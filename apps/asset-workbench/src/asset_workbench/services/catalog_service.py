"""The catalog behind the routes: one for the whole workbench, shared by every project.

The file and its sessions belong to ``catalog_database.py``; this is the catalog's logic
over the repository a request was given.
"""

from __future__ import annotations

from collections.abc import Callable

from ..catalog import coverage, export, seed
from ..catalog.repository import CatalogRepository

# Does this link still point at something? link -> bool; the route knows the library and the frame sets.
LinkCheck = Callable[[dict], bool]


def _with_health(data: dict, check: LinkCheck | None) -> dict:
    """Tell every link whether its target still exists; nothing is removed on its own."""
    if check is None:
        return data
    def mark(link):
        return {**link, "ok": bool(check(link))} if link else link
    for key, field in (("characters", "portrait"), ("animations", "source"), ("backgrounds", "source"), ("assets", "source")):
        for item in data[key]:
            item[field] = mark(item.get(field))
    for character in data["characters"]:
        character["references"] = [mark(link) for link in character.get("references", [])]
    return data


class CatalogService:
    """The catalog over one repository, which is over the request's session.

    ``repo`` is ``None`` while there is no file and the request only reads: every read then
    answers its ``empty()``. A write is given a repository (the session made the file).
    """

    def __init__(self, repo: CatalogRepository | None) -> None:
        self._repo = repo

    def exists(self) -> bool:
        return self._repo is not None

    # ---- the two ways in --------------------------------------------------------------

    def read(self, work: Callable[[CatalogRepository], object], empty: Callable[[], object]):
        """Run ``work`` on the repository; ``empty()`` stands in while there is no file yet."""
        return empty() if self._repo is None else work(self._repo)

    def write(self, work: Callable[[CatalogRepository], object]):
        """Run ``work`` on the repository; the request's session commits it, or rolls it back."""
        if self._repo is None:
            raise RuntimeError("a write needs the writing session")
        return work(self._repo)

    # ---- reads -----------------------------------------------------------------------

    def snapshot(self, check: LinkCheck | None = None) -> dict:
        data = self.read(lambda repo: repo.load(), seed.empty_catalog)
        return _with_health(data, check)

    def coverage(self) -> dict:
        return coverage.coverage(self.snapshot())

    def gaps(self, scope: str = "project", priority: str | None = None, statuses: list[str] | None = None) -> dict:
        return coverage.listing(self.snapshot(), scope, priority, statuses)

    def summary(self) -> dict:
        return coverage.summary(self.snapshot())

    def history(self, kind: str, owner_id: str) -> list[dict]:
        return self.read(lambda repo: repo.history(kind, owner_id), list)

    def export(self, title: str, fmt: str, group: str, include: str, scope: str) -> tuple[str, str]:
        """The hand-off as (text, file extension)."""
        if fmt not in ("md", "csv"):
            raise ValueError("format is md or csv")
        if group not in ("character", "area", "none"):
            raise ValueError("group is character, area or none")
        if include not in ("gaps", "all"):
            raise ValueError("include is gaps or all")
        data = self.snapshot()
        listing = coverage.listing(data, scope, include_done=include == "all")
        if fmt == "csv":
            return export.to_csv(listing), "csv"
        directions = {c["id"]: c["directions"] for c in data["characters"]}
        return export.to_markdown(title, listing, directions, group), "md"

    def dump(self) -> dict:
        return self.read(lambda repo: repo.dump(), lambda: {"format": "asset-workbench-catalog", "version": 1, "tables": {}})

    def has_content(self) -> bool:
        return self.read(lambda repo: not repo.is_empty(), lambda: False)

    # ---- writes (each is one call on the repository) ---------------------------------------

    def restore(self, document: dict, *, overwrite: bool = False) -> None:
        """Replace the catalog with a dump. Refused while there is anything to lose, unless told to."""
        if not overwrite and self.has_content():
            raise FileExistsError("the catalog already has content; replace it only when asked to")
        self.write(lambda repo: repo.restore(document))
