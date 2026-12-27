"""The story: acts, quests and their steps, and what a step needs from the catalog.

An act groups quests; a quest is the thing (main, side, or a character's barks); a step is one beat
of it: a goal sentence, where it happens (a catalog area), who is in it (catalog characters), how it
is staged (an overlay, in the world, a bark), how far it got, and the flags it needs and gives.
Flags are plain names shared by the whole story: a quest that gives ``miller's key`` and another
that needs it are joined by it on the map. A relation is a hand-drawn tie between two quests for
what the flags do not say.

A step may have one dialog (story canvas 2026-10-29, 3E): a screenplay of lines, each row one
kind -- a character's words (``say``), a state change (``state``: the background, the music, a
sound), one option of a choice (``choice``, a run of them is one choice), a label that starts a
block (``label``), a jump into another dialog (``jump``), or the end (``end``, with the flags it
gives). The flow is read from the rows, never stored; a block's node keeps only where it was
dragged to, on the row that starts it. The screen, the export and the languages come later.
"""

from __future__ import annotations

from sqlalchemy import VARCHAR, CheckConstraint, Column, ForeignKey, Index, Integer, Text
from sqlmodel import Field, SQLModel, UniqueConstraint

from .base import new_id, now

QUEST_KINDS = ("main", "side", "barks")
STAGINGS = ("overlay", "in_world", "bark")
STEP_STATES = ("todo", "begun", "done")
LINE_KINDS = ("say", "state", "choice", "label", "jump", "end")
STATE_WHATS = ("background", "music", "sound")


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
    __table_args__ = (
        CheckConstraint("kind IN ('main', 'side', 'barks')", name="kind"),
        Index("ix_quests_act_id", "act_id"),
    )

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
        Index("ix_quest_steps_quest_id", "quest_id"),
        Index("ix_quest_steps_area_id", "area_id"),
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
    __table_args__ = (Index("ix_quest_step_who_character_id", "character_id"),)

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
        Index("ix_quest_relations_to_id", "to_id"),
    )

    id: str = Field(default_factory=new_id, sa_column=Column(VARCHAR(8), primary_key=True))
    from_id: str = Field(
        sa_column=Column(VARCHAR(8), ForeignKey("quests.id", ondelete="CASCADE"), nullable=False)
    )
    to_id: str = Field(
        sa_column=Column(VARCHAR(8), ForeignKey("quests.id", ondelete="CASCADE"), nullable=False)
    )
    label: str = Field(default="", sa_column=Column(VARCHAR(80), nullable=False))


class Dialog(SQLModel, table=True):
    """A step's dialog: a name over its lines. One per step; it goes with the step."""

    __tablename__ = "dialogs"
    __table_args__ = (UniqueConstraint("step_id", name="uq_dialogs_step_id"),)

    id: str = Field(default_factory=new_id, sa_column=Column(VARCHAR(8), primary_key=True))
    step_id: str = Field(
        sa_column=Column(
            VARCHAR(8), ForeignKey("quest_steps.id", ondelete="CASCADE"), nullable=False
        )
    )
    name: str = Field(sa_column=Column(VARCHAR(120), nullable=False))
    created: str = Field(default_factory=now, sa_column=Column(VARCHAR(20), nullable=False))
    updated: str = Field(default_factory=now, sa_column=Column(VARCHAR(20), nullable=False))


class DialogLine(SQLModel, table=True):
    """One row of a dialog's screenplay. Which columns mean something depends on ``kind``:

    - ``say``: ``speaker`` (the name as written), ``speaker_id`` (the character it matched, null
      when none does or once it is removed), ``expression``, ``intent``, ``cue`` (a sound on the line),
      ``text`` (the words);
    - ``state``: ``what`` (background, music, sound) and ``text`` (its value);
    - ``choice``: ``text`` (the option's words), ``target`` (the label it goes to, empty to fall
      through), ``condition``;
    - ``label``: ``text`` (the label's name);
    - ``jump``: ``text`` (the other dialog's name), ``target`` (its id when one matched),
      ``condition``;
    - ``end``: ``gives`` (a JSON list of flag names).
    """

    __tablename__ = "dialog_lines"
    __table_args__ = (
        CheckConstraint("kind IN ('say', 'state', 'choice', 'label', 'jump', 'end')", name="kind"),
        # A dialog's lines in their order.
        Index("ix_dialog_lines_dialog_id_position", "dialog_id", "position"),
        Index("ix_dialog_lines_speaker_id", "speaker_id"),
    )

    id: str = Field(default_factory=new_id, sa_column=Column(VARCHAR(8), primary_key=True))
    dialog_id: str = Field(
        sa_column=Column(VARCHAR(8), ForeignKey("dialogs.id", ondelete="CASCADE"), nullable=False)
    )
    position: int = Field(default=0, sa_column=Column(Integer, nullable=False))
    kind: str = Field(default="say", sa_column=Column(VARCHAR(8), nullable=False))
    speaker: str = Field(default="", sa_column=Column(VARCHAR(120), nullable=False))
    speaker_id: str | None = Field(
        default=None,
        sa_column=Column(
            VARCHAR(8), ForeignKey("characters.id", ondelete="SET NULL"), nullable=True
        ),
    )
    expression: str = Field(default="", sa_column=Column(VARCHAR(60), nullable=False))
    # What the speaker wants from whoever listens; it directs the line's recording.
    intent: str = Field(
        default="", sa_column=Column(VARCHAR(160), nullable=False, server_default="")
    )
    cue: str = Field(default="", sa_column=Column(VARCHAR(120), nullable=False))
    what: str = Field(default="", sa_column=Column(VARCHAR(12), nullable=False))
    text: str = Field(default="", sa_column=Column(Text, nullable=False))
    target: str = Field(default="", sa_column=Column(VARCHAR(120), nullable=False))
    condition: str = Field(default="", sa_column=Column(VARCHAR(160), nullable=False))
    gives: str = Field(default="[]", sa_column=Column(Text, nullable=False))
    # Where the block this row starts was dragged to on the flow; null until moved.
    map_x: int | None = Field(default=None, sa_column=Column(Integer, nullable=True))
    map_y: int | None = Field(default=None, sa_column=Column(Integer, nullable=True))
    created: str = Field(default_factory=now, sa_column=Column(VARCHAR(20), nullable=False))
    updated: str = Field(default_factory=now, sa_column=Column(VARCHAR(20), nullable=False))
