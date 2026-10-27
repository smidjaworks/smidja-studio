"""lineage

Revision ID: 0012
Revises: 0011
Create Date: 2026-10-22 20:12:40.118204

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0012"
down_revision: str | Sequence[str] | None = "0011"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "lineage_items",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("kind", sa.VARCHAR(length=20), nullable=False),
        sa.Column("project", sa.VARCHAR(length=1000), nullable=False),
        sa.Column("item_id", sa.VARCHAR(length=100), nullable=False),
        sa.Column("label", sa.Text(), nullable=True),
        sa.Column("prompt", sa.Text(), nullable=True),
        sa.Column("seed", sa.BigInteger(), nullable=True),
        sa.Column("workflow", sa.Text(), nullable=True),
        sa.Column("media", sa.VARCHAR(length=20), nullable=True),
        sa.Column("file", sa.Text(), nullable=True),
        sa.Column("thumb", sa.Text(), nullable=True),
        sa.Column("at", sa.VARCHAR(length=40), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_lineage_items")),
    )
    with op.batch_alter_table("lineage_items", schema=None) as batch_op:
        batch_op.create_index("ix_lineage_items_project", ["project"], unique=False)
        batch_op.create_index("ux_lineage_items_ref", ["kind", "project", "item_id"], unique=True)

    op.create_table(
        "lineage_links",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("child_id", sa.Integer(), nullable=False),
        sa.Column("parent_id", sa.Integer(), nullable=False),
        sa.Column("role", sa.VARCHAR(length=60), nullable=False),
        sa.Column("op", sa.VARCHAR(length=40), nullable=False),
        sa.Column("at", sa.VARCHAR(length=40), nullable=False),
        sa.Column("count", sa.Integer(), nullable=True),
        sa.Column("detail", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(
            ["child_id"],
            ["lineage_items.id"],
            name=op.f("fk_lineage_links_child_id_lineage_items"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["parent_id"],
            ["lineage_items.id"],
            name=op.f("fk_lineage_links_parent_id_lineage_items"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_lineage_links")),
    )
    with op.batch_alter_table("lineage_links", schema=None) as batch_op:
        batch_op.create_index("ix_lineage_links_parent", ["parent_id"], unique=False)
        batch_op.create_index(
            "ux_lineage_links_child", ["child_id", "parent_id", "role"], unique=True
        )


def downgrade() -> None:
    """Downgrade schema."""
    with op.batch_alter_table("lineage_links", schema=None) as batch_op:
        batch_op.drop_index("ux_lineage_links_child")
        batch_op.drop_index("ix_lineage_links_parent")
    op.drop_table("lineage_links")
    with op.batch_alter_table("lineage_items", schema=None) as batch_op:
        batch_op.drop_index("ux_lineage_items_ref")
        batch_op.drop_index("ix_lineage_items_project")
    op.drop_table("lineage_items")
