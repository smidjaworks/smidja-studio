"""activity

Revision ID: 0009
Revises: 0008
Create Date: 2026-10-22 16:40:00.000000

The tables only. What the JSON files held (each project's events.json and the home's
activity-days.json) is brought in by ``activity_days.import_json``, which knows where
the projects are; this file does not.
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
import sqlmodel


# revision identifiers, used by Alembic.
revision: str = "0009"
down_revision: Union[str, Sequence[str], None] = "0008"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "activity_events",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("project", sa.VARCHAR(length=1000), nullable=False),
        sa.Column("at", sa.VARCHAR(length=40), nullable=False),
        sa.Column("kind", sa.VARCHAR(length=40), nullable=False),
        sa.Column("v", sa.Integer(), nullable=False),
        sa.Column("data", sa.Text(), nullable=False),
        sa.Column("counted", sa.Boolean(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_activity_events")),
    )
    with op.batch_alter_table("activity_events", schema=None) as batch_op:
        batch_op.create_index("ix_activity_events_at", ["at"], unique=False)
        batch_op.create_index("ix_activity_events_project", ["project", "id"], unique=False)

    op.create_table(
        "activity_counts",
        sa.Column("day", sa.VARCHAR(length=10), nullable=False),
        sa.Column("project", sa.VARCHAR(length=1000), nullable=False),
        sa.Column("kind", sa.VARCHAR(length=40), nullable=False),
        sa.Column("n", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("day", "project", "kind", name=op.f("pk_activity_counts")),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table("activity_counts")
    with op.batch_alter_table("activity_events", schema=None) as batch_op:
        batch_op.drop_index("ix_activity_events_project")
        batch_op.drop_index("ix_activity_events_at")
    op.drop_table("activity_events")
