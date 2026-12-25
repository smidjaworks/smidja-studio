"""What every part of the catalog repository stands on: the session, and a row by its key.

``CatalogRepository`` is made of mixins (stories, ties, items, variations); each is a
``RepositoryPart``, so the getter is written, and typed, once.
"""

from __future__ import annotations

from collections.abc import Collection
from typing import TYPE_CHECKING, TypeVar, cast

from sqlalchemy import ColumnElement, Text, func
from sqlmodel import Session, SQLModel

from sprite_workbench.web.errors import Invalid, Missing

from .framesets import SetLinks
from .mapper import link_fields

T = TypeVar("T", bound=SQLModel)
V = TypeVar("V")


def folded(value: object) -> ColumnElement[str]:
    """A column in one case, whatever its letters: what a search's word, folded in Python, is
    compared with (``fold``, ``catalog/db/database.py``)."""
    return func.fold(value, type_=Text)


def one_of(value: object, allowed: Collection[V], what: str) -> V:
    """``value`` when it is one of ``allowed``; ``catalog.not_one_of`` naming ``what`` otherwise."""
    if value not in allowed:
        raise Invalid(
            "catalog.not_one_of",
            "{field} must be one of {allowed}",
            field=what,
            allowed=", ".join(map(str, allowed)),
        )
    return cast(V, value)


class RepositoryPart:
    _s: Session

    if TYPE_CHECKING:

        def _flush(self, what: str, name: str = "") -> None:
            """CatalogRepository's: flush, and say a clash by what it was."""
            ...

    @property
    def _sets(self) -> SetLinks:
        """The game's frame sets, for links to them: read once per repository."""
        held = self.__dict__.get("_set_links")
        if held is None:
            held = self.__dict__["_set_links"] = SetLinks(self._s)
        return held

    def _set_link(self, item: SQLModel, prefix: str, link: object) -> None:
        """Write ``link`` in ``item``'s five ``prefix`` columns. A character's own set is claimed
        by the caller, once the character's row is in the table."""
        for key, value in link_fields(link, prefix, self._sets).items():
            setattr(item, key, value)

    def _get(self, model: type[T], key: str, what: str) -> T:
        """The row of ``model`` at ``key``; ``catalog.missing`` (naming ``what``) when there is none."""
        found = self._s.get(model, key)
        if found is None:
            raise Missing("catalog.missing", "no such {what}", what=what)
        return found
