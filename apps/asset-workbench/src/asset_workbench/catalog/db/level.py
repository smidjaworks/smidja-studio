"""Levels: an area drawn as a level, with its size, who stands where, and its markers.

An area (``place.py``) is a level, a biome or a screen; its backgrounds are the parallax layers. A
level row adds what an area never had: the level's size in game pixels, the tile size, the game
camera, how tall a character stands in it, and a document of the sprites placed in it (each a slot
of the catalog), the props (a library picture placed as it is), the markers (spawn, exit) and the
tile layers. The document is one JSON column: it is read and written whole, by the levels place,
and nothing queries inside it but the assets' ``used:level`` (``library_uses.level_pictures``).
"""

from __future__ import annotations

from sqlalchemy import VARCHAR, Column, ForeignKey, Integer, Text
from sqlmodel import Field, SQLModel, UniqueConstraint

from .base import new_id, now


class Level(SQLModel, table=True):
    __tablename__ = "levels"
    __table_args__ = (UniqueConstraint("area_id", name="uq_levels_area_id"),)

    id: str = Field(default_factory=new_id, sa_column=Column(VARCHAR(8), primary_key=True))
    area_id: str = Field(
        sa_column=Column(VARCHAR(8), ForeignKey("areas.id", ondelete="CASCADE"), nullable=False)
    )
    # The whole level and the game camera, in game pixels.
    w: int = Field(default=1920, sa_column=Column(Integer, nullable=False))
    h: int = Field(default=360, sa_column=Column(Integer, nullable=False))
    view_w: int = Field(default=640, sa_column=Column(Integer, nullable=False))
    view_h: int = Field(default=360, sa_column=Column(Integer, nullable=False))
    tile: int = Field(default=16, sa_column=Column(Integer, nullable=False))
    # How many game pixels a character's standing height becomes; a sprite scales from it.
    actor_h: int = Field(default=48, sa_column=Column(Integer, nullable=False))
    # {"sprites": [...], "props": [...], "markers": [...], "tiles": [...]}, as JSON.
    doc: str = Field(default="{}", sa_column=Column(Text, nullable=False))
    created: str = Field(default_factory=now, sa_column=Column(VARCHAR(20), nullable=False))
    updated: str = Field(default_factory=now, sa_column=Column(VARCHAR(20), nullable=False))
