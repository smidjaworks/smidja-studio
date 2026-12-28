"""The sound effects made for characters' actions (``sound_takes``).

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
        "sound_takes",
        sa.Column("id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("character_id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("anim_type_id", sa.VARCHAR(length=8), nullable=True),
        sa.Column("voice", sa.VARCHAR(length=48), nullable=True),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("asked_seconds", sa.Float(), nullable=False),
        sa.Column("seconds", sa.Float(), nullable=False),
        sa.Column("file", sa.Text(), nullable=False),
        sa.Column("library_id", sa.VARCHAR(length=40), nullable=True),
        sa.Column("dropped", sa.Boolean(), nullable=False),
        sa.Column("seed", sa.Integer(), nullable=True),
        sa.Column("checks", sa.JSON(), nullable=False),
        sa.Column("created", sa.VARCHAR(length=20), nullable=False),
        sa.CheckConstraint(
            "(anim_type_id IS NULL) != (voice IS NULL)", name=op.f("ck_sound_takes_one_action")
        ),
        sa.ForeignKeyConstraint(
            ["character_id"],
            ["characters.id"],
            name=op.f("fk_sound_takes_character_id_characters"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["anim_type_id"],
            ["anim_types.id"],
            name=op.f("fk_sound_takes_anim_type_id_anim_types"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_sound_takes")),
    )
    for column in ("character_id", "anim_type_id"):
        op.create_index(f"ix_sound_takes_{column}", "sound_takes", [column])


def downgrade() -> None:
    op.drop_table("sound_takes")
