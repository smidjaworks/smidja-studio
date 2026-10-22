"""library entries

Revision ID: 0010
Revises: 0009
Create Date: 2026-10-22 18:04:11.502317

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
import sqlmodel


# revision identifiers, used by Alembic.
revision: str = "0010"
down_revision: Union[str, Sequence[str], None] = "0009"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "library_entries",
        sa.Column("id", sa.VARCHAR(length=40), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("file", sa.Text(), nullable=False),
        sa.Column("kind", sa.VARCHAR(length=20), nullable=True),
        sa.Column("prompt", sa.Text(), nullable=True),
        sa.Column("label", sa.Text(), nullable=True),
        sa.Column("project", sa.Text(), nullable=True),
        sa.Column("created", sa.VARCHAR(length=40), nullable=True),
        sa.Column("render_id", sa.VARCHAR(length=40), nullable=True),
        sa.Column("starred", sa.Boolean(), nullable=False),
        sa.Column("extra", sa.JSON(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_library_entries")),
        sa.UniqueConstraint("position", name=op.f("uq_library_entries_position")),
    )
    with op.batch_alter_table("library_entries", schema=None) as batch_op:
        batch_op.create_index("ix_library_entries_project", ["project"], unique=False)
        batch_op.create_index("ix_library_entries_render_id", ["render_id"], unique=False)

    op.create_table(
        "library_tags",
        sa.Column("entry_id", sa.VARCHAR(length=40), nullable=False),
        sa.Column("tag", sa.VARCHAR(length=24), nullable=False),
        sa.Column("ordinal", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["entry_id"], ["library_entries.id"],
            name=op.f("fk_library_tags_entry_id_library_entries"), ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("entry_id", "tag", name=op.f("pk_library_tags")),
    )
    with op.batch_alter_table("library_tags", schema=None) as batch_op:
        batch_op.create_index("ix_library_tags_tag", ["tag"], unique=False)


def downgrade() -> None:
    """Downgrade schema."""
    with op.batch_alter_table("library_tags", schema=None) as batch_op:
        batch_op.drop_index("ix_library_tags_tag")
    op.drop_table("library_tags")
    with op.batch_alter_table("library_entries", schema=None) as batch_op:
        batch_op.drop_index("ix_library_entries_render_id")
        batch_op.drop_index("ix_library_entries_project")
    op.drop_table("library_entries")
