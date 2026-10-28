"""the boards a character came from

Revision ID: 0017
Revises: 0016
Create Date: 2026-10-28 20:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0017"
down_revision: str | Sequence[str] | None = "0016"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "character_boards",
        sa.Column("id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("character_id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("project", sa.VARCHAR(length=1024), nullable=False),
        sa.Column("board_id", sa.VARCHAR(length=16), nullable=False),
        sa.Column("item_ids", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(
            ["character_id"],
            ["characters.id"],
            name=op.f("fk_character_boards_character_id_characters"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_character_boards")),
    )
    with op.batch_alter_table("character_boards", schema=None) as batch_op:
        batch_op.create_index("ix_character_boards_character_id", ["character_id"], unique=False)


def downgrade() -> None:
    """Downgrade schema."""
    with op.batch_alter_table("character_boards", schema=None) as batch_op:
        batch_op.drop_index("ix_character_boards_character_id")
    op.drop_table("character_boards")
