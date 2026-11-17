"""The game's item slots and what each character holds or wears in them: reads and validated
writes.

Mixed into ``CatalogRepository`` (it uses the session, ``_get`` and ``_flush`` from there), so the
items are read with the rest of the catalog in one ``load()`` and saved in the same transaction.
A character's items (a base's or a variation's) are information: what a variation owes in
animations is said by its own rows (``coverage.py``).
"""

from __future__ import annotations

from collections import defaultdict
from typing import TYPE_CHECKING, TypeVar

from sqlalchemy import update
from sqlmodel import Session, SQLModel, col, select

from sprite_workbench.web.errors import Invalid, Missing

from .. import vocab
from ..db import Asset, AssetType, Character, CharacterItem, ItemSlot
from ..db.base import now
from .mapper import next_position, row

SLOT_NAME_MAX = 48
POINT_MAX = 32

T = TypeVar("T", bound=SQLModel)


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


def _held_row(held: CharacterItem) -> dict:
    """An item a character holds, as its ``items`` list says it (without the character's id)."""
    return {key: value for key, value in row(held).items() if key != "character_id"}


class ItemRepository:
    """The items' part of the catalog repository (a mixin; see the module)."""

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

    def item_slot_rows(self) -> list[dict]:
        """The game's slots, in their order."""
        slots = self._s.exec(
            select(ItemSlot).order_by(col(ItemSlot.position), col(ItemSlot.name))
        ).all()
        return [row(slot) for slot in slots]

    def items_by_character(self) -> dict[str, list[dict]]:
        """What each character holds or wears, by its id, each in its slot's order."""
        order = {slot.id: slot.position for slot in self._s.exec(select(ItemSlot)).all()}
        held: dict[str, list[dict]] = defaultdict(list)
        for fill in self._s.exec(select(CharacterItem)).all():
            held[fill.character_id].append(_held_row(fill))
        for fills in held.values():
            fills.sort(key=lambda f: order.get(f["slot_id"], 0))
        return held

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
                update(CharacterItem)
                .where(col(CharacterItem.slot_id) == item.id)
                .values(how="drawn_in")
            )
        return row(item)

    def remove_item_slot(self, slot_id: str) -> None:
        """The slot goes, with what everyone held in it; an item it was usual for keeps none."""
        self._s.delete(self._got(ItemSlot, slot_id, "slot"))
        self._s.exec(update(Asset).where(col(Asset.slot_id) == slot_id).values(slot_id=None))
        self._flush("slot")

    # ---- a character's items ------------------------------------------------------------------

    def save_character_item(self, data: dict) -> dict | None:
        """Fill one of a character's slots with an item, or empty it (no ``asset_id``). How it sits
        and on which side are the item's usual, else the slot's, unless sent."""
        character = self._got(Character, data.get("character_id") or "", "character")
        slot = self._got(ItemSlot, data.get("slot_id") or "", "slot")
        held = self._s.get(CharacterItem, (character.id, slot.id))
        if not data.get("asset_id"):
            if held is not None:
                self._s.delete(held)
                self._flush("slot")
            return None
        item = self._got(Asset, data["asset_id"], "asset")
        if held is None or held.asset_id != item.id:
            held = held or CharacterItem(
                character_id=character.id, slot_id=slot.id, asset_id=item.id
            )
            held.asset_id = item.id
            held.how = item.usually or "attached"
            held.layer = item.layer or slot.layer
        self._fill(held, data, slot)
        character.updated = now()
        self._s.add(held)
        self._s.add(character)
        self._flush("slot")
        return _held_row(held)

    def _fill(self, held: CharacterItem, data: dict, slot: ItemSlot) -> None:
        if "how" in data and data["how"] is not None:
            held.how = _one(data["how"], vocab.ITEM_HOWS, "how")
        if slot.drawn_only:
            if "how" in data and data["how"] == "attached":
                raise Invalid(
                    "catalog.item_drawn_only",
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
