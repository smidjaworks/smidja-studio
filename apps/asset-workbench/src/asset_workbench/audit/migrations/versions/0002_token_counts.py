"""token counts

Revision ID: 0002
Revises: 0001
Create Date: 2026-10-22 21:00:00.000000

What the writer's model used, per day, model and project, counted as the llm entries are written.
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "0002"
down_revision: Union[str, Sequence[str], None] = "0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "token_counts",
        sa.Column("day", sa.String(length=10), nullable=False),
        sa.Column("model", sa.String(length=300), nullable=False),
        sa.Column("project", sa.String(length=1000), nullable=False),
        sa.Column("calls", sa.Integer(), nullable=False),
        sa.Column("tokens_in", sa.Integer(), nullable=False),
        sa.Column("tokens_out", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("day", "model", "project", name=op.f("pk_token_counts")),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table("token_counts")
