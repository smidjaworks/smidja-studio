"""a character's sounds: on an animation (from a frame of it) or a voice line, each a library track

Revision ID: 0023
Revises: 0022
Create Date: 2026-11-06 12:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0023"
down_revision: str | Sequence[str] | None = "0022"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "character_sounds",
        sa.Column("id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("character_id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("anim_type_id", sa.VARCHAR(length=8), nullable=True),
        sa.Column("voice", sa.VARCHAR(length=48), nullable=True),
        sa.Column("track_ref", sa.VARCHAR(length=40), nullable=False),
        sa.Column("frame", sa.Integer(), nullable=True),
        sa.Column("gain_db", sa.Float(), nullable=False),
        sa.CheckConstraint(
            "(anim_type_id IS NULL) != (voice IS NULL)",
            name=op.f("ck_character_sounds_one_action"),
        ),
        sa.ForeignKeyConstraint(
            ["anim_type_id"],
            ["anim_types.id"],
            name=op.f("fk_character_sounds_anim_type_id_anim_types"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["character_id"],
            ["characters.id"],
            name=op.f("fk_character_sounds_character_id_characters"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_character_sounds")),
    )
    with op.batch_alter_table("character_sounds", schema=None) as batch_op:
        batch_op.create_index("ix_character_sounds_character_id", ["character_id"], unique=False)


def downgrade() -> None:
    """Downgrade schema."""
    with op.batch_alter_table("character_sounds", schema=None) as batch_op:
        batch_op.drop_index("ix_character_sounds_character_id")
    op.drop_table("character_sounds")
