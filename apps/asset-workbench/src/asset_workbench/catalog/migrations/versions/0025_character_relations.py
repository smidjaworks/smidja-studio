"""ties between characters: a kind, free words, both ways or one, a note for the writer

Revision ID: 0025
Revises: 0024
Create Date: 2026-11-17 12:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0025"
down_revision: str | Sequence[str] | None = "0024"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "character_relations",
        sa.Column("id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("from_id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("to_id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("kind", sa.VARCHAR(length=8), nullable=False),
        sa.Column("label", sa.VARCHAR(length=80), nullable=False),
        sa.Column("mutual", sa.Boolean(), nullable=False),
        sa.Column("note", sa.Text(), nullable=False),
        sa.Column("created", sa.VARCHAR(length=20), nullable=False),
        sa.Column("updated", sa.VARCHAR(length=20), nullable=False),
        sa.CheckConstraint("from_id != to_id", name=op.f("ck_character_relations_two_ends")),
        sa.CheckConstraint(
            "kind IN ('family', 'friend', 'ally', 'rival', 'enemy', 'mentor', 'serves', 'other')",
            name=op.f("ck_character_relations_kind"),
        ),
        sa.ForeignKeyConstraint(
            ["from_id"],
            ["characters.id"],
            name=op.f("fk_character_relations_from_id_characters"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["to_id"],
            ["characters.id"],
            name=op.f("fk_character_relations_to_id_characters"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_character_relations")),
        sa.UniqueConstraint("from_id", "to_id", name="uq_character_relations_from_id_to_id"),
    )
    with op.batch_alter_table("character_relations", schema=None) as batch_op:
        batch_op.create_index("ix_character_relations_to_id", ["to_id"], unique=False)


def downgrade() -> None:
    """Downgrade schema."""
    with op.batch_alter_table("character_relations", schema=None) as batch_op:
        batch_op.drop_index("ix_character_relations_to_id")
    op.drop_table("character_relations")
