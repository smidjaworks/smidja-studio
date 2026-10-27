"""levels, and a background's scroll speed

Revision ID: 0016
Revises: 0015
Create Date: 2026-10-24 10:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0016"
down_revision: str | Sequence[str] | None = "0015"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    with op.batch_alter_table("backgrounds", schema=None) as batch_op:
        batch_op.add_column(sa.Column("scroll", sa.Float(), nullable=True))

    op.create_table(
        "levels",
        sa.Column("id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("area_id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("w", sa.Integer(), nullable=False),
        sa.Column("h", sa.Integer(), nullable=False),
        sa.Column("view_w", sa.Integer(), nullable=False),
        sa.Column("view_h", sa.Integer(), nullable=False),
        sa.Column("tile", sa.Integer(), nullable=False),
        sa.Column("actor_h", sa.Integer(), nullable=False),
        sa.Column("doc", sa.Text(), nullable=False),
        sa.Column("created", sa.VARCHAR(length=20), nullable=False),
        sa.Column("updated", sa.VARCHAR(length=20), nullable=False),
        sa.ForeignKeyConstraint(
            ["area_id"], ["areas.id"], name=op.f("fk_levels_area_id_areas"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_levels")),
        sa.UniqueConstraint("area_id", name="uq_levels_area_id"),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table("levels")
    with op.batch_alter_table("backgrounds", schema=None) as batch_op:
        batch_op.drop_column("scroll")
