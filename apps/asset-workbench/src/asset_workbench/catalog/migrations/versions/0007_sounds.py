"""The game's sounds nobody says, and the takes made of them (``sounds``, ``sound_takes``).

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-28

"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0007"
down_revision: str | Sequence[str] | None = "0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "sounds",
        sa.Column("id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("character_id", sa.VARCHAR(length=8), nullable=True),
        sa.Column("anim_type_id", sa.VARCHAR(length=8), nullable=True),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("name", sa.VARCHAR(length=48), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("seconds", sa.Float(), nullable=False),
        sa.Column("processing", sa.JSON(), nullable=False),
        sa.Column("created", sa.VARCHAR(length=20), nullable=False),
        sa.Column("updated", sa.VARCHAR(length=20), nullable=False),
        sa.CheckConstraint(
            "anim_type_id IS NULL OR character_id IS NOT NULL",
            name=op.f("ck_sounds_whose_action"),
        ),
        sa.ForeignKeyConstraint(
            ["character_id"],
            ["characters.id"],
            name=op.f("fk_sounds_character_id_characters"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["anim_type_id"],
            ["anim_types.id"],
            name=op.f("fk_sounds_anim_type_id_anim_types"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_sounds")),
    )
    for column in ("character_id", "anim_type_id"):
        op.create_index(f"ix_sounds_{column}", "sounds", [column])
    op.create_table(
        "sound_takes",
        sa.Column("id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("sound_id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("asked_seconds", sa.Float(), nullable=False),
        sa.Column("seconds", sa.Float(), nullable=False),
        sa.Column("file", sa.Text(), nullable=False),
        sa.Column("original", sa.Text(), nullable=False),
        sa.Column("original_level_db", sa.Float(), nullable=True),
        sa.Column("processing", sa.JSON(), nullable=False),
        sa.Column("library_id", sa.VARCHAR(length=40), nullable=True),
        sa.Column("picked", sa.Boolean(), nullable=False),
        sa.Column("dropped", sa.Boolean(), nullable=False),
        sa.Column("seed", sa.Integer(), nullable=True),
        sa.Column("checks", sa.JSON(), nullable=False),
        sa.Column("created", sa.VARCHAR(length=20), nullable=False),
        sa.ForeignKeyConstraint(
            ["sound_id"],
            ["sounds.id"],
            name=op.f("fk_sound_takes_sound_id_sounds"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_sound_takes")),
    )
    op.create_index("ix_sound_takes_sound_id", "sound_takes", ["sound_id"])


def downgrade() -> None:
    op.drop_table("sound_takes")
    op.drop_table("sounds")
