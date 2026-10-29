"""how the game is seen

Revision ID: 0018
Revises: 0017
Create Date: 2026-10-29 14:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0018"
down_revision: str | Sequence[str] | None = "0017"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "game_info",
        sa.Column("id", sa.Integer(), autoincrement=False, nullable=False),
        sa.Column("view", sa.VARCHAR(length=16), nullable=True),
        sa.CheckConstraint("id = 1", name=op.f("ck_game_info_one_row")),
        sa.CheckConstraint(
            "view IN ('side', 'top_down', 'isometric')", name=op.f("ck_game_info_view")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_game_info")),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table("game_info")
