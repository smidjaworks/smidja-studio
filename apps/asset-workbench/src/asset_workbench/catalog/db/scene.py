"""Scenes: several sprites animated together, with sound cues along the way.

A scene belongs to a character or an asset, like a slot. Its layers name the slots it is made
of (a base walk, a sword on the hand) and its cues the sounds and when they start. The composed
file it links to is the truth; the layers and cues kept here are a copy read from it, or typed in.
"""

from __future__ import annotations

from sqlalchemy import VARCHAR, CheckConstraint, Column, Float, ForeignKey, Index, Integer
from sqlmodel import Field, SQLModel, UniqueConstraint

from .base import new_id, now


class Scene(SQLModel, table=True):
    __tablename__ = "scenes"
    __table_args__ = (
        UniqueConstraint("character_id", "name", name="uq_scenes_character_name"),
        UniqueConstraint("asset_id", "name", name="uq_scenes_asset_name"),
        CheckConstraint("(character_id IS NULL) != (asset_id IS NULL)", name="one_owner"),
        # An owner's scenes are found by the unique constraints above, which lead with it.
        Index("ix_scenes_source_set", "source_set"),
    )

    id: str = Field(default_factory=new_id, sa_column=Column(VARCHAR(8), primary_key=True))
    character_id: str | None = Field(
        default=None,
        sa_column=Column(
            VARCHAR(8), ForeignKey("characters.id", ondelete="CASCADE"), nullable=True
        ),
    )
    asset_id: str | None = Field(
        default=None,
        sa_column=Column(VARCHAR(8), ForeignKey("assets.id", ondelete="CASCADE"), nullable=True),
    )
    name: str = Field(sa_column=Column(VARCHAR(64), nullable=False))
    status: str = Field(default="planned", sa_column=Column(VARCHAR(16), nullable=False))
    priority: str = Field(default="must", sa_column=Column(VARCHAR(8), nullable=False))
    length_ms: int | None = Field(default=None, sa_column=Column(Integer, nullable=True))
    # The composed file: a library entry, or a frame set in a project, as a slot's source is.
    source_kind: str | None = Field(default=None, sa_column=Column(VARCHAR(16), nullable=True))
    source_ref: str | None = Field(default=None, sa_column=Column(VARCHAR(1024), nullable=True))
    source_project: str | None = Field(default=None, sa_column=Column(VARCHAR(1024), nullable=True))
    # A frame set of this game's by id, and optionally its version (see ``Animation.source_set``).
    source_set: str | None = Field(default=None, sa_column=Column(VARCHAR(8), nullable=True))
    source_version: int | None = Field(default=None, sa_column=Column(Integer, nullable=True))
    notes: str = Field(default="", sa_column=Column(VARCHAR(2048), nullable=False))
    created: str = Field(default_factory=now, sa_column=Column(VARCHAR(20), nullable=False))
    updated: str = Field(default_factory=now, sa_column=Column(VARCHAR(20), nullable=False))


class SceneLayer(SQLModel, table=True):
    """One sprite in a scene, bottom to top: a slot, or only a label when it is no slot of its own."""

    __tablename__ = "scene_layers"
    __table_args__ = (
        Index("ix_scene_layers_scene_id", "scene_id"),
        Index("ix_scene_layers_animation_id", "animation_id"),
    )

    id: str = Field(default_factory=new_id, sa_column=Column(VARCHAR(8), primary_key=True))
    scene_id: str = Field(
        sa_column=Column(VARCHAR(8), ForeignKey("scenes.id", ondelete="CASCADE"), nullable=False)
    )
    position: int = Field(default=0, sa_column=Column(Integer, nullable=False))
    animation_id: str | None = Field(
        default=None,
        sa_column=Column(
            VARCHAR(8), ForeignKey("animations.id", ondelete="SET NULL"), nullable=True
        ),
    )
    label: str = Field(default="", sa_column=Column(VARCHAR(64), nullable=False))


class SceneCue(SQLModel, table=True):
    """One sound in a scene: which track, and when it starts (milliseconds, and the frame it falls on)."""

    __tablename__ = "scene_cues"
    __table_args__ = (Index("ix_scene_cues_scene_id", "scene_id"),)

    id: str = Field(default_factory=new_id, sa_column=Column(VARCHAR(8), primary_key=True))
    scene_id: str = Field(
        sa_column=Column(VARCHAR(8), ForeignKey("scenes.id", ondelete="CASCADE"), nullable=False)
    )
    position: int = Field(default=0, sa_column=Column(Integer, nullable=False))
    # A library entry of kind track; null for a sound kept only beside the composed file.
    track_ref: str | None = Field(default=None, sa_column=Column(VARCHAR(40), nullable=True))
    label: str = Field(default="", sa_column=Column(VARCHAR(128), nullable=False))
    at_ms: int = Field(default=0, sa_column=Column(Integer, nullable=False))
    frame: int | None = Field(default=None, sa_column=Column(Integer, nullable=True))
    gain_db: float = Field(default=0.0, sa_column=Column(Float, nullable=False))
