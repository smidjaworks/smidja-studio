"""token use

Revision ID: 0004
Revises: 0003
Create Date: 2026-11-06 20:10:00.000000

The token counts gain the provider and the use (which part of the workbench asked) as keys, and
cache reads, searches and a cost estimate as values (docs/adr/0001). The counts kept so far move
over with an unknown ("") provider and use.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0004"
down_revision: str | Sequence[str] | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "token_use",
        sa.Column("day", sa.String(length=10), nullable=False),
        sa.Column("model", sa.String(length=300), nullable=False),
        sa.Column("provider", sa.String(length=80), nullable=False),
        sa.Column("use", sa.String(length=80), nullable=False),
        sa.Column("project", sa.String(length=1000), nullable=False),
        sa.Column("calls", sa.Integer(), nullable=False),
        sa.Column("tokens_in", sa.Integer(), nullable=False),
        sa.Column("tokens_out", sa.Integer(), nullable=False),
        sa.Column("cache_in", sa.Integer(), nullable=False),
        sa.Column("searches", sa.Integer(), nullable=False),
        sa.Column("cost", sa.Float(), nullable=False),
        sa.Column("priced", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint(
            "day", "model", "provider", "use", "project", name=op.f("pk_token_use")
        ),
    )
    op.execute(
        "INSERT INTO token_use (day, model, provider, use, project, calls, tokens_in, tokens_out,"
        " cache_in, searches, cost, priced)"
        " SELECT day, model, '', '', project, calls, tokens_in, tokens_out, 0, 0, 0.0, 0"
        " FROM token_counts"
    )
    op.drop_table("token_counts")


def downgrade() -> None:
    """Downgrade schema."""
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
    op.execute(
        "INSERT INTO token_counts (day, model, project, calls, tokens_in, tokens_out)"
        " SELECT day, model, project, SUM(calls), SUM(tokens_in), SUM(tokens_out)"
        " FROM token_use GROUP BY day, model, project"
    )
    op.drop_table("token_use")
