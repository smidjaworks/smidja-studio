"""A character's variations: making one, keeping what a family shares the same, and a dump from
before variations read as one.

Mixed into ``CatalogRepository`` (it uses the session, ``_get`` and ``_flush`` from there). A
variation is a character whose ``variant_of`` is its base; it shares the base's role, directions
and template (kept equal here: saving the base saves them on its variations, and a variation's own
are taken from its base), and owns, follows or does not need each of the base's animations
(``coverage.py``).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, TypedDict

from sqlmodel import col, select

from sprite_workbench.web.errors import Invalid, Missing

from .. import vocab
from ..db import Animation, AnimType, Character
from ..db.base import new_id, now
from ..db.character import VARIATION_NAME_MAX
from .mapper import link_fields
from .part import RepositoryPart

# What a family keeps the same on every one of its characters.
SHARED = ("role", "directions", "template_id")

# A dump's tables, each a list of rows, as read from JSON.
Tables = dict[str, list[dict[str, object]]]


class VariationSent(TypedDict, total=False):
    """What making a variation sends: its base, its name, what it owns, its portrait."""

    base_id: str
    name: str
    own: list[str]
    portrait: dict[str, object] | None


class NewVariation(TypedDict):
    """A variation just made: whose it is and the animation types it owns."""

    id: str
    name: str
    variant_of: str
    own: list[str]


def refused_of_variation() -> Invalid:
    """The refusal of a variation of a variation: a family is a base and its variations."""
    return Invalid(
        "catalog.variation_of_variation",
        "a variation of a variation is not kept: point at the original",
    )


class VariationRepository(RepositoryPart):
    """The variations' part of the catalog repository (a mixin; see the module)."""

    if TYPE_CHECKING:

        def _flush(self, what: str, name: str = "") -> None: ...

    def variations_of(self, base_id: str) -> list[Character]:
        return list(
            self._s.exec(select(Character).where(col(Character.variant_of) == base_id)).all()
        )

    def shared_from_base(self, data: dict[str, object], variant_of: str | None) -> None:
        """A variation's role, directions and template are its base's, whatever was sent."""
        base = self._s.get(Character, variant_of) if variant_of else None
        if base is not None:
            for key in SHARED:
                data[key] = getattr(base, key)

    def share_with_variations(self, base: Character) -> None:
        """The base's role, directions and template, set on each of its variations."""
        for variation in self.variations_of(base.id):
            if any(getattr(variation, key) != getattr(base, key) for key in SHARED):
                for key in SHARED:
                    setattr(variation, key, getattr(base, key))
                variation.updated = now()
                self._s.add(variation)
        self._s.flush()

    def make_variation(self, data: VariationSent) -> NewVariation:
        """A new variation of ``base_id``: its name, its portrait when sent, and planned rows in
        every direction for each animation type of ``own`` (the rest it follows)."""
        base = self._s.get(Character, data.get("base_id") or "")
        if base is None:
            raise Missing("catalog.missing", "no such {what}", what="character")
        if base.variant_of:
            raise refused_of_variation()
        name = " ".join(str(data.get("name") or "").split())[:VARIATION_NAME_MAX]
        if not name:
            raise Invalid("catalog.no_name", "a {what} needs a name", what="variation")
        own = list(dict.fromkeys(data.get("own") or []))
        for type_id in own:
            if self._s.get(AnimType, type_id) is None:
                raise Missing("catalog.missing", "no such {what}", what="animation type")
        made = Character(
            id=new_id(),
            name=name,
            variant_of=base.id,
            **{key: getattr(base, key) for key in SHARED},
        )
        if portrait := data.get("portrait"):
            for key, value in link_fields(portrait, "portrait").items():
                setattr(made, key, value)
        self._s.add(made)
        self._flush("character", name)
        for type_id in own:
            for direction in vocab.directions_of(base.directions):
                self._s.add(
                    Animation(
                        character_id=made.id,
                        anim_type_id=type_id,
                        direction=direction,
                        status="planned",
                    )
                )
        self._flush("animation")
        return {"id": made.id, "name": made.name, "variant_of": base.id, "own": own}


def looks_as_variations(tables: Tables) -> Tables:
    """A dump from before variations (revision 0027's looks), its looks made variations: each a
    character of its base's role, directions and template, its slots that character's items, its
    own animations that character's. An animation's ``look_id`` is left out either way."""
    looks = tables.get("character_looks") or []
    characters = {c.get("id"): c for c in tables.get("characters") or []}
    made: list[dict[str, object]] = []
    ids: dict[object, str] = {}
    for look in looks:
        base = characters.get(look.get("character_id")) or {}
        ids[look["id"]] = new_id()
        made.append(
            {
                "id": ids[look["id"]],
                "name": look.get("name") or "look",
                "variant_of": look.get("character_id"),
                **{key: base.get(key) for key in SHARED if key in base},
                "portrait_kind": look.get("picture_kind"),
                "portrait_ref": look.get("picture_ref"),
                "portrait_project": look.get("picture_project"),
                "notes": look.get("note") or "",
            }
        )
    items = [
        {
            "character_id": ids[slot["look_id"]],
            **{k: v for k, v in slot.items() if k != "look_id"},
        }
        for slot in tables.get("look_slots") or []
        if slot.get("look_id") in ids
    ]
    animations: list[dict[str, object]] = []
    for animation in tables.get("animations") or []:
        look_id = animation.get("look_id")
        kept = {k: v for k, v in animation.items() if k != "look_id"}
        if look_id:
            if look_id not in ids:
                continue
            kept["character_id"] = ids[look_id]
        animations.append(kept)
    rest = {k: v for k, v in tables.items() if k not in ("character_looks", "look_slots")}
    return {
        **rest,
        "characters": [*(tables.get("characters") or []), *made],
        "character_items": [*(tables.get("character_items") or []), *items],
        "animations": animations,
    }
