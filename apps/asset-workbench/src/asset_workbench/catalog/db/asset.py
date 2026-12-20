"""Asset types (a user-editable tree) and the assets filed under them."""

from __future__ import annotations

from sqlalchemy import VARCHAR, Column, Float, ForeignKey, Index, Integer
from sqlmodel import Field, SQLModel

from .base import new_id, now


class AssetType(SQLModel, table=True):
    __tablename__ = "asset_types"
    __table_args__ = (Index("ix_asset_types_parent_id", "parent_id"),)

    id: str = Field(default_factory=new_id, sa_column=Column(VARCHAR(8), primary_key=True))
    name: str = Field(sa_column=Column(VARCHAR(64), nullable=False))
    parent_id: str | None = Field(
        default=None,
        sa_column=Column(
            VARCHAR(8), ForeignKey("asset_types.id", ondelete="CASCADE"), nullable=True
        ),
    )
    # What a new asset of this type starts as.
    default_status: str = Field(default="missing", sa_column=Column(VARCHAR(16), nullable=False))
    position: int = Field(default=0, sa_column=Column(Integer, nullable=False))


class Asset(SQLModel, table=True):
    """A prop, item, pickup, UI element, effect ... anything that is not a character or a background."""

    __tablename__ = "assets"
    __table_args__ = (
        Index("ix_assets_type_id", "type_id"),
        Index("ix_assets_source_set", "source_set"),
    )

    id: str = Field(default_factory=new_id, sa_column=Column(VARCHAR(8), primary_key=True))
    name: str = Field(sa_column=Column(VARCHAR(64), nullable=False))
    type_id: str | None = Field(
        default=None,
        sa_column=Column(
            VARCHAR(8), ForeignKey("asset_types.id", ondelete="SET NULL"), nullable=True
        ),
    )
    status: str = Field(default="missing", sa_column=Column(VARCHAR(16), nullable=False))
    priority: str = Field(default="must", sa_column=Column(VARCHAR(8), nullable=False))
    w: int | None = Field(default=None, sa_column=Column(Integer, nullable=True))
    h: int | None = Field(default=None, sa_column=Column(Integer, nullable=True))
    source_kind: str | None = Field(default=None, sa_column=Column(VARCHAR(16), nullable=True))
    source_ref: str | None = Field(default=None, sa_column=Column(VARCHAR(1024), nullable=True))
    # The project a frame-set link's set lives in (its folder's path); null for a library link
    # and for a link by id (a set of this game's, ``source_set``).
    source_project: str | None = Field(default=None, sa_column=Column(VARCHAR(1024), nullable=True))
    # The frame set (``frame_sets.id``) and, optionally, its version a frame-set link names. No
    # foreign key: a removed set's row stays, and a dump restored elsewhere reads as missing.
    source_set: str | None = Field(default=None, sa_column=Column(VARCHAR(8), nullable=True))
    source_version: int | None = Field(default=None, sa_column=Column(Integer, nullable=True))
    artist: str = Field(default="", sa_column=Column(VARCHAR(128), nullable=False))
    license: str = Field(default="", sa_column=Column(VARCHAR(128), nullable=False))
    notes: str = Field(default="", sa_column=Column(VARCHAR(2048), nullable=False))
    # An item (a weapon, an accessory, an outfit): where a hand holds it on its picture, as
    # fractions of its width and height; the slot it usually goes in (an `item_slots` id, no
    # foreign key: the columns were added without rebuilding the table, and removing a slot clears
    # it); whether it is usually attached or drawn in; and whether it is drawn in front of her
    # body or behind it. All null for an asset that is no item.
    grip_x: float | None = Field(default=None, sa_column=Column(Float, nullable=True))
    grip_y: float | None = Field(default=None, sa_column=Column(Float, nullable=True))
    slot_id: str | None = Field(default=None, sa_column=Column(VARCHAR(8), nullable=True))
    usually: str | None = Field(default=None, sa_column=Column(VARCHAR(12), nullable=True))
    layer: str | None = Field(default=None, sa_column=Column(VARCHAR(8), nullable=True))
    created: str = Field(default_factory=now, sa_column=Column(VARCHAR(20), nullable=False))
    updated: str = Field(default_factory=now, sa_column=Column(VARCHAR(20), nullable=False))
