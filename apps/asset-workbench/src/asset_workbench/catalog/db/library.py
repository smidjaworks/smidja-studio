"""The assets: every kept image of the game (the library), a still, a clip, a track, a sheet or an
animation, and the renders nobody has judged yet or that were dropped (``state``).

Not part of the catalog document (``dump``/``restore``): the catalog links to library entries,
and restoring a catalog must not take the images away. They share the file, and its migrations.
"""

from __future__ import annotations

from sqlalchemy import JSON, VARCHAR, Boolean, Column, ForeignKey, Index, Integer, Text, func, text
from sqlmodel import Field, SQLModel


class LibraryEntry(SQLModel, table=True):
    """One kept file, found by its absolute path; whether it is still there is read from the disk.

    A file is in the library once (``ux_library_entries_file``).

    The words of its name, tags and prompt are also in ``library_words``, SQLite's own word index,
    which triggers keep (``words.py``): a migration that rebuilds this table makes them again.
    """

    __tablename__ = "library_entries"
    __table_args__ = (
        Index("ix_library_entries_render_id", "render_id"),
        Index("ix_library_entries_project", "project"),
        Index("ux_library_entries_file", "file", unique=True),
        # The assets as they are listed: by state, newest first, a date tying on the order kept.
        Index("ix_library_entries_state_created", "state", "created", "position"),
        # And over every state.
        Index("ix_library_entries_created", "created", "position"),
        # What the search compares: the project's folder and the prompt, case aside.
        Index("ix_library_entries_project_key", func.lower(func.coalesce(text("project"), ""))),
        Index("ix_library_entries_prompt_key", func.lower(text("prompt"))),
    )

    # Eight hex characters as new ones are made; entries carried over from sprite-workbench are longer.
    id: str = Field(sa_column=Column(VARCHAR(40), primary_key=True))
    # The order kept in, oldest first, as the JSON list was.
    position: int = Field(sa_column=Column(Integer, nullable=False, unique=True))
    file: str = Field(sa_column=Column(Text, nullable=False))
    # None for an entry saved before the build half, which reads as a still.
    kind: str | None = Field(default=None, sa_column=Column(VARCHAR(20), nullable=True))
    prompt: str | None = Field(default=None, sa_column=Column(Text, nullable=True))
    label: str | None = Field(default=None, sa_column=Column(Text, nullable=True))
    project: str | None = Field(default=None, sa_column=Column(Text, nullable=True))
    created: str | None = Field(default=None, sa_column=Column(VARCHAR(40), nullable=True))
    # The render it was kept from, so a render kept twice is found and reused.
    render_id: str | None = Field(default=None, sa_column=Column(VARCHAR(40), nullable=True))
    starred: bool = Field(default=False, sa_column=Column(Boolean, nullable=False))
    # Has anyone judged it: ``kept`` (the library), ``to_review`` (a render of the game's, a mirror
    # of its images.json entry) or ``dropped`` (put aside; its file stays). See features/gallery/assets.py.
    state: str = Field(
        default="kept",
        sa_column=Column(VARCHAR(12), nullable=False, server_default="kept"),
    )
    # Is the picture's background not one flat colour? Measured when a search first asks
    # (``busy:``), None until then; a new file is measured again.
    busy: bool | None = Field(default=None, sa_column=Column(Boolean, nullable=True))
    # The rest of the entry as it was recorded: seed, params, provenance, sizes, the game's id.
    extra: dict = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))


class LibraryTag(SQLModel, table=True):
    """An entry's tag (a row of ``tags``); see ``shared.py``."""

    __tablename__ = "library_tags"
    __table_args__ = (Index("ix_library_tags_tag_id", "tag_id"),)

    entry_id: str = Field(
        sa_column=Column(
            VARCHAR(40), ForeignKey("library_entries.id", ondelete="CASCADE"), primary_key=True
        )
    )
    tag_id: str = Field(
        sa_column=Column(VARCHAR(8), ForeignKey("tags.id", ondelete="CASCADE"), primary_key=True)
    )
    # Tags keep the order they were given in, as the JSON list did.
    ordinal: int = Field(sa_column=Column(Integer, nullable=False))
    source: str = Field(
        default="hand", sa_column=Column(VARCHAR(8), nullable=False, server_default=text("'hand'"))
    )


class PictureSide(SQLModel, table=True):
    """The take chosen for one side of a picture (its page's sides view): the asset that shows
    it from there. The side a picture itself faces is its own row, the picture its take.
    """

    __tablename__ = "picture_sides"  # pyright: ignore[reportAssignmentType]
    __table_args__ = (Index("ix_picture_sides_take_id", "take_id"),)

    entry_id: str = Field(
        sa_column=Column(
            VARCHAR(40), ForeignKey("library_entries.id", ondelete="CASCADE"), primary_key=True
        )
    )
    # One of the eight sides (front, back_left, ...), see features/gallery/picture_page.py.
    side: str = Field(sa_column=Column(VARCHAR(12), primary_key=True))
    take_id: str = Field(
        sa_column=Column(
            VARCHAR(40), ForeignKey("library_entries.id", ondelete="CASCADE"), nullable=False
        )
    )
