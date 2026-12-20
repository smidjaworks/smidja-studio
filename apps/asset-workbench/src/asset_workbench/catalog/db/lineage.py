"""Item history: which render, library entry or frame set was made from which.

Not part of the catalog document (``dump``/``restore``), like the library: restoring a catalog
must not rewrite what was made from what. An item's ``origin`` is not stored; it is its links to
its parents, read back. The snapshot thumbnails stay files in ``lineage-thumbs/``, named here.
"""

from __future__ import annotations

from sqlalchemy import VARCHAR, BigInteger, Column, ForeignKey, Index, Integer, Text
from sqlmodel import Field, SQLModel


class LineageItem(SQLModel, table=True):
    """An item that takes part in a link, with what it looked like when it last did, so the
    history can still show it after it is gone."""

    __tablename__ = "lineage_items"
    __table_args__ = (
        Index("ux_lineage_items_ref", "kind", "project", "item_id", unique=True),
        Index("ix_lineage_items_project", "project"),
    )

    id: int | None = Field(
        default=None, sa_column=Column(Integer, primary_key=True, autoincrement=True)
    )
    # render, library or frameset (`lineage.KINDS`).
    kind: str = Field(sa_column=Column(VARCHAR(20), nullable=False))
    # The game's id (game_ids.py), or the folder of a link recorded before games had ids whose
    # game is not known; '' for a library entry, which belongs to no game (as in its key).
    project: str = Field(default="", sa_column=Column(VARCHAR(1000), nullable=False))
    item_id: str = Field(sa_column=Column(VARCHAR(100), nullable=False))
    label: str | None = Field(default=None, sa_column=Column(Text, nullable=True))
    prompt: str | None = Field(default=None, sa_column=Column(Text, nullable=True))
    seed: int | None = Field(default=None, sa_column=Column(BigInteger, nullable=True))
    workflow: str | None = Field(default=None, sa_column=Column(Text, nullable=True))
    media: str | None = Field(default=None, sa_column=Column(VARCHAR(20), nullable=True))
    file: str | None = Field(default=None, sa_column=Column(Text, nullable=True))
    # The snapshot's name in lineage-thumbs/.
    thumb: str | None = Field(default=None, sa_column=Column(Text, nullable=True))
    # When the item first took part in a link.
    at: str = Field(sa_column=Column(VARCHAR(40), nullable=False))


class LineageLink(SQLModel, table=True):
    """``child`` was made from ``parent``; the same pair in the same role is one link."""

    __tablename__ = "lineage_links"
    __table_args__ = (
        Index("ux_lineage_links_child", "child_id", "parent_id", "role", unique=True),
        Index("ix_lineage_links_parent", "parent_id"),
    )

    # Newest is highest: two links made in the same second keep their order.
    id: int | None = Field(
        default=None, sa_column=Column(Integer, primary_key=True, autoincrement=True)
    )
    child_id: int = Field(
        sa_column=Column(
            Integer, ForeignKey("lineage_items.id", ondelete="CASCADE"), nullable=False
        )
    )
    parent_id: int = Field(
        sa_column=Column(
            Integer, ForeignKey("lineage_items.id", ondelete="CASCADE"), nullable=False
        )
    )
    # How the parent was used: "start frame", "kept from", "frames of".
    role: str = Field(default="", sa_column=Column(VARCHAR(60), nullable=False))
    op: str = Field(sa_column=Column(VARCHAR(40), nullable=False))
    at: str = Field(sa_column=Column(VARCHAR(40), nullable=False))
    # How many of the child's frames came from the parent.
    count: int | None = Field(default=None, sa_column=Column(Integer, nullable=True))
    detail: str | None = Field(default=None, sa_column=Column(Text, nullable=True))
