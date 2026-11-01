"""What every kind of owner shares: tags, and the history of its status."""

from __future__ import annotations

from sqlalchemy import VARCHAR, Column, Index, Integer
from sqlmodel import Field, SQLModel

from .base import new_id, now


class Tag(SQLModel, table=True):
    __tablename__ = "tags"

    owner_kind: str = Field(sa_column=Column(VARCHAR(16), primary_key=True))
    owner_id: str = Field(sa_column=Column(VARCHAR(8), primary_key=True))
    tag: str = Field(sa_column=Column(VARCHAR(24), primary_key=True))


class StatusLog(SQLModel, table=True):
    """One change of status. ``owner_id`` is not a foreign key: history outlives what it was about."""

    __tablename__ = "status_log"
    __table_args__ = (Index("ix_status_log_owner", "owner_kind", "owner_id"),)

    id: str = Field(default_factory=new_id, sa_column=Column(VARCHAR(8), primary_key=True))
    owner_kind: str = Field(sa_column=Column(VARCHAR(16), nullable=False))
    owner_id: str = Field(sa_column=Column(VARCHAR(8), nullable=False))
    label: str = Field(default="", sa_column=Column(VARCHAR(160), nullable=False))
    from_status: str = Field(sa_column=Column(VARCHAR(16), nullable=False))
    to_status: str = Field(sa_column=Column(VARCHAR(16), nullable=False))
    at: str = Field(default_factory=now, sa_column=Column(VARCHAR(20), nullable=False))


class TagRule(SQLModel, table=True):
    """When a render is kept to the library and ``field`` ``op`` ``value`` holds, it gets ``tag``."""

    __tablename__ = "tag_rules"

    id: str = Field(default_factory=new_id, sa_column=Column(VARCHAR(8), primary_key=True))
    position: int = Field(sa_column=Column(Integer, nullable=False))
    field: str = Field(sa_column=Column(VARCHAR(16), nullable=False))
    op: str = Field(sa_column=Column(VARCHAR(16), nullable=False))
    value: str = Field(sa_column=Column(VARCHAR(120), nullable=False))
    tag: str = Field(sa_column=Column(VARCHAR(24), nullable=False))


# The game's one vocabulary of tags (the game place's tags tab) is every tag the catalog, the
# assets, the saved prompts and the renders carry, with these three tables (revision 0022).
# None is part of the catalog document: they speak for every store of the game.


class TagAlias(SQLModel, table=True):
    """An old spelling of a tag, kept when the tag was renamed or merged: typed again, it saves
    as ``tag``."""

    __tablename__ = "tag_aliases"

    alias: str = Field(sa_column=Column(VARCHAR(24), primary_key=True))
    tag: str = Field(sa_column=Column(VARCHAR(24), nullable=False))


class GameTag(SQLModel, table=True):
    """A tag made by hand (*new tag…*): in the vocabulary before anything carries it."""

    __tablename__ = "game_tags"

    tag: str = Field(sa_column=Column(VARCHAR(24), primary_key=True))


class TagPair(SQLModel, table=True):
    """Two tags that look alike but are not the same (*not the same*), so the pair is no longer
    offered for a merge. ``a`` sorts before ``b``."""

    __tablename__ = "tag_pairs"

    a: str = Field(sa_column=Column(VARCHAR(24), primary_key=True))
    b: str = Field(sa_column=Column(VARCHAR(24), primary_key=True))
