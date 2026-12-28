"""The sound effects made for a character's actions, before one is used (ADR 0015).

Used, a take is a track among the assets and a ``character_sounds`` row
(``catalog/db/character.py``), as any other sound a character makes; whether it is in use is read
off those rows, never kept here.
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
)
from sqlmodel import Field, SQLModel

from .base import new_id, now


class SoundTake(SQLModel, table=True):
    """One effect made for an action of a character: one of its animations or a sound it calls by
    a name (``voice``), exactly one of the two as ``CharacterSound`` has it. It says what it was made
    from, so it can be made again."""

    __tablename__ = "sound_takes"  # pyright: ignore[reportAssignmentType]
    __table_args__ = (
        CheckConstraint("(anim_type_id IS NULL) != (voice IS NULL)", name="one_action"),
        Index("ix_sound_takes_character_id", "character_id"),
        Index("ix_sound_takes_anim_type_id", "anim_type_id"),
    )

    id: str = Field(default_factory=new_id, sa_column=Column(VARCHAR(8), primary_key=True))
    character_id: str = Field(
        sa_column=Column(
            VARCHAR(8), ForeignKey("characters.id", ondelete="CASCADE"), nullable=False
        )
    )
    anim_type_id: str | None = Field(
        default=None,
        sa_column=Column(
            VARCHAR(8), ForeignKey("anim_types.id", ondelete="CASCADE"), nullable=True
        ),
    )
    voice: str | None = Field(default=None, sa_column=Column(VARCHAR(48), nullable=True))
    description: str = Field(sa_column=Column(Text, nullable=False))
    # How long it was asked to be; ``seconds`` is how long it is, its silence taken off.
    asked_seconds: float = Field(sa_column=Column(Float, nullable=False))
    seconds: float = Field(default=0.0, sa_column=Column(Float, nullable=False))
    # The wav, kept as ``stored_paths`` keeps a path: relative to the game's folder.
    file: str = Field(sa_column=Column(Text, nullable=False))
    # Its track in the assets, once it was used.
    library_id: str | None = Field(default=None, sa_column=Column(VARCHAR(40), nullable=True))
    dropped: bool = Field(default=False, sa_column=Column(Boolean, nullable=False))
    seed: int | None = Field(default=None, sa_column=Column(Integer, nullable=True))
    # What the voice server measured in it (``workbench_voice.Checks``).
    checks: dict[str, object] = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    created: str = Field(default_factory=now, sa_column=Column(VARCHAR(20), nullable=False))
