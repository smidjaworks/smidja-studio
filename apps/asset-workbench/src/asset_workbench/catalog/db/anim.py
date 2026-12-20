"""The master list of animation types, and the templates that require sets of them."""

from __future__ import annotations

from sqlalchemy import VARCHAR, Boolean, Column, ForeignKey, Index, Integer
from sqlmodel import Field, SQLModel, UniqueConstraint

from .base import new_id


class AnimType(SQLModel, table=True):
    """One animation every character may need (idle, walk, attack ...), shared by all."""

    __tablename__ = "anim_types"
    __table_args__ = (UniqueConstraint("name", name="uq_anim_types_name"),)

    id: str = Field(default_factory=new_id, sa_column=Column(VARCHAR(8), primary_key=True))
    name: str = Field(sa_column=Column(VARCHAR(48), nullable=False))
    category: str = Field(sa_column=Column(VARCHAR(16), nullable=False))
    loops: bool = Field(default=True, sa_column=Column(Boolean, nullable=False))
    # Suggestions for the form; never enforced.
    frames: int | None = Field(default=None, sa_column=Column(Integer, nullable=True))
    fps: int | None = Field(default=None, sa_column=Column(Integer, nullable=True))
    position: int = Field(default=0, sa_column=Column(Integer, nullable=False))


class Template(SQLModel, table=True):
    """A named set of animation types ("Basic Enemy"), live: editing it changes every user."""

    __tablename__ = "templates"
    __table_args__ = (UniqueConstraint("name", name="uq_templates_name"),)

    id: str = Field(default_factory=new_id, sa_column=Column(VARCHAR(8), primary_key=True))
    name: str = Field(sa_column=Column(VARCHAR(64), nullable=False))
    notes: str = Field(default="", sa_column=Column(VARCHAR(1024), nullable=False))


class TemplateAnim(SQLModel, table=True):
    __tablename__ = "template_anims"
    __table_args__ = (Index("ix_template_anims_anim_type_id", "anim_type_id"),)

    template_id: str = Field(
        sa_column=Column(
            VARCHAR(8), ForeignKey("templates.id", ondelete="CASCADE"), primary_key=True
        )
    )
    anim_type_id: str = Field(
        sa_column=Column(
            VARCHAR(8),
            ForeignKey("anim_types.id", ondelete="CASCADE"),
            primary_key=True,
        )
    )
