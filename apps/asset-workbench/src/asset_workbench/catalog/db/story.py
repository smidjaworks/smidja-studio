"""The story: acts, quests and their steps, and what a step needs from the catalog.

An act groups quests; a quest is the thing (main, side, or a character's barks); a step is one beat
of it: a goal sentence, where it happens (a catalog area), who is in it (catalog characters), how it
is staged (an overlay, in the world, a bark), how far it got, and the flags it needs and gives.
Flags are plain names shared by the whole story: a quest that gives ``miller's key`` and another
that needs it are joined by it on the map. A relation is a hand-drawn tie between two quests for
what the flags do not say.

Dialogs are not here yet (story canvas 2026-10-29, rows 3 to 7): a step gets its dialog later.
"""

from __future__ import annotations

from sqlalchemy import VARCHAR, CheckConstraint, Column, ForeignKey, Integer, Text
from sqlmodel import Field, SQLModel, UniqueConstraint

from .base import new_id, now

QUEST_KINDS = ("main", "side", "barks")
STAGINGS = ("overlay", "in_world", "bark")
STEP_STATES = ("todo", "begun", "done")


class Act(SQLModel, table=True):
    __tablename__ = "acts"

    id: str = Field(default_factory=new_id, sa_column=Column(VARCHAR(8), primary_key=True))
    name: str = Field(sa_column=Column(VARCHAR(120), nullable=False))
    notes: str = Field(default="", sa_column=Column(Text, nullable=False))
    position: int = Field(default=0, sa_column=Column(Integer, nullable=False))
    created: str = Field(default_factory=now, sa_column=Column(VARCHAR(20), nullable=False))
    updated: str = Field(default_factory=now, sa_column=Column(VARCHAR(20), nullable=False))


class Quest(SQLModel, table=True):
    __tablename__ = "quests"
    __table_args__ = (CheckConstraint("kind IN ('main', 'side', 'barks')", name="kind"),)

    id: str = Field(default_factory=new_id, sa_column=Column(VARCHAR(8), primary_key=True))
    act_id: str = Field(
        sa_column=Column(VARCHAR(8), ForeignKey("acts.id", ondelete="CASCADE"), nullable=False)
    )
    name: str = Field(sa_column=Column(VARCHAR(120), nullable=False))
    kind: str = Field(default="main", sa_column=Column(VARCHAR(8), nullable=False))
    summary: str = Field(default="", sa_column=Column(Text, nullable=False))
    position: int = Field(default=0, sa_column=Column(Integer, nullable=False))
    # Where the quest was dragged to on the map; null until moved, and tidy clears it.
    map_x: int | None = Field(default=None, sa_column=Column(Integer, nullable=True))
    map_y: int | None = Field(default=None, sa_column=Column(Integer, nullable=True))
    created: str = Field(default_factory=now, sa_column=Column(VARCHAR(20), nullable=False))
    updated: str = Field(default_factory=now, sa_column=Column(VARCHAR(20), nullable=False))


class QuestStep(SQLModel, table=True):
    __tablename__ = "quest_steps"
    __table_args__ = (
        CheckConstraint("staging IN ('overlay', 'in_world', 'bark')", name="staging"),
        CheckConstraint("state IN ('todo', 'begun', 'done')", name="state"),
    )

    id: str = Field(default_factory=new_id, sa_column=Column(VARCHAR(8), primary_key=True))
    quest_id: str = Field(
        sa_column=Column(VARCHAR(8), ForeignKey("quests.id", ondelete="CASCADE"), nullable=False)
    )
    position: int = Field(default=0, sa_column=Column(Integer, nullable=False))
    goal: str = Field(default="", sa_column=Column(Text, nullable=False))
    # The catalog area it happens in; null when not said, or once that area is removed.
    area_id: str | None = Field(
        default=None,
        sa_column=Column(VARCHAR(8), ForeignKey("areas.id", ondelete="SET NULL"), nullable=True),
    )
    staging: str = Field(default="overlay", sa_column=Column(VARCHAR(8), nullable=False))
    state: str = Field(default="todo", sa_column=Column(VARCHAR(8), nullable=False))
    # JSON lists of flag names.
    needs: str = Field(default="[]", sa_column=Column(Text, nullable=False))
    gives: str = Field(default="[]", sa_column=Column(Text, nullable=False))
    created: str = Field(default_factory=now, sa_column=Column(VARCHAR(20), nullable=False))
    updated: str = Field(default_factory=now, sa_column=Column(VARCHAR(20), nullable=False))


class QuestStepWho(SQLModel, table=True):
    """A character in a step, in the order they were named."""

    __tablename__ = "quest_step_who"

    step_id: str = Field(
        sa_column=Column(
            VARCHAR(8), ForeignKey("quest_steps.id", ondelete="CASCADE"), primary_key=True
        )
    )
    character_id: str = Field(
        sa_column=Column(
            VARCHAR(8), ForeignKey("characters.id", ondelete="CASCADE"), primary_key=True
        )
    )
    position: int = Field(default=0, sa_column=Column(Integer, nullable=False))


class QuestRelation(SQLModel, table=True):
    """A tie drawn by hand between two quests, with a word on it."""

    __tablename__ = "quest_relations"
    __table_args__ = (
        UniqueConstraint("from_id", "to_id", name="uq_quest_relations_from_id_to_id"),
    )

    id: str = Field(default_factory=new_id, sa_column=Column(VARCHAR(8), primary_key=True))
    from_id: str = Field(
        sa_column=Column(VARCHAR(8), ForeignKey("quests.id", ondelete="CASCADE"), nullable=False)
    )
    to_id: str = Field(
        sa_column=Column(VARCHAR(8), ForeignKey("quests.id", ondelete="CASCADE"), nullable=False)
    )
    label: str = Field(default="", sa_column=Column(VARCHAR(80), nullable=False))
