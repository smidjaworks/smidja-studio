"""The game's sounds nobody says, and the takes made of them (ADR 0015): a jump, a door, rain.

What a character says is ``catalog/db/voice.py``. A sound of a character's action that is used is a
``character_sounds`` row too (``catalog/db/character.py``), as any other sound it makes.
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


class Sound(SQLModel, table=True):
    """A sound the game plays, by the name it calls it: nobody's (a door, a menu click), or a
    character's, made on one of its animations or, with none, called for by its name."""

    __tablename__ = "sounds"  # pyright: ignore[reportAssignmentType]
    __table_args__ = (
        CheckConstraint("anim_type_id IS NULL OR character_id IS NOT NULL", name="whose_action"),
        Index("ix_sounds_character_id", "character_id"),
        Index("ix_sounds_anim_type_id", "anim_type_id"),
    )

    id: str = Field(default_factory=new_id, sa_column=Column(VARCHAR(8), primary_key=True))
    character_id: str | None = Field(
        default=None,
        sa_column=Column(
            VARCHAR(8), ForeignKey("characters.id", ondelete="CASCADE"), nullable=True
        ),
    )
    anim_type_id: str | None = Field(
        default=None,
        sa_column=Column(
            VARCHAR(8), ForeignKey("anim_types.id", ondelete="CASCADE"), nullable=True
        ),
    )
    position: int = Field(default=0, sa_column=Column(Integer, nullable=False))
    name: str = Field(sa_column=Column(VARCHAR(48), nullable=False))
    # What is heard, and how long it is asked to be.
    description: str = Field(sa_column=Column(Text, nullable=False))
    seconds: float = Field(sa_column=Column(Float, nullable=False))
    # What is done to it once it is made (``Processing``), only what somebody chose: the rest is the
    # voice server's to say.
    processing: dict[str, object] = Field(
        default_factory=dict, sa_column=Column(JSON, nullable=False)
    )
    created: str = Field(default_factory=now, sa_column=Column(VARCHAR(20), nullable=False))
    updated: str = Field(default_factory=now, sa_column=Column(VARCHAR(20), nullable=False))


class SoundTake(SQLModel, table=True):
    """One time a sound was made. It says what it was made from, so whether it still fits its sound
    is worked out, never stored.

    ``picked`` is whether a sound of nobody's uses it. Whether a character's does is read off
    ``character_sounds``, which the catalog changes on its own.
    """

    __tablename__ = "sound_takes"  # pyright: ignore[reportAssignmentType]
    __table_args__ = (Index("ix_sound_takes_sound_id", "sound_id"),)

    id: str = Field(default_factory=new_id, sa_column=Column(VARCHAR(8), primary_key=True))
    sound_id: str = Field(
        sa_column=Column(VARCHAR(8), ForeignKey("sounds.id", ondelete="CASCADE"), nullable=False)
    )
    description: str = Field(sa_column=Column(Text, nullable=False))
    # How long it was asked to be; ``seconds`` is how long it is, its silence taken off.
    asked_seconds: float = Field(sa_column=Column(Float, nullable=False))
    seconds: float = Field(default=0.0, sa_column=Column(Float, nullable=False))
    # The wav, kept as ``stored_paths`` keeps a path: relative to the game's folder.
    file: str = Field(sa_column=Column(Text, nullable=False))
    # The wav as the model made it, and what was done to it to make ``file``: another processing
    # begins from there again.
    original: str = Field(sa_column=Column(Text, nullable=False))
    # How loud that one is, measured as ``checks["level_db"]`` is; None: it was not measured.
    original_level_db: float | None = Field(default=None, sa_column=Column(Float, nullable=True))
    processing: dict[str, object] = Field(
        default_factory=dict, sa_column=Column(JSON, nullable=False)
    )
    # Its track in the assets, once it was used.
    library_id: str | None = Field(default=None, sa_column=Column(VARCHAR(40), nullable=True))
    picked: bool = Field(default=False, sa_column=Column(Boolean, nullable=False))
    dropped: bool = Field(default=False, sa_column=Column(Boolean, nullable=False))
    # Its own: asked for alone with it, the same sound is made again.
    seed: int | None = Field(default=None, sa_column=Column(Integer, nullable=True))
    # What the voice server measured in it (``workbench_voice.Checks``).
    checks: dict[str, object] = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    created: str = Field(default_factory=now, sa_column=Column(VARCHAR(20), nullable=False))
