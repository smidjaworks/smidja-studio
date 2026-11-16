"""what was made from a saved prompt: its renders and the library entries kept from them

Revision ID: 0024
Revises: 0023
Create Date: 2026-11-16 12:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0024"
down_revision: str | Sequence[str] | None = "0023"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "prompt_outputs",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("prompt_id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("kind", sa.VARCHAR(length=20), nullable=False),
        sa.Column("project", sa.VARCHAR(length=1000), nullable=False),
        sa.Column("item_id", sa.VARCHAR(length=100), nullable=False),
        sa.Column("media", sa.VARCHAR(length=20), nullable=True),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("exact", sa.Boolean(), nullable=False),
        sa.Column("link", sa.VARCHAR(length=20), nullable=False),
        sa.Column("source", sa.VARCHAR(length=20), nullable=False),
        sa.Column("made_at", sa.VARCHAR(length=40), nullable=False),
        sa.ForeignKeyConstraint(
            ["prompt_id"],
            ["saved_prompts.id"],
            name=op.f("fk_prompt_outputs_prompt_id_saved_prompts"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_prompt_outputs")),
    )
    with op.batch_alter_table("prompt_outputs", schema=None) as batch_op:
        batch_op.create_index(
            "ux_prompt_outputs_pair", ["prompt_id", "kind", "project", "item_id"], unique=True
        )
        batch_op.create_index(
            "ix_prompt_outputs_item", ["kind", "project", "item_id"], unique=False
        )


def downgrade() -> None:
    """Downgrade schema."""
    with op.batch_alter_table("prompt_outputs", schema=None) as batch_op:
        batch_op.drop_index("ix_prompt_outputs_item")
        batch_op.drop_index("ux_prompt_outputs_pair")
    op.drop_table("prompt_outputs")
