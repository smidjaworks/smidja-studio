"""What every kind of owner shares: tags, and the history of its status."""

from __future__ import annotations

from sqlalchemy import Column, Index, VARCHAR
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

    id: str = Field(
        default_factory=new_id, sa_column=Column(VARCHAR(8), primary_key=True)
    )
    owner_kind: str = Field(sa_column=Column(VARCHAR(16), nullable=False))
    owner_id: str = Field(sa_column=Column(VARCHAR(8), nullable=False))
    label: str = Field(default="", sa_column=Column(VARCHAR(160), nullable=False))
    from_status: str = Field(sa_column=Column(VARCHAR(16), nullable=False))
    to_status: str = Field(sa_column=Column(VARCHAR(16), nullable=False))
    at: str = Field(default_factory=now, sa_column=Column(VARCHAR(20), nullable=False))
