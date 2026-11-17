"""A character's looks and the game's slots: reads and validated writes.

Mixed into ``CatalogRepository`` (it uses the session, ``_get`` and ``_flush`` from there), so the
looks are read with the rest of the catalog in one ``load()`` and saved in the same transaction.
What a look costs (its animations drawn again, or following the base) is ``coverage.py``'s,
worked out from these plain rows.
"""

from __future__ import annotations

import re
from collections import defaultdict
from typing import TYPE_CHECKING, TypeVar

from sqlalchemy import update
from sqlmodel import Session, SQLModel, col, select

from sprite_workbench.web.errors import Invalid, Missing

from .. import vocab
from ..db import Asset, AssetType, Character, CharacterLook, ItemSlot, LookSlot
from ..db.base import now
from .mapper import link_fields, next_position, row

SLUG_MAX = 48
SLOT_NAME_MAX = 48
POINT_MAX = 32
NOTE_MAX = 2048
LOOK_NAME_MAX = 64

T = TypeVar("T", bound=SQLModel)


def look_slug(text: str) -> str:
    """A look's name as its exports carry it (``with the frost staff`` -> ``frost-staff``): lower
    case words joined by ``-``, a leading *with* / *in* / *the* dropped."""
    words = re.findall(r"[a-z0-9]+", str(text).lower())
    while len(words) > 1 and words[0] in ("with", "in", "the", "a", "an", "her", "his"):
        words = words[1:]
    return "-".join(words)[:SLUG_MAX].strip("-")


def _one(value, allowed, what: str):
    if value not in allowed:
        raise Invalid(
            "catalog.not_one_of",
            "{field} must be one of {allowed}",
            field=what,
            allowed=", ".join(map(str, allowed)),
        )
    return value


def _grip(value) -> tuple[float | None, float | None]:
    """A grip point ``{x, y}``, each a fraction of the picture (0 to 1), or none."""
    if value in (None, {}):
        return None, None
    try:
        x, y = float(value["x"]), float(value["y"])
    except (KeyError, TypeError, ValueError):
        raise Invalid(
            "catalog.grip_malformed", "a grip is {{x, y}}, fractions of the picture"
        ) from None
    if not (0 <= x <= 1 and 0 <= y <= 1):
        raise Invalid("catalog.grip_malformed", "a grip is {{x, y}}, fractions of the picture")
    return x, y


def item_row(asset: Asset, **extra) -> dict:
    """An asset as the catalog answers it, its grip folded into one ``{x, y}`` (or null)."""
    data = row(asset, "source", **extra)
    x, y = data.pop("grip_x", None), data.pop("grip_y", None)
    data["grip"] = {"x": x, "y": y} if x is not None and y is not None else None
    return data


class LookRepository:
    """The looks' part of the catalog repository (a mixin; see the module)."""

    _s: Session

    if TYPE_CHECKING:

        def _flush(self, what: str, name: str = "") -> None: ...

    def _got(self, model: type[T], key: str, what: str) -> T:
        """The row of ``model`` at ``key``; ``catalog.missing`` when there is none."""
        found = self._s.get(model, key)
        if found is None:
            raise Missing("catalog.missing", "no such {what}", what=what)
        return found

    # ---- reading ---------------------------------------------------------------------

    def look_rows(self) -> dict:
        """The game's slots and every look, each with what it holds, as ``load()`` adds them."""
        slots = self._s.exec(
            select(ItemSlot).order_by(col(ItemSlot.position), col(ItemSlot.name))
        ).all()
        order = {slot.id: slot.position for slot in slots}
        filled: dict[str, list[dict]] = defaultdict(list)
        for fill in self._s.exec(select(LookSlot)).all():
            filled[fill.look_id].append(row(fill))
        looks = self._s.exec(
            select(CharacterLook).order_by(
                col(CharacterLook.character_id), col(CharacterLook.position)
            )
        ).all()
        return {
            "item_slots": [row(slot) for slot in slots],
            "looks": [
                row(
                    look,
                    "picture",
                    slots=sorted(filled[look.id], key=lambda f: order.get(f["slot_id"], 0)),
                )
                for look in looks
            ],
        }

    # ---- the game's slots ----------------------------------------------------------------

    def save_item_slot(self, data: dict) -> dict:
        creating = not data.get("id")
        item = (
            ItemSlot(name="", position=next_position(self._s.exec(select(ItemSlot)).all()))
            if creating
            else self._got(ItemSlot, data["id"], "slot")
        )
        if "name" in data or creating:
            name = " ".join(str(data.get("name") or "").split())[:SLOT_NAME_MAX]
            if not name:
                raise Invalid("catalog.no_name", "a {what} needs a name", what="slot")
            item.name = name
        if "point" in data:
            item.point = str(data["point"] or "").strip()[:POINT_MAX] or None
        if "layer" in data:
            item.layer = _one(data["layer"], vocab.ITEM_LAYERS, "layer")
        if "drawn_only" in data:
            item.drawn_only = bool(data["drawn_only"])
        if "type_id" in data:
            if data["type_id"]:
                self._got(AssetType, data["type_id"], "asset type")
            item.type_id = data["type_id"] or None
        self._s.add(item)
        self._flush("slot", item.name)
        if item.drawn_only:
            # A slot made drawn-only draws in what it holds from now on.
            self._s.exec(
                update(LookSlot).where(col(LookSlot.slot_id) == item.id).values(how="drawn_in")
            )
        return row(item)

    def remove_item_slot(self, slot_id: str) -> None:
        """The slot goes, with what every look held in it; an item it was usual for keeps none."""
        self._s.delete(self._got(ItemSlot, slot_id, "slot"))
        self._s.exec(update(Asset).where(col(Asset.slot_id) == slot_id).values(slot_id=None))
        self._flush("slot")

    # ---- looks -----------------------------------------------------------------------------

    def _slug_free(self, character_id: str, slug: str, look_id: str | None) -> None:
        taken = self._s.exec(
            select(CharacterLook).where(
                col(CharacterLook.character_id) == character_id, col(CharacterLook.slug) == slug
            )
        ).first()
        if taken is not None and taken.id != look_id:
            raise Invalid(
                "catalog.look_slug_taken",
                "another look of hers is exported as {slug}",
                slug=slug,
            )

    def _look_name(self, data: dict, look: CharacterLook) -> None:
        name = " ".join(str(data.get("name") or "").split())[:LOOK_NAME_MAX]
        if not name:
            raise Invalid("catalog.no_name", "a {what} needs a name", what="look")
        look.name = name

    def _look_slug(self, data: dict, look: CharacterLook, creating: bool) -> None:
        if data.get("slug"):
            slug = look_slug(data["slug"])
        elif creating:
            slug = look_slug(look.name)
        else:
            return
        if not slug:
            raise Invalid(
                "catalog.look_slug_empty", "a look's export name needs a letter or a digit"
            )
        self._slug_free(look.character_id, slug, None if creating else look.id)
        look.slug = slug

    def save_look(self, data: dict) -> dict:
        """Create or update a look; a name alone makes its slug, which then stays unless sent."""
        creating = not data.get("id")
        if creating:
            character = self._got(Character, data.get("character_id") or "", "character")
            look = CharacterLook(
                character_id=character.id,
                name="",
                slug="",
                position=next_position(
                    self._s.exec(
                        select(CharacterLook).where(col(CharacterLook.character_id) == character.id)
                    ).all()
                ),
            )
        else:
            look = self._got(CharacterLook, data["id"], "look")
        if "name" in data or creating:
            self._look_name(data, look)
        self._look_slug(data, look, creating)
        if "note" in data:
            look.note = str(data["note"] or "")[:NOTE_MAX]
        if "picture" in data:
            for key, value in link_fields(data["picture"], "picture").items():
                setattr(look, key, value)
        if data.get("is_default"):
            self._s.exec(
                update(CharacterLook)
                .where(col(CharacterLook.character_id) == look.character_id)
                .values(is_default=False)
            )
        if "is_default" in data:
            look.is_default = bool(data["is_default"])
        look.updated = now()
        self._s.add(look)
        self._flush("look", look.name)
        return {"id": look.id, "slug": look.slug}

    def look_character(self, look_id: str) -> str:
        """The id of the character a look is of."""
        return self._got(CharacterLook, look_id, "look").character_id

    def remove_look(self, look_id: str) -> None:
        """The look goes with what it holds and its own animations; the items stay."""
        self._s.delete(self._got(CharacterLook, look_id, "look"))
        self._flush("look")

    def save_look_slot(self, data: dict) -> dict | None:
        """Fill one of a look's slots with an item, or empty it (no ``asset_id``). How it sits and
        on which side are the item's usual, else the slot's, unless sent."""
        look = self._got(CharacterLook, data.get("look_id") or "", "look")
        slot = self._got(ItemSlot, data.get("slot_id") or "", "slot")
        held = self._s.get(LookSlot, (look.id, slot.id))
        if not data.get("asset_id"):
            if held is not None:
                self._s.delete(held)
                self._flush("slot")
            return None
        item = self._got(Asset, data["asset_id"], "asset")
        if held is None or held.asset_id != item.id:
            held = held or LookSlot(look_id=look.id, slot_id=slot.id, asset_id=item.id)
            held.asset_id = item.id
            held.how = item.usually or "attached"
            held.layer = item.layer or slot.layer
        self._fill(held, data, slot)
        look.updated = now()
        self._s.add(held)
        self._s.add(look)
        self._flush("slot")
        return row(held)

    def _fill(self, held: LookSlot, data: dict, slot: ItemSlot) -> None:
        if "how" in data and data["how"] is not None:
            held.how = _one(data["how"], vocab.ITEM_HOWS, "how")
        if slot.drawn_only:
            if "how" in data and data["how"] == "attached":
                raise Invalid(
                    "catalog.look_slot_drawn_only",
                    "what goes in {slot} is always drawn in, never attached",
                    slot=slot.name,
                )
            held.how = "drawn_in"
        if "layer" in data and data["layer"] is not None:
            held.layer = _one(data["layer"], vocab.ITEM_LAYERS, "layer")
        if "loop_ref" in data:
            ref = str(data["loop_ref"] or "").strip()
            if len(ref) > 40:
                raise Invalid(
                    "catalog.not_entry_id", "{field} is a library entry id", field="loop_ref"
                )
            held.loop_ref = ref or None

    # ---- an item's own fields ---------------------------------------------------------------

    def item_fields(self, item: Asset, data: dict) -> None:
        """The fields an item has on top of an asset's: its grip, usual slot, how and layer."""
        if "grip" in data:
            item.grip_x, item.grip_y = _grip(data["grip"])
        if "slot_id" in data:
            if data["slot_id"]:
                self._got(ItemSlot, data["slot_id"], "slot")
            item.slot_id = data["slot_id"] or None
        if "usually" in data:
            item.usually = (
                None
                if data["usually"] is None
                else _one(data["usually"], vocab.ITEM_HOWS, "usually")
            )
        if "layer" in data:
            item.layer = (
                None if data["layer"] is None else _one(data["layer"], vocab.ITEM_LAYERS, "layer")
            )
