"""The prompt library: the game's kept prompts, their styles, saved searches, and what was made
from each prompt (``prompt_outputs``).

Not part of the catalog document (``dump``/``restore``): a prompt is reused as text, and
restoring a catalog must not touch the prompts. They share the file, and its migrations.
"""

from __future__ import annotations

from sqlalchemy import VARCHAR, Boolean, Column, ForeignKey, Index, Integer, Text, text
from sqlmodel import Field, SQLModel

from .base import new_id


class SavedPrompt(SQLModel, table=True):
    __tablename__ = "saved_prompts"
    __table_args__ = (
        Index("ix_saved_prompts_project", "project"),
        Index("ix_saved_prompts_parent_id", "parent_id"),
    )

    id: str = Field(default_factory=new_id, sa_column=Column(VARCHAR(8), primary_key=True))
    # Newest first is highest first: a clock that ticks coarsely stamps a batch alike.
    position: int = Field(sa_column=Column(Integer, nullable=False, unique=True))
    prompt: str = Field(sa_column=Column(VARCHAR(4000), nullable=False))
    # The prompt as the duplicate check sees it: case and spacing do not make a new one.
    key: str = Field(sa_column=Column(VARCHAR(4000), nullable=False, unique=True))
    label: str = Field(default="", sa_column=Column(VARCHAR(200), nullable=False))
    project: str = Field(default="", sa_column=Column(VARCHAR(200), nullable=False))
    created: str = Field(sa_column=Column(VARCHAR(40), nullable=False))
    # The prompt this one is a variation of; removing that prompt makes this one a root again.
    parent_id: str | None = Field(
        default=None,
        sa_column=Column(
            VARCHAR(8), ForeignKey("saved_prompts.id", ondelete="SET NULL"), nullable=True
        ),
    )
    # A song's words, for a music pipeline (the prompt is then its caption); kept as written.
    lyrics: str | None = Field(default=None, sa_column=Column(VARCHAR(8000), nullable=True))


class PromptTag(SQLModel, table=True):
    """A saved prompt's tag (a row of ``tags``); see ``shared.py``."""

    __tablename__ = "prompt_tags"
    __table_args__ = (Index("ix_prompt_tags_tag_id", "tag_id"),)

    prompt_id: str = Field(
        sa_column=Column(
            VARCHAR(8), ForeignKey("saved_prompts.id", ondelete="CASCADE"), primary_key=True
        )
    )
    tag_id: str = Field(
        sa_column=Column(VARCHAR(8), ForeignKey("tags.id", ondelete="CASCADE"), primary_key=True)
    )
    ordinal: int = Field(sa_column=Column(Integer, nullable=False))
    source: str = Field(
        default="hand", sa_column=Column(VARCHAR(8), nullable=False, server_default=text("'hand'"))
    )


class PromptVersion(SQLModel, table=True):
    """A text a saved prompt had before it was edited; the current text stays on the prompt."""

    __tablename__ = "prompt_versions"
    __table_args__ = (Index("ix_prompt_versions_prompt_id", "prompt_id", "created"),)

    id: str = Field(default_factory=new_id, sa_column=Column(VARCHAR(8), primary_key=True))
    prompt_id: str = Field(
        sa_column=Column(
            VARCHAR(8), ForeignKey("saved_prompts.id", ondelete="CASCADE"), nullable=False
        )
    )
    prompt: str = Field(sa_column=Column(VARCHAR(4000), nullable=False))
    label: str = Field(default="", sa_column=Column(VARCHAR(200), nullable=False))
    # When this text was replaced.
    created: str = Field(sa_column=Column(VARCHAR(40), nullable=False))
    # How the text that replaced it came about: "edited" or "restored".
    note: str = Field(default="", sa_column=Column(VARCHAR(80), nullable=False))


class PromptStyle(SQLModel, table=True):
    __tablename__ = "prompt_styles"

    id: str = Field(default_factory=new_id, sa_column=Column(VARCHAR(8), primary_key=True))
    position: int = Field(sa_column=Column(Integer, nullable=False, unique=True))
    name: str = Field(sa_column=Column(VARCHAR(60), nullable=False))
    name_key: str = Field(sa_column=Column(VARCHAR(60), nullable=False, unique=True))
    line: str = Field(sa_column=Column(VARCHAR(4000), nullable=False))
    project: str = Field(default="", sa_column=Column(VARCHAR(200), nullable=False))
    created: str = Field(sa_column=Column(VARCHAR(40), nullable=False))


class SavedSearch(SQLModel, table=True):
    __tablename__ = "saved_searches"

    id: str = Field(default_factory=new_id, sa_column=Column(VARCHAR(8), primary_key=True))
    position: int = Field(sa_column=Column(Integer, nullable=False, unique=True))
    name: str = Field(sa_column=Column(VARCHAR(60), nullable=False))
    name_key: str = Field(sa_column=Column(VARCHAR(60), nullable=False, unique=True))
    query: str = Field(sa_column=Column(VARCHAR(500), nullable=False))
    created: str = Field(sa_column=Column(VARCHAR(40), nullable=False))


class LibraryCollection(SQLModel, table=True):
    """A named query over the library's kept renders; its count is read live, never stored."""

    __tablename__ = "library_collections"

    id: str = Field(default_factory=new_id, sa_column=Column(VARCHAR(8), primary_key=True))
    position: int = Field(sa_column=Column(Integer, nullable=False, unique=True))
    name: str = Field(sa_column=Column(VARCHAR(60), nullable=False))
    name_key: str = Field(sa_column=Column(VARCHAR(60), nullable=False, unique=True))
    query: str = Field(sa_column=Column(VARCHAR(500), nullable=False))
    created: str = Field(sa_column=Column(VARCHAR(40), nullable=False))


class PromptOutput(SQLModel, table=True):
    """What was made from a saved prompt: a render (a picture, a clip or a track) of a project, or
    a library entry kept from one. ``text`` is the words it was made with, so the pairing still
    says what was asked after the prompt is edited; removing the prompt takes its pairings along,
    and so does removing the render or the entry for good."""

    # SQLModel types __tablename__ as a declared_attr; a plain name is what it takes at run time.
    __tablename__ = "prompt_outputs"  # pyright: ignore[reportAssignmentType]
    __table_args__ = (
        Index("ux_prompt_outputs_pair", "prompt_id", "kind", "project", "item_id", unique=True),
        Index("ix_prompt_outputs_item", "kind", "project", "item_id"),
    )

    # Newest is highest: two made in the same second keep their order.
    id: int | None = Field(
        default=None, sa_column=Column(Integer, primary_key=True, autoincrement=True)
    )
    prompt_id: str = Field(
        sa_column=Column(
            VARCHAR(8), ForeignKey("saved_prompts.id", ondelete="CASCADE"), nullable=False
        )
    )
    # render or library (`prompt_outputs.KINDS`).
    kind: str = Field(sa_column=Column(VARCHAR(20), nullable=False))
    # The render's game, by its id (`game_keys`; a folder in a row from before ids); '' for a
    # library entry, which belongs to no game.
    project: str = Field(default="", sa_column=Column(VARCHAR(1000), nullable=False))
    item_id: str = Field(sa_column=Column(VARCHAR(100), nullable=False))
    # image, video or audio: a picture, a clip or a track.
    media: str | None = Field(default=None, sa_column=Column(VARCHAR(20), nullable=True))
    # The words of the batch's row that made it (before a character's or a palette's words).
    text: str = Field(sa_column=Column(Text, nullable=False))
    # Whether ``text`` was the saved prompt's own when it was made (case and spacing aside).
    exact: bool = Field(default=True, sa_column=Column(Boolean, nullable=False))
    # How the pairing is known: "library" (the row was put in from the saved prompt, or written
    # as a variation of it) or "text" (the row's words were the saved prompt's).
    link: str = Field(sa_column=Column(VARCHAR(20), nullable=False))
    # What made it: render, more, edit, variant; kept for a library entry kept from a render.
    source: str = Field(sa_column=Column(VARCHAR(20), nullable=False))
    made_at: str = Field(sa_column=Column(VARCHAR(40), nullable=False))
