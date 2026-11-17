"""A character's looks: the same character holding or wearing other things, and the game's slots
those things go in.

A look shares the character's body and animations; a variant (``variant_of``) is a character of
its own. Each filled slot of a look holds one item (an asset) either *attached* (drawn over every
animation at the point the slot rides, no new frames) or *drawn in* (the look's own animations are
drawn again: they are ``animations`` rows with its ``look_id``).
"""

from __future__ import annotations

from sqlalchemy import VARCHAR, Boolean, CheckConstraint, Column, ForeignKey, Index, Integer
from sqlmodel import Field, SQLModel, UniqueConstraint

from .base import new_id, now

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


class CharacterLook(SQLModel, table=True):
    """One look of a character: a name, the slug its exports are named with (``walk@frost-staff``),
    whether the game starts her in it, a picture (a link, as a portrait is) and a note."""

    __tablename__ = "character_looks"  # pyright: ignore[reportAssignmentType]
    __table_args__ = (
        UniqueConstraint("character_id", "slug", name="uq_character_looks_slug"),
        Index("ix_character_looks_character_id", "character_id"),
    )

    id: str = Field(default_factory=new_id, sa_column=Column(VARCHAR(8), primary_key=True))
    character_id: str = Field(
        sa_column=Column(
            VARCHAR(8), ForeignKey("characters.id", ondelete="CASCADE"), nullable=False
        )
    )
    name: str = Field(sa_column=Column(VARCHAR(64), nullable=False))
    slug: str = Field(sa_column=Column(VARCHAR(48), nullable=False))
    is_default: bool = Field(default=False, sa_column=Column(Boolean, nullable=False))
    picture_kind: str | None = Field(default=None, sa_column=Column(VARCHAR(16), nullable=True))
    picture_ref: str | None = Field(default=None, sa_column=Column(VARCHAR(1024), nullable=True))
    picture_project: str | None = Field(
        default=None, sa_column=Column(VARCHAR(1024), nullable=True)
    )
    note: str = Field(default="", sa_column=Column(VARCHAR(2048), nullable=False))
    position: int = Field(default=0, sa_column=Column(Integer, nullable=False))
    created: str = Field(default_factory=now, sa_column=Column(VARCHAR(20), nullable=False))
    updated: str = Field(default_factory=now, sa_column=Column(VARCHAR(20), nullable=False))


class LookSlot(SQLModel, table=True):
    """What a look holds or wears in one slot: one item (an asset), attached or drawn in, in front
    of her body or behind it, and the item's own short loop (a cape's flutter: a library sheet or
    animation) played wherever it is attached. The item removed takes the slot's filling with it."""

    __tablename__ = "look_slots"  # pyright: ignore[reportAssignmentType]
    __table_args__ = (
        CheckConstraint("how IN ('attached', 'drawn_in')", name="how"),
        CheckConstraint("layer IN ('front', 'behind')", name="layer"),
        Index("ix_look_slots_asset_id", "asset_id"),
    )

    look_id: str = Field(
        sa_column=Column(
            VARCHAR(8),
            ForeignKey("character_looks.id", ondelete="CASCADE"),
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
