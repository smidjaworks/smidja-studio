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


def folded_name(name: str) -> str:
    """A character's name as two are told apart: spaces folded, any case, as long as a name is
    kept."""
    return " ".join(name.split())[:VARIATION_NAME_MAX].casefold()


class VariationRepository(RepositoryPart):
    """The variations' part of the catalog repository (a mixin; see the module)."""

    if TYPE_CHECKING:

        def _flush(self, what: str, name: str = "") -> None: ...

    def refuse_name_taken(self, name: str, variant_of: str | None, own_id: str = "") -> None:
        """Refused (``catalog.name_taken``) when a base character, or for a variation one of its
        base ``variant_of``'s variations, other than ``own_id`` is called ``name`` already: two
        names are the same under ``folded_name``. A variation may share a name with another
        base's variation, or with a base."""
        family = col(Character.variant_of)
        where = family.is_(None) if variant_of is None else family == variant_of
        wanted = folded_name(name)
        for held in self._s.exec(select(Character).where(where)):
            if held.id != own_id and folded_name(held.name) == wanted:
                raise Invalid(
                    "catalog.name_taken",
                    "there is already a {what} named {name!r}",
                    what="variation" if variant_of else "character",
                    name=name,
                )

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
        self.refuse_name_taken(name, base.id)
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
            for key, value in link_fields(portrait, "portrait", self._sets).items():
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
