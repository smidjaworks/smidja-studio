"""The characters' voices, the lines they say and every recording of them (ADR 0014).

A voice is a clip somebody chose by ear, or one of the model's built-in speakers. The words of a
script line are the story's (``dialog_lines``): a take points at the row and never holds the only
copy of them.
"""

from __future__ import annotations

from sqlalchemy import (
    JSON,
    VARCHAR,
    Boolean,
    CheckConstraint,
    Column,
    Float,
    ForeignKey,
    Index,
    Integer,
    Text,
    UniqueConstraint,
    text,
)
from sqlmodel import Field, SQLModel

from .base import new_id, now


class Voice(SQLModel, table=True):
    """Whom a character speaks as: made from ``description`` (its clips are its samples), or a
    built-in ``speaker``. One is in use; the one before it is kept, so a change can be taken back.
    """

    __tablename__ = "voices"  # pyright: ignore[reportAssignmentType]
    __table_args__ = (
        # One in use; the one before it is held to one by the repository.
        Index("ux_voices_in_use", "character_id", unique=True, sqlite_where=text("in_use")),
        Index("ix_voices_character_id", "character_id"),
    )

    id: str = Field(default_factory=new_id, sa_column=Column(VARCHAR(8), primary_key=True))
    character_id: str = Field(
        sa_column=Column(
            VARCHAR(8), ForeignKey("characters.id", ondelete="CASCADE"), nullable=False
        )
    )
    in_use: bool = Field(default=True, sa_column=Column(Boolean, nullable=False))
    description: str = Field(default="", sa_column=Column(Text, nullable=False))
    speaker: str | None = Field(default=None, sa_column=Column(VARCHAR(40), nullable=True))
    created: str = Field(default_factory=now, sa_column=Column(VARCHAR(20), nullable=False))


class VoiceLine(SQLModel, table=True):
    """A line a character says outside the story, by the name the game calls it (``greet``)."""

    __tablename__ = "voice_lines"  # pyright: ignore[reportAssignmentType]
    __table_args__ = (UniqueConstraint("character_id", "name"),)

    id: str = Field(default_factory=new_id, sa_column=Column(VARCHAR(8), primary_key=True))
    character_id: str = Field(
        sa_column=Column(
            VARCHAR(8), ForeignKey("characters.id", ondelete="CASCADE"), nullable=False
        )
    )
    position: int = Field(default=0, sa_column=Column(Integer, nullable=False))
    name: str = Field(sa_column=Column(VARCHAR(48), nullable=False))
    words: str = Field(default="", sa_column=Column(Text, nullable=False))
    emotion: str = Field(default="", sa_column=Column(VARCHAR(60), nullable=False))
    intent: str = Field(default="", sa_column=Column(VARCHAR(160), nullable=False))
    created: str = Field(default_factory=now, sa_column=Column(VARCHAR(20), nullable=False))
    updated: str = Field(default_factory=now, sa_column=Column(VARCHAR(20), nullable=False))


class VoiceTake(SQLModel, table=True):
    """One recording: of a named line (``line_id``), of a script line (``script_id``), or of
    neither, a voice to choose for the character.

    It says what it was recorded from (``words``, ``emotion``, ``intent``, ``spoken_by``), so
    whether it still fits its line is worked out, never stored. ``spoken_by`` is ``take:<id>`` (the
    sample), ``speaker:<name>``, or empty for a voice made from a ``description``.
    """

    __tablename__ = "voice_takes"  # pyright: ignore[reportAssignmentType]
    __table_args__ = (
        CheckConstraint("line_id IS NULL OR script_id IS NULL", name="one_line"),
        Index("ix_voice_takes_character_id", "character_id"),
        Index("ix_voice_takes_line_id", "line_id"),
        Index("ix_voice_takes_script_id", "script_id"),
    )

    id: str = Field(default_factory=new_id, sa_column=Column(VARCHAR(8), primary_key=True))
    character_id: str = Field(
        sa_column=Column(
            VARCHAR(8), ForeignKey("characters.id", ondelete="CASCADE"), nullable=False
        )
    )
    line_id: str | None = Field(
        default=None,
        sa_column=Column(
            VARCHAR(8), ForeignKey("voice_lines.id", ondelete="CASCADE"), nullable=True
        ),
    )
    script_id: str | None = Field(
        default=None,
        sa_column=Column(
            VARCHAR(8), ForeignKey("dialog_lines.id", ondelete="CASCADE"), nullable=True
        ),
    )
    language: str = Field(sa_column=Column(VARCHAR(16), nullable=False))
    # The wav, kept as ``stored_paths`` keeps a path: relative to the game's folder.
    file: str = Field(sa_column=Column(Text, nullable=False))
    # Its track in the assets, once it was picked.
    library_id: str | None = Field(default=None, sa_column=Column(VARCHAR(40), nullable=True))
    picked: bool = Field(default=False, sa_column=Column(Boolean, nullable=False))
    dropped: bool = Field(default=False, sa_column=Column(Boolean, nullable=False))
    words: str = Field(default="", sa_column=Column(Text, nullable=False))
    emotion: str = Field(default="", sa_column=Column(VARCHAR(60), nullable=False))
    intent: str = Field(default="", sa_column=Column(VARCHAR(160), nullable=False))
    description: str = Field(default="", sa_column=Column(Text, nullable=False))
    spoken_by: str = Field(
        default="", sa_column=Column(VARCHAR(48), nullable=False, server_default=text("''"))
    )
    # The voice it is said in, for a voice to choose made in one the character has already (heard
    # in another language); choosing it gives that voice its sample there.
    voice_id: str | None = Field(
        default=None,
        sa_column=Column(VARCHAR(8), ForeignKey("voices.id", ondelete="SET NULL"), nullable=True),
    )
    seed: int | None = Field(default=None, sa_column=Column(Integer, nullable=True))
    seconds: float = Field(default=0.0, sa_column=Column(Float, nullable=False))
    # What the voice server measured in it (``workbench_voice.Checks``).
    checks: dict[str, object] = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    created: str = Field(default_factory=now, sa_column=Column(VARCHAR(20), nullable=False))


class VoiceSample(SQLModel, table=True):
    """The clip a voice speaks a language from, chosen by ear: one per language."""

    __tablename__ = "voice_samples"  # pyright: ignore[reportAssignmentType]
    __table_args__ = (Index("ix_voice_samples_take_id", "take_id"),)

    voice_id: str = Field(
        sa_column=Column(VARCHAR(8), ForeignKey("voices.id", ondelete="CASCADE"), primary_key=True)
    )
    language: str = Field(sa_column=Column(VARCHAR(16), primary_key=True))
    take_id: str = Field(
        sa_column=Column(
            VARCHAR(8), ForeignKey("voice_takes.id", ondelete="CASCADE"), nullable=False
        )
    )
