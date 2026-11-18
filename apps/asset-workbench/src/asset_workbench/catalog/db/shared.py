"""What every kind of owner shares: the game's tags, and the history of its status.

A tag is a row (``tags``, revision 0029); what carries it points at it from a join table of its
own, with real foreign keys, so removing either end takes the link with it. Only
``repository/tags.py`` (``TagRepository``) reads or writes a join table.
"""

from __future__ import annotations

from sqlalchemy import VARCHAR, Boolean, CheckConstraint, Column, ForeignKey, Index, Integer, text
from sqlmodel import Field, SQLModel

from .base import new_id, now

# Where a link came from: typed by a person, put by an auto-tag rule, or written by the app
# (``edited``, ``rotate``, ``moves``, a look's tag...).
TAG_SOURCES = ("hand", "rule", "app")


def _tag_id() -> Column[str]:
    return Column(VARCHAR(8), ForeignKey("tags.id", ondelete="CASCADE"), primary_key=True)


def _ordinal() -> Column[int]:
    # Tags keep the order they were given in.
    return Column(Integer, nullable=False)


def _source() -> Column[str]:
    return Column(VARCHAR(8), nullable=False, server_default=text("'hand'"))


class Tag(SQLModel, table=True):
    """One tag of the game, by name. ``made``: made by hand (*new tag…*), kept while nothing
    carries it; any other tag goes once nothing does (``TagRepository.prune``)."""

    __tablename__ = "tags"  # pyright: ignore[reportAssignmentType]

    id: str = Field(default_factory=new_id, sa_column=Column(VARCHAR(8), primary_key=True))
    name: str = Field(sa_column=Column(VARCHAR(24), nullable=False, unique=True))
    made: bool = Field(
        default=False, sa_column=Column(Boolean, nullable=False, server_default=text("0"))
    )


class CharacterTag(SQLModel, table=True):
    __tablename__ = "character_tags"  # pyright: ignore[reportAssignmentType]
    __table_args__ = (Index("ix_character_tags_tag_id", "tag_id"),)

    character_id: str = Field(
        sa_column=Column(
            VARCHAR(8), ForeignKey("characters.id", ondelete="CASCADE"), primary_key=True
        )
    )
    tag_id: str = Field(sa_column=_tag_id())
    ordinal: int = Field(sa_column=_ordinal())
    source: str = Field(default="hand", sa_column=_source())


class BackgroundTag(SQLModel, table=True):
    __tablename__ = "background_tags"  # pyright: ignore[reportAssignmentType]
    __table_args__ = (Index("ix_background_tags_tag_id", "tag_id"),)

    background_id: str = Field(
        sa_column=Column(
            VARCHAR(8), ForeignKey("backgrounds.id", ondelete="CASCADE"), primary_key=True
        )
    )
    tag_id: str = Field(sa_column=_tag_id())
    ordinal: int = Field(sa_column=_ordinal())
    source: str = Field(default="hand", sa_column=_source())


class AssetTag(SQLModel, table=True):
    __tablename__ = "asset_tags"  # pyright: ignore[reportAssignmentType]
    __table_args__ = (Index("ix_asset_tags_tag_id", "tag_id"),)

    asset_id: str = Field(
        sa_column=Column(VARCHAR(8), ForeignKey("assets.id", ondelete="CASCADE"), primary_key=True)
    )
    tag_id: str = Field(sa_column=_tag_id())
    ordinal: int = Field(sa_column=_ordinal())
    source: str = Field(default="hand", sa_column=_source())


class LookTag(SQLModel, table=True):
    """A *by look* group's tags (revision 0030). ``looks.json`` keeps which pictures a group holds
    and its ``id``; its tags live here, so renaming, merging or removing a tag needs no file
    written. ``role`` says which list a tag is in: ``look`` (the group's own tag, ``look-a``),
    ``kept`` (put on its pictures with it) or ``struck`` (said no to, kept so a strike can be
    taken back). No owner table: a group goes from ``looks.json`` and ``TagService`` forgets its
    links then."""

    __tablename__ = "look_tags"  # pyright: ignore[reportAssignmentType]
    __table_args__ = (Index("ix_look_tags_tag_id", "tag_id"),)

    look_id: str = Field(sa_column=Column(VARCHAR(8), primary_key=True))
    tag_id: str = Field(sa_column=_tag_id())
    ordinal: int = Field(sa_column=_ordinal())
    source: str = Field(default="app", sa_column=_source())
    role: str = Field(
        default="kept",
        sa_column=Column(VARCHAR(8), nullable=False, server_default=text("'kept'")),
    )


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
    """When a render is kept to the library and ``field`` ``op`` ``value`` holds, it gets the tag
    ``tag_id``. Removing the tag takes the rule with it."""

    __tablename__ = "tag_rules"
    __table_args__ = (Index("ix_tag_rules_tag_id", "tag_id"),)

    id: str = Field(default_factory=new_id, sa_column=Column(VARCHAR(8), primary_key=True))
    position: int = Field(sa_column=Column(Integer, nullable=False))
    field: str = Field(sa_column=Column(VARCHAR(16), nullable=False))
    op: str = Field(sa_column=Column(VARCHAR(16), nullable=False))
    value: str = Field(sa_column=Column(VARCHAR(120), nullable=False))
    tag_id: str = Field(
        sa_column=Column(VARCHAR(8), ForeignKey("tags.id", ondelete="CASCADE"), nullable=False)
    )


# What the game's one vocabulary of tags (the game place's tags tab) keeps beyond the tags
# themselves (revisions 0022, 0029). None is part of the catalog document: they speak for every
# store of the game.


class TagAlias(SQLModel, table=True):
    """An old spelling of a tag, kept when the tag was renamed or merged: typed again, it saves
    as the tag ``tag_id``."""

    __tablename__ = "tag_aliases"
    __table_args__ = (Index("ix_tag_aliases_tag_id", "tag_id"),)

    alias: str = Field(sa_column=Column(VARCHAR(24), primary_key=True))
    tag_id: str = Field(
        sa_column=Column(VARCHAR(8), ForeignKey("tags.id", ondelete="CASCADE"), nullable=False)
    )


class TagPair(SQLModel, table=True):
    """Two tags that look alike but are not the same (*not the same*), so the pair is no longer
    offered for a merge. ``a_id`` sorts before ``b_id``."""

    __tablename__ = "tag_pairs"
    __table_args__ = (
        Index("ix_tag_pairs_b_id", "b_id"),
        CheckConstraint("a_id < b_id", name="ordered"),
    )

    a_id: str = Field(
        sa_column=Column(VARCHAR(8), ForeignKey("tags.id", ondelete="CASCADE"), primary_key=True)
    )
    b_id: str = Field(
        sa_column=Column(VARCHAR(8), ForeignKey("tags.id", ondelete="CASCADE"), primary_key=True)
    )
