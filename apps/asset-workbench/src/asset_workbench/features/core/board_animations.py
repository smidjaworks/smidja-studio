"""A sheet's animation put into a catalog character's animation slot, and taken out of it: the
agent tools ``assign_animation`` and ``unassign_animation`` (``board_tools/sprites.py``), as the
catalog's assign dialog and its slot's remove do them (``features/catalog/catalog_assign.py``,
``POST /catalog/animations/assign`` and ``/remove``). An animation type the game has not is made
first when asked (``POST /catalog/anim-types/save``).

Each works over the session it is given, as ``board_catalog`` does; ``board_tools.Live`` opens it.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import NotRequired, TypedDict, cast

from sqlmodel import Session, select

from sprite_workbench.web.errors import Missing

from ...catalog.db import Animation
from ...catalog.repository import CatalogRepository
from ...services.gallery_service import GalleryService
from ..catalog import catalog_assign
from ..catalog.catalog_service import CatalogService
from .board_catalog import anim_type_named


class NewAnimType(TypedDict, total=False):
    """An animation type made when the game has none of the name: how it is filed and played."""

    category: str
    loops: bool
    fps: int


class AssignSent(TypedDict):
    library_id: str
    character_id: str
    anim_type: str
    animation: NotRequired[str]
    directions: NotRequired[list[str]]
    replace: NotRequired[bool]
    create: NotRequired[NewAnimType]


class Slot(TypedDict):
    id: str
    direction: str


class Assigned(TypedDict):
    character_id: str
    anim_type: str
    anim_type_id: str
    created_type: bool
    library_id: str
    animation: str | None
    slots: list[Slot]


class Unassigned(TypedDict):
    character_id: str
    anim_type: str
    anim_type_id: str
    removed: list[Slot]


def _slot(row: object) -> Slot:
    held = cast("dict[str, object]", row)
    return {"id": str(held.get("id") or ""), "direction": str(held.get("direction") or "")}


def _type_of(
    session: Session, service: CatalogService, said: str, create: NewAnimType | None
) -> tuple[str, str, bool]:
    """The animation type ``said`` names (id, name, whether it was made now): made as ``create``
    says when the game has none of the name; ``catalog.missing`` when it has none and none is
    to be made."""
    found = anim_type_named(session, said)
    if found is not None:
        return found.id, found.name, False
    if create is None:
        raise Missing("catalog.missing", "no such {what}", what="animation type")
    made = service.save_anim_type({"name": said, **create})
    return str(made["id"]), str(made["name"]), True


def _animation_of(gallery: GalleryService, library_id: str, asked: str | None) -> str | None:
    """The sheet's animation the slot is: the one asked, else a sheet's first; None for an
    animation file, which is one by itself."""
    if asked:
        return asked
    entry = gallery.require(library_id)
    if entry.get("kind") != "sheet":
        return None
    named = catalog_assign.sheet_animations(entry)
    return str(named[0]["name"]) if named else None


def assigned(session: Session, gallery: GalleryService, sent: AssignSent) -> Assigned:
    """The library sheet (or animation file) ``sent["library_id"]`` as the character's animation
    of the type ``sent["anim_type"]``, for the directions named (the one slot of a character
    seen from one side when none are). A slot pointing at another file is refused
    (``catalog.slot_taken``) unless ``replace``."""
    service = CatalogService(CatalogRepository(session))
    type_id, type_name, created = _type_of(session, service, sent["anim_type"], sent.get("create"))
    animation = _animation_of(gallery, sent["library_id"], sent.get("animation"))
    rows = catalog_assign.assign(
        service,
        gallery,
        {
            "entry_id": sent["library_id"],
            "character_id": sent["character_id"],
            "anim_type_id": type_id,
            "directions": sent.get("directions") or None,
            "animation": animation,
            "replace": bool(sent.get("replace")),
        },
    )
    return {
        "character_id": sent["character_id"],
        "anim_type": type_name,
        "anim_type_id": type_id,
        "created_type": created,
        "library_id": sent["library_id"],
        "animation": animation,
        "slots": [_slot(row) for row in rows],
    }


def unassigned(
    session: Session, character_id: str, anim_type: str, directions: Sequence[str]
) -> Unassigned:
    """The character's slots of the animation type ``anim_type`` taken out (only the
    ``directions`` named, when some are); ``animation.not_assigned`` when it has none."""
    found = anim_type_named(session, anim_type)
    if found is None:
        raise Missing("catalog.missing", "no such {what}", what="animation type")
    rows = session.exec(
        select(Animation).where(
            Animation.character_id == character_id, Animation.anim_type_id == found.id
        )
    ).all()
    chosen = [row for row in rows if not directions or row.direction in directions]
    if not chosen:
        raise Missing(
            "animation.not_assigned",
            "the character has no {anim_type} animation to take out",
            anim_type=found.name,
        )
    service = CatalogService(CatalogRepository(session))
    removed: list[Slot] = []
    for row in chosen:
        removed.append({"id": row.id, "direction": row.direction or ""})
        service.remove_animation(row.id)
    return {
        "character_id": character_id,
        "anim_type": found.name,
        "anim_type_id": found.id,
        "removed": removed,
    }
