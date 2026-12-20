"""The game's item slots, and what each character holds or wears in them.

Any character, a base or one of its variations (``variant_of``), fills a slot with one item (an
asset), either *attached* (drawn over every animation at the point the slot rides) or *drawn in*
(drawn into its own pictures). What a variation owes in animations is said by its own rows, not by
its items (``catalog/coverage.py``).
"""

from __future__ import annotations

from sqlalchemy import VARCHAR, Boolean, CheckConstraint, Column, ForeignKey, Index, Integer
from sqlmodel import Field, SQLModel, UniqueConstraint

from .base import new_id

HOWS = ("attached", "drawn_in")
LAYERS = ("front", "behind")


class ItemSlot(SQLModel, table=True):
    """One of the game's slots (main hand, head, shoulders, ...): the point it rides, the layer an
    item in it is drawn on, and the asset type its items are usually filed under. A slot that is
    ``drawn_only`` (an outfit) rides no point: what goes in it is always drawn in."""

    __tablename__ = "item_slots"  # pyright: ignore[reportAssignmentType]
    __table_args__ = (
        CheckConstraint("layer IN ('front', 'behind')", name="layer"),
        UniqueConstraint("name", name="uq_item_slots_name"),
        Index("ix_item_slots_type_id", "type_id"),
    )

    id: str = Field(default_factory=new_id, sa_column=Column(VARCHAR(8), primary_key=True))
    name: str = Field(sa_column=Column(VARCHAR(48), nullable=False))
    # The point of the base animations it rides (edit's anchors: hand, head, ...); null: none.
    point: str | None = Field(default=None, sa_column=Column(VARCHAR(32), nullable=True))
    layer: str = Field(default="front", sa_column=Column(VARCHAR(8), nullable=False))
    drawn_only: bool = Field(default=False, sa_column=Column(Boolean, nullable=False))
    type_id: str | None = Field(
        default=None,
        sa_column=Column(
            VARCHAR(8), ForeignKey("asset_types.id", ondelete="SET NULL"), nullable=True
        ),
    )
    position: int = Field(default=0, sa_column=Column(Integer, nullable=False))


class CharacterItem(SQLModel, table=True):
    """What a character (a base or one of its variations) holds or wears in one slot: one item
    (an asset), attached or drawn in, in front of its body or behind it, and the item's own short
    loop (a cape's flutter: a library sheet or animation) played wherever it is attached. ``how``
    says how the item sits on its picture; it decides nothing about the animations it owes (a
    variation owns, follows or does not need each of its base's). The item removed takes the
    slot's filling with it."""

    __tablename__ = "character_items"  # pyright: ignore[reportAssignmentType]
    __table_args__ = (
        CheckConstraint("how IN ('attached', 'drawn_in')", name="how"),
        CheckConstraint("layer IN ('front', 'behind')", name="layer"),
        Index("ix_character_items_asset_id", "asset_id"),
        Index("ix_character_items_slot_id", "slot_id"),
    )

    character_id: str = Field(
        sa_column=Column(
            VARCHAR(8),
            ForeignKey("characters.id", ondelete="CASCADE"),
            primary_key=True,
        )
    )
    slot_id: str = Field(
        sa_column=Column(
            VARCHAR(8), ForeignKey("item_slots.id", ondelete="CASCADE"), primary_key=True
        )
    )
    asset_id: str = Field(
        sa_column=Column(VARCHAR(8), ForeignKey("assets.id", ondelete="CASCADE"), nullable=False)
    )
    how: str = Field(default="attached", sa_column=Column(VARCHAR(12), nullable=False))
    layer: str = Field(default="front", sa_column=Column(VARCHAR(8), nullable=False))
    loop_ref: str | None = Field(default=None, sa_column=Column(VARCHAR(40), nullable=True))
