"""the game's tags: old spellings, tags made by hand, look-alikes that are not the same

Revision ID: 0022
Revises: 0021
Create Date: 2026-11-01 12:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0022"
down_revision: str | Sequence[str] | None = "0021"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "tag_aliases",
        sa.Column("alias", sa.VARCHAR(length=24), nullable=False),
        sa.Column("tag", sa.VARCHAR(length=24), nullable=False),
        sa.PrimaryKeyConstraint("alias", name=op.f("pk_tag_aliases")),
    )
    op.create_table(
        "game_tags",
        sa.Column("tag", sa.VARCHAR(length=24), nullable=False),
        sa.PrimaryKeyConstraint("tag", name=op.f("pk_game_tags")),
    )
    op.create_table(
        "tag_pairs",
        sa.Column("a", sa.VARCHAR(length=24), nullable=False),
        sa.Column("b", sa.VARCHAR(length=24), nullable=False),
        sa.PrimaryKeyConstraint("a", "b", name=op.f("pk_tag_pairs")),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table("tag_pairs")
    op.drop_table("game_tags")
    op.drop_table("tag_aliases")
