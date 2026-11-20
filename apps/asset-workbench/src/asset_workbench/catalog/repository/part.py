"""What every part of the catalog repository stands on: the session, and a row by its key.

``CatalogRepository`` is made of mixins (stories, ties, items, variations); each is a
``RepositoryPart``, so the getter is written, and typed, once.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, TypeVar

from sqlmodel import Session, SQLModel

from sprite_workbench.web.errors import Missing

T = TypeVar("T", bound=SQLModel)


class RepositoryPart:
    _s: Session

    if TYPE_CHECKING:

        def _flush(self, what: str, name: str = "") -> None:
            """CatalogRepository's: flush, and say a clash by what it was."""
            ...

    def _get(self, model: type[T], key: str, what: str) -> T:
        """The row of ``model`` at ``key``; ``catalog.missing`` (naming ``what``) when there is none."""
        found = self._s.get(model, key)
        if found is None:
            raise Missing("catalog.missing", "no such {what}", what=what)
        return found
