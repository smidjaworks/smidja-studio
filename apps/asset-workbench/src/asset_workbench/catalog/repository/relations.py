"""Ties between characters: read with the rest of the catalog, saved and removed one at a time.

Mixed into ``CatalogRepository`` (over its session, in the same transaction), as the
story is. A tie reads "from is to's label"; one per ordered pair, and a tie both ways is also the
only one of its reverse pair, which no constraint can say, so it is checked here.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import TypedDict, TypeVar

from sqlmodel import Session, SQLModel, col, select

from sprite_workbench.web.errors import Exists, Invalid, Missing

from ..db import Character, CharacterRelation
from ..db.base import now
from ..db.character import RELATION_KINDS

MAX_LABEL = 80
MAX_NOTE = 4000

M = TypeVar("M", bound=SQLModel)


class RelationRow(TypedDict):
    id: str
    from_id: str
    to_id: str
    kind: str
    label: str
    mutual: bool
    note: str
    created: str
    updated: str


def relation_row(item: CharacterRelation) -> RelationRow:
    return {
        "id": item.id,
        "from_id": item.from_id,
        "to_id": item.to_id,
        "kind": item.kind,
        "label": item.label,
        "mutual": bool(item.mutual),
        "note": item.note,
        "created": item.created,
        "updated": item.updated,
    }


def _words(data: Mapping[str, object], key: str, most: int, what: str) -> str:
    value = str(data.get(key) or "").strip()
    if len(value) > most:
        raise Invalid(
            "relation.too_long", "{what} is at most {max} characters", what=what, max=most
        )
    return value


def _kind(value: object) -> str:
    if value not in RELATION_KINDS:
        raise Invalid(
            "relation.kind_unknown",
            "a tie's kind is one of {allowed}",
            allowed=", ".join(RELATION_KINDS),
        )
    return str(value)


def _found(session: Session, model: type[M], key: str, what: str) -> M:
    found = session.get(model, key)
    if found is None:
        raise Missing("catalog.missing", "no such {what}", what=what)
    return found


class RelationRepository:
    """The ties' part of the catalog repository (a mixin; see the module)."""

    _s: Session

    def relation_rows(self) -> list[RelationRow]:
        """Every tie, in the order they were made."""
        found = self._s.exec(
            select(CharacterRelation).order_by(
                col(CharacterRelation.created), col(CharacterRelation.id)
            )
        ).all()
        return [relation_row(item) for item in found]

    def _between(self, from_id: str, to_id: str) -> CharacterRelation | None:
        return self._s.exec(
            select(CharacterRelation).where(
                CharacterRelation.from_id == from_id, CharacterRelation.to_id == to_id
            )
        ).first()

    def _check_pair(self, item: CharacterRelation) -> None:
        """No self-tie, no second tie the same way, and none at all beside a tie both ways."""
        if item.from_id == item.to_id:
            raise Invalid("relation.same_ends", "a character cannot be tied to itself")
        ends: list[Character] = [
            _found(self._s, Character, item.from_id, "character"),
            _found(self._s, Character, item.to_id, "character"),
        ]
        same = self._between(item.from_id, item.to_id)
        back = self._between(item.to_id, item.from_id)
        taken = (same is not None and same.id != item.id) or (
            back is not None and back.id != item.id and (back.mutual or item.mutual)
        )
        if taken:
            raise Exists(
                "relation.exists",
                "{from_name} and {to_name} already have a tie; change that one",
                from_name=ends[0].name,
                to_name=ends[1].name,
            )

    def _relation_to_save(self, data: Mapping[str, object]) -> CharacterRelation:
        if data.get("id"):
            item = _found(self._s, CharacterRelation, str(data["id"]), "tie")
            item.from_id = str(data.get("from_id") or item.from_id)
            item.to_id = str(data.get("to_id") or item.to_id)
            return item
        if not data.get("from_id") or not data.get("to_id") or not data.get("kind"):
            raise Invalid("relation.incomplete", "a new tie needs both characters and a kind")
        return CharacterRelation(from_id=str(data["from_id"]), to_id=str(data["to_id"]))

    def save_character_relation(self, data: Mapping[str, object]) -> RelationRow:
        """Make a tie (``from_id``, ``to_id``, ``kind`` needed) or change one by its ``id``,
        keeping what ``data`` leaves out; the ends sent swapped turn it round."""
        item = self._relation_to_save(data)
        if "kind" in data:
            item.kind = _kind(data["kind"])
        if "label" in data:
            item.label = _words(data, "label", MAX_LABEL, "the label")
        if "note" in data:
            item.note = _words(data, "note", MAX_NOTE, "the note")
        if "mutual" in data:
            item.mutual = bool(data["mutual"])
        self._check_pair(item)
        item.updated = now()
        self._s.add(item)
        self._s.flush()
        return relation_row(item)

    def tie_of(self, from_id: str, to_id: str, both_ways: bool = False) -> CharacterRelation | None:
        """The tie from ``from_id`` to ``to_id``, else the one back when either holds both ways
        (the one a tie both ways between the two would collide with)."""
        back = self._between(to_id, from_id)
        if back is not None and not (back.mutual or both_ways):
            back = None
        return self._between(from_id, to_id) or back

    def remove_character_relation(self, relation_id: str) -> None:
        self._s.delete(_found(self._s, CharacterRelation, relation_id, "tie"))
        self._s.flush()
