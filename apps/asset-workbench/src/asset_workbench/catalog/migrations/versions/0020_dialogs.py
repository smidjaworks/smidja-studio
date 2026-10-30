"""a step's dialog and its lines

Revision ID: 0020
Revises: 0019
Create Date: 2026-10-30 16:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0020"
down_revision: str | Sequence[str] | None = "0019"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "dialogs",
        sa.Column("id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("step_id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("name", sa.VARCHAR(length=120), nullable=False),
        sa.Column("created", sa.VARCHAR(length=20), nullable=False),
        sa.Column("updated", sa.VARCHAR(length=20), nullable=False),
        sa.ForeignKeyConstraint(
            ["step_id"],
            ["quest_steps.id"],
            name=op.f("fk_dialogs_step_id_quest_steps"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_dialogs")),
        sa.UniqueConstraint("step_id", name="uq_dialogs_step_id"),
    )
    op.create_table(
        "dialog_lines",
        sa.Column("id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("dialog_id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("kind", sa.VARCHAR(length=8), nullable=False),
        sa.Column("speaker", sa.VARCHAR(length=120), nullable=False),
        sa.Column("speaker_id", sa.VARCHAR(length=8), nullable=True),
        sa.Column("expression", sa.VARCHAR(length=60), nullable=False),
        sa.Column("cue", sa.VARCHAR(length=120), nullable=False),
        sa.Column("what", sa.VARCHAR(length=12), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("target", sa.VARCHAR(length=120), nullable=False),
        sa.Column("condition", sa.VARCHAR(length=160), nullable=False),
        sa.Column("gives", sa.Text(), nullable=False),
        sa.Column("map_x", sa.Integer(), nullable=True),
        sa.Column("map_y", sa.Integer(), nullable=True),
        sa.Column("created", sa.VARCHAR(length=20), nullable=False),
        sa.Column("updated", sa.VARCHAR(length=20), nullable=False),
        sa.CheckConstraint(
            "kind IN ('say', 'state', 'choice', 'label', 'jump', 'end')",
            name=op.f("ck_dialog_lines_kind"),
        ),
        sa.ForeignKeyConstraint(
            ["dialog_id"],
            ["dialogs.id"],
            name=op.f("fk_dialog_lines_dialog_id_dialogs"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["speaker_id"],
            ["characters.id"],
            name=op.f("fk_dialog_lines_speaker_id_characters"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_dialog_lines")),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table("dialog_lines")
    op.drop_table("dialogs")
