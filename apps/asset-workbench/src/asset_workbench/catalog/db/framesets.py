"""Frame sets as rows: one per set of the game, with a stable id everything links to (ADR 0007).

The frames stay a folder (``frames/<name>/`` and its ``frameset.json``, which the tools read); the
row is what the catalog, the library's sheets and the history point at. Its name is a label, unique
among the game's live sets; its folder is relative to the game's work root, so moving the game
breaks no link. A footage folder the game reads as a set has a row too (``footage``: the source's
id, ``''`` for the folder the game was opened on); its folder is relative when it is inside the
game, else the person's own absolute path, which does not move with the game.

What a set was made from is said here once (``made_from_*``, ``made_how``); whose it is
(``character_id``) is stored, never guessed. Removing a set stamps ``removed_at``: a link to it then
reads "removed", and a new set of the same name is a new row that inherits none of its links.
"""

from __future__ import annotations

from sqlalchemy import VARCHAR, Column, ForeignKey, Index, Integer, text
from sqlmodel import Field, SQLModel

from .base import new_id, now

# How long a set's name may be: frameset.clean_name's limit.
SET_NAME_MAX = 64


class FrameSet(SQLModel, table=True):
    __tablename__ = "frame_sets"  # pyright: ignore[reportAssignmentType] -- SQLModel declares it a declared_attr
    __table_args__ = (
        # A name is the game's once among the live sets; a removed one frees it.
        Index(
            "ux_frame_sets_live_name",
            "name",
            unique=True,
            sqlite_where=text("removed_at IS NULL"),
        ),
        Index("ix_frame_sets_character_id", "character_id"),
        Index("ix_frame_sets_made_from_set", "made_from_set"),
    )

    id: str = Field(default_factory=new_id, sa_column=Column(VARCHAR(8), primary_key=True))
    name: str = Field(sa_column=Column(VARCHAR(SET_NAME_MAX), nullable=False))
    # Where its frames are, relative to the game's work root (``frames/<name>``); a footage folder
    # outside the game keeps its absolute path.
    folder: str = Field(sa_column=Column(VARCHAR(1024), nullable=False))
    # The footage source it is (``sources.json``'s id; ``''`` for the folder the game was opened
    # on); null for a set built here.
    footage: str | None = Field(default=None, sa_column=Column(VARCHAR(64), nullable=True))
    character_id: str | None = Field(
        default=None,
        sa_column=Column(
            VARCHAR(8), ForeignKey("characters.id", ondelete="SET NULL"), nullable=True
        ),
    )
    made_from_set: str | None = Field(
        default=None,
        sa_column=Column(
            VARCHAR(8), ForeignKey("frame_sets.id", ondelete="SET NULL"), nullable=True
        ),
    )
    # The version of ``made_from_set`` it was made from; null when unknown (a set from before).
    made_from_version: int | None = Field(default=None, sa_column=Column(Integer, nullable=True))
    # How: renders, video, folder, footage, a derivation (mirror, copy, resize, normalise,
    # remove-background, recolour, edit, layers ...).
    made_how: str = Field(default="renders", sa_column=Column(VARCHAR(32), nullable=False))
    # The library clip its frames were decoded from, and the render that clip is.
    source_clip_id: str | None = Field(default=None, sa_column=Column(VARCHAR(40), nullable=True))
    source_render_id: str | None = Field(default=None, sa_column=Column(VARCHAR(40), nullable=True))
    removed_at: str | None = Field(default=None, sa_column=Column(VARCHAR(20), nullable=True))
    # When the person chose to keep a set made the old way (a ``-nobg``, a ``-h64``) as a set of its
    # own rather than fold it into its source as a version (A1): it is not offered again.
    fold_kept_at: str | None = Field(default=None, sa_column=Column(VARCHAR(20), nullable=True))
    created: str = Field(default_factory=now, sa_column=Column(VARCHAR(20), nullable=False))
