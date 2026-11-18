"""The game's item slots and what each character holds or wears in them: reads and validated
writes.

Mixed into ``CatalogRepository`` (it uses the session, ``_get`` and ``_flush`` from there), so the
items are read with the rest of the catalog in one ``load()`` and saved in the same transaction.
A character's items (a base's or a variation's) are information: what a variation owes in
animations is said by its own rows (``coverage.py``).
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Collection
from typing import TYPE_CHECKING, TypedDict, cast

from sqlalchemy import update
from sqlmodel import col, select

from sprite_workbench.web.errors import Invalid

from .. import vocab
from ..db import Asset, AssetType, Character, CharacterItem, ItemSlot
from ..db.base import now
from .mapper import LinkRow, next_position, row
from .part import RepositoryPart

SLOT_NAME_MAX = 48
POINT_MAX = 32


class GripRow(TypedDict):
    x: float
    y: float


class ItemRow(TypedDict):
    """An asset as the catalog answers it (an item is an asset in a slot), its tags with it."""

    id: str
    name: str
    type_id: str | None
    status: str
    priority: str
    w: int | None
    h: int | None
    source: LinkRow | None
    artist: str
    license: str
    notes: str
    grip: GripRow | None
    slot_id: str | None
    usually: str | None
    layer: str | None
    created: str
    updated: str
    tags: list[str]


class ItemSlotRow(TypedDict):
    id: str
    name: str
    point: str | None
    layer: str
    drawn_only: bool
    type_id: str | None
    position: int


class HeldRow(TypedDict):
    """An item a character holds, in its ``items`` list (without the character's id)."""

    slot_id: str
    asset_id: str
    how: str
    layer: str
    loop_ref: str | None


class ItemSlotSent(TypedDict, total=False):
    """What a slot's save sends: only what changes."""

    id: str | None
    name: str | None
    point: str | None
    layer: str | None
    drawn_only: bool | None
    type_id: str | None


class HeldSent(TypedDict, total=False):
    """What a character's item's save sends; no ``asset_id`` empties the slot."""

    character_id: str
    slot_id: str
    asset_id: str | None
    how: str | None
    layer: str | None
    loop_ref: str | None


class ItemFieldsSent(TypedDict, total=False):
    """An item's own fields, of what an asset's save sends."""

    grip: object
    slot_id: str | None
    usually: str | None
    layer: str | None


def _one(value: object, allowed: Collection[str], what: str) -> str:
    if value not in allowed:
        raise Invalid(
            "catalog.not_one_of",
            "{field} must be one of {allowed}",
            field=what,
            allowed=", ".join(map(str, allowed)),
        )
    return cast(str, value)


def _fraction(value: object) -> float:
    if isinstance(value, (int, float, str)):
        return float(value)
    raise TypeError(value)


def _grip(value: object) -> tuple[float | None, float | None]:
    """A grip point ``{x, y}``, each a fraction of the picture (0 to 1), or none."""
    if value in (None, {}):
        return None, None
    point = cast("dict[str, object]", value) if isinstance(value, dict) else {}
    try:
        x, y = _fraction(point["x"]), _fraction(point["y"])
    except (KeyError, TypeError, ValueError):
        raise Invalid(
            "catalog.grip_malformed", "a grip is {{x, y}}, fractions of the picture"
        ) from None
    if not (0 <= x <= 1 and 0 <= y <= 1):
        raise Invalid("catalog.grip_malformed", "a grip is {{x, y}}, fractions of the picture")
    return x, y


def item_row(asset: Asset, tags: list[str]) -> ItemRow:
    """An asset as the catalog answers it, its grip folded into one ``{x, y}`` (or null)."""
    data = row(asset, "source", tags=tags)
    x, y = data.pop("grip_x", None), data.pop("grip_y", None)
    data["grip"] = {"x": x, "y": y} if x is not None and y is not None else None
    return cast(ItemRow, data)


def _held_row(held: CharacterItem) -> HeldRow:
    """An item a character holds, as its ``items`` list says it (without the character's id)."""
    return {
        "slot_id": held.slot_id,
        "asset_id": held.asset_id,
        "how": held.how,
        "layer": held.layer,
        "loop_ref": held.loop_ref,
    }


def _slot_row(slot: ItemSlot) -> ItemSlotRow:
    return {
        "id": slot.id,
        "name": slot.name,
        "point": slot.point,
        "layer": slot.layer,
        "drawn_only": slot.drawn_only,
        "type_id": slot.type_id,
        "position": slot.position,
    }


class ItemRepository(RepositoryPart):
    """The items' part of the catalog repository (a mixin; see the module)."""

    if TYPE_CHECKING:

        def _flush(self, what: str, name: str = "") -> None: ...

    # ---- reading ---------------------------------------------------------------------

    def item_slot_rows(self) -> list[ItemSlotRow]:
        """The game's slots, in their order."""
        slots = self._s.exec(
            select(ItemSlot).order_by(col(ItemSlot.position), col(ItemSlot.name))
        ).all()
        return [_slot_row(slot) for slot in slots]

    def items_by_character(self) -> dict[str, list[HeldRow]]:
        """What each character holds or wears, by its id, each in its slot's order."""
        order = {slot.id: slot.position for slot in self._s.exec(select(ItemSlot)).all()}
        held: dict[str, list[HeldRow]] = defaultdict(list)
        for fill in self._s.exec(select(CharacterItem)).all():
            held[fill.character_id].append(_held_row(fill))
        for fills in held.values():
            fills.sort(key=lambda f: order.get(f["slot_id"], 0))
        return held

    # ---- the game's slots ----------------------------------------------------------------

    def save_item_slot(self, data: ItemSlotSent) -> ItemSlotRow:
        creating = not data.get("id")
        item = (
            ItemSlot(name="", position=next_position(self._s.exec(select(ItemSlot)).all()))
            if creating
            else self._get(ItemSlot, data.get("id") or "", "slot")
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
                self._get(AssetType, data["type_id"], "asset type")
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
        return _slot_row(item)

    def remove_item_slot(self, slot_id: str) -> None:
        """The slot goes, with what everyone held in it; an item it was usual for keeps none."""
        self._s.delete(self._get(ItemSlot, slot_id, "slot"))
        self._s.exec(update(Asset).where(col(Asset.slot_id) == slot_id).values(slot_id=None))
        self._flush("slot")

    # ---- a character's items ------------------------------------------------------------------

    def save_character_item(self, data: HeldSent) -> HeldRow | None:
        """Fill one of a character's slots with an item, or empty it (no ``asset_id``). How it sits
        and on which side are the item's usual, else the slot's, unless sent."""
        character = self._get(Character, data.get("character_id") or "", "character")
        slot = self._get(ItemSlot, data.get("slot_id") or "", "slot")
        held = self._s.get(CharacterItem, (character.id, slot.id))
        if not data.get("asset_id"):
            if held is not None:
                self._s.delete(held)
                self._flush("slot")
            return None
        item = self._get(Asset, data.get("asset_id") or "", "asset")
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

    def _fill(self, held: CharacterItem, data: HeldSent, slot: ItemSlot) -> None:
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

    def item_fields(self, item: Asset, data: ItemFieldsSent) -> None:
        """The fields an item has on top of an asset's: its grip, usual slot, how and layer."""
        if "grip" in data:
            item.grip_x, item.grip_y = _grip(data["grip"])
        if "slot_id" in data:
            if data["slot_id"]:
                self._get(ItemSlot, data["slot_id"], "slot")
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
