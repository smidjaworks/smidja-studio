"""The prompt library: the game's kept prompts, their styles, and saved searches.

Not part of the catalog document (``dump``/``restore``): a prompt is reused as text, and
restoring a catalog must not touch the prompts. They share the file, and its migrations.
"""

from __future__ import annotations

from sqlalchemy import VARCHAR, Column, ForeignKey, Index, Integer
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
    __tablename__ = "prompt_tags"
    __table_args__ = (Index("ix_prompt_tags_tag", "tag"),)

    prompt_id: str = Field(
        sa_column=Column(
            VARCHAR(8), ForeignKey("saved_prompts.id", ondelete="CASCADE"), primary_key=True
        )
    )
    tag: str = Field(sa_column=Column(VARCHAR(24), primary_key=True))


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
