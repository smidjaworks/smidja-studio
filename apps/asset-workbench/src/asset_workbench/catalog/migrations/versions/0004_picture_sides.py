"""The take chosen for each side of a picture.

Adds ``picture_sides``: a picture's page shows it from eight sides, each with the renders made of
it; the one chosen is kept here, and so is the side the picture itself faces.

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-16

"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0004"
down_revision: str | Sequence[str] | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "picture_sides",
        sa.Column("entry_id", sa.VARCHAR(length=40), nullable=False),
        sa.Column("side", sa.VARCHAR(length=12), nullable=False),
        sa.Column("take_id", sa.VARCHAR(length=40), nullable=False),
        sa.ForeignKeyConstraint(
            ["entry_id"],
            ["library_entries.id"],
            name=op.f("fk_picture_sides_entry_id_library_entries"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["take_id"],
            ["library_entries.id"],
            name=op.f("fk_picture_sides_take_id_library_entries"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("entry_id", "side", name=op.f("pk_picture_sides")),
    )
    with op.batch_alter_table("picture_sides", schema=None) as batch_op:
        batch_op.create_index("ix_picture_sides_take_id", ["take_id"], unique=False)


def downgrade() -> None:
    with op.batch_alter_table("picture_sides", schema=None) as batch_op:
        batch_op.drop_index("ix_picture_sides_take_id")
    op.drop_table("picture_sides")
