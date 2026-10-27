"""The activity log: what was done in each project, and how much on each day.

Not part of the catalog document (``dump``/``restore``), like the prompts: restoring a
catalog must not rewrite history. Every project's events share one table, keyed by the
project's folder, so the landing page's calendar is a query over all of them.
"""

from __future__ import annotations

from sqlalchemy import VARCHAR, Boolean, Column, Index, Integer, Text
from sqlmodel import Field, SQLModel


class ActivityEvent(SQLModel, table=True):
    """One event as workbench-events stores it (``data``, read back through ``parse``)."""

    __tablename__ = "activity_events"
    __table_args__ = (
        Index("ix_activity_events_project", "project", "id"),
        Index("ix_activity_events_at", "at"),
    )

    # Newest is highest: two events stamped in the same second keep their order.
    id: int | None = Field(
        default=None, sa_column=Column(Integer, primary_key=True, autoincrement=True)
    )
    project: str = Field(sa_column=Column(VARCHAR(1000), nullable=False))
    at: str = Field(sa_column=Column(VARCHAR(40), nullable=False))
    kind: str = Field(sa_column=Column(VARCHAR(40), nullable=False))
    v: int = Field(default=1, sa_column=Column(Integer, nullable=False))
    data: str = Field(sa_column=Column(Text, nullable=False))
    # False for an event brought in from an events.json whose days activity-days.json had
    # already counted (those counts are rows of ActivityCount); the calendar skips it.
    counted: bool = Field(default=True, sa_column=Column(Boolean, nullable=False))


class ActivityCount(SQLModel, table=True):
    """Days counted before the log moved here: activity-days.json, which outlived the
    capped events.json files, so its older days exist nowhere else."""

    __tablename__ = "activity_counts"

    day: str = Field(sa_column=Column(VARCHAR(10), primary_key=True))
    project: str = Field(sa_column=Column(VARCHAR(1000), primary_key=True))
    kind: str = Field(sa_column=Column(VARCHAR(40), primary_key=True))
    n: int = Field(sa_column=Column(Integer, nullable=False))
