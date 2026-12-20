"""Areas (levels, biomes), the layer presets applied to them, and their backgrounds."""

from __future__ import annotations

from sqlalchemy import VARCHAR, Boolean, Column, Float, ForeignKey, Index, Integer
from sqlmodel import Field, SQLModel, UniqueConstraint

from .base import new_id, now


class Area(SQLModel, table=True):
    __tablename__ = "areas"
    __table_args__ = (UniqueConstraint("name", name="uq_areas_name"),)

    id: str = Field(default_factory=new_id, sa_column=Column(VARCHAR(8), primary_key=True))
    name: str = Field(sa_column=Column(VARCHAR(64), nullable=False))
    kind: str = Field(default="level", sa_column=Column(VARCHAR(16), nullable=False))
    notes: str = Field(default="", sa_column=Column(VARCHAR(2048), nullable=False))
    position: int = Field(default=0, sa_column=Column(Integer, nullable=False))


class LayerPreset(SQLModel, table=True):
    """A named set of layers ("Parallax forest"); applying it makes one row per layer."""

    __tablename__ = "layer_presets"
    __table_args__ = (UniqueConstraint("name", name="uq_layer_presets_name"),)

    id: str = Field(default_factory=new_id, sa_column=Column(VARCHAR(8), primary_key=True))
    name: str = Field(sa_column=Column(VARCHAR(64), nullable=False))


class LayerPresetLayer(SQLModel, table=True):
    __tablename__ = "layer_preset_layers"
    __table_args__ = (Index("ix_layer_preset_layers_preset_id", "preset_id"),)

    id: str = Field(default_factory=new_id, sa_column=Column(VARCHAR(8), primary_key=True))
    preset_id: str = Field(
        sa_column=Column(
            VARCHAR(8),
            ForeignKey("layer_presets.id", ondelete="CASCADE"),
            nullable=False,
        )
    )
    name: str = Field(sa_column=Column(VARCHAR(64), nullable=False))
    type: str = Field(default="parallax", sa_column=Column(VARCHAR(16), nullable=False))
    position: int = Field(default=0, sa_column=Column(Integer, nullable=False))


class Background(SQLModel, table=True):
    __tablename__ = "backgrounds"
    __table_args__ = (
        Index("ix_backgrounds_area_id", "area_id"),
        Index("ix_backgrounds_source_set", "source_set"),
    )

    id: str = Field(default_factory=new_id, sa_column=Column(VARCHAR(8), primary_key=True))
    area_id: str = Field(
        sa_column=Column(VARCHAR(8), ForeignKey("areas.id", ondelete="CASCADE"), nullable=False)
    )
    name: str = Field(sa_column=Column(VARCHAR(64), nullable=False))
    type: str = Field(default="scene", sa_column=Column(VARCHAR(16), nullable=False))
    # Parallax order: lower is further back.
    depth: int = Field(default=0, sa_column=Column(Integer, nullable=False))
    w: int | None = Field(default=None, sa_column=Column(Integer, nullable=True))
    h: int | None = Field(default=None, sa_column=Column(Integer, nullable=True))
    tileable: bool = Field(default=False, sa_column=Column(Boolean, nullable=False))
    # How fast a parallax layer moves with the camera (1 = with the ground); null until set.
    scroll: float | None = Field(default=None, sa_column=Column(Float, nullable=True))
    # Time of day or weather: "night", "rain".
    variant: str = Field(default="", sa_column=Column(VARCHAR(32), nullable=False))
    status: str = Field(default="missing", sa_column=Column(VARCHAR(16), nullable=False))
    priority: str = Field(default="must", sa_column=Column(VARCHAR(8), nullable=False))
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
    created: str = Field(default_factory=now, sa_column=Column(VARCHAR(20), nullable=False))
    updated: str = Field(default_factory=now, sa_column=Column(VARCHAR(20), nullable=False))
