"""Characters' voices, the lines they say and the recordings of them, and a script line's intent.

``dialog_lines.intent`` is what stands after the first comma of a script line's bracket. A comma
there was part of the expression until now, so an expression that has one is cut at it: read back
and written again, the row says the same.

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-27

"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0006"
down_revision: str | Sequence[str] | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _of_character(table: str) -> sa.ForeignKeyConstraint:
    return sa.ForeignKeyConstraint(
        ["character_id"],
        ["characters.id"],
        name=op.f(f"fk_{table}_character_id_characters"),
        ondelete="CASCADE",
    )


def upgrade() -> None:
    op.add_column(
        "dialog_lines",
        sa.Column("intent", sa.VARCHAR(length=160), nullable=False, server_default=""),
    )
    op.execute(
        "UPDATE dialog_lines SET"
        " intent = trim(substr(expression, instr(expression, ',') + 1)),"
        " expression = trim(substr(expression, 1, instr(expression, ',') - 1))"
        " WHERE instr(expression, ',') > 0"
    )
    op.create_table(
        "voices",
        sa.Column("id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("character_id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("in_use", sa.Boolean(), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("speaker", sa.VARCHAR(length=40), nullable=True),
        sa.Column("created", sa.VARCHAR(length=20), nullable=False),
        _of_character("voices"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_voices")),
    )
    op.create_index("ix_voices_character_id", "voices", ["character_id"])
    op.create_index(
        "ux_voices_in_use",
        "voices",
        ["character_id"],
        unique=True,
        sqlite_where=sa.text("in_use"),
    )
    op.create_table(
        "voice_lines",
        sa.Column("id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("character_id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("name", sa.VARCHAR(length=48), nullable=False),
        sa.Column("words", sa.Text(), nullable=False),
        sa.Column("emotion", sa.VARCHAR(length=60), nullable=False),
        sa.Column("intent", sa.VARCHAR(length=160), nullable=False),
        sa.Column("created", sa.VARCHAR(length=20), nullable=False),
        sa.Column("updated", sa.VARCHAR(length=20), nullable=False),
        _of_character("voice_lines"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_voice_lines")),
        sa.UniqueConstraint("character_id", "name", name=op.f("uq_voice_lines_character_id_name")),
    )
    op.create_table(
        "voice_takes",
        sa.Column("id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("character_id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("line_id", sa.VARCHAR(length=8), nullable=True),
        sa.Column("script_id", sa.VARCHAR(length=8), nullable=True),
        sa.Column("language", sa.VARCHAR(length=16), nullable=False),
        sa.Column("file", sa.Text(), nullable=False),
        sa.Column("library_id", sa.VARCHAR(length=40), nullable=True),
        sa.Column("picked", sa.Boolean(), nullable=False),
        sa.Column("dropped", sa.Boolean(), nullable=False),
        sa.Column("words", sa.Text(), nullable=False),
        sa.Column("emotion", sa.VARCHAR(length=60), nullable=False),
        sa.Column("intent", sa.VARCHAR(length=160), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("spoken_by", sa.VARCHAR(length=48), nullable=False, server_default=""),
        sa.Column("voice_id", sa.VARCHAR(length=8), nullable=True),
        sa.Column("seed", sa.Integer(), nullable=True),
        sa.Column("seconds", sa.Float(), nullable=False),
        sa.Column("checks", sa.JSON(), nullable=False),
        sa.Column("created", sa.VARCHAR(length=20), nullable=False),
        sa.CheckConstraint(
            "line_id IS NULL OR script_id IS NULL", name=op.f("ck_voice_takes_one_line")
        ),
        _of_character("voice_takes"),
        sa.ForeignKeyConstraint(
            ["line_id"],
            ["voice_lines.id"],
            name=op.f("fk_voice_takes_line_id_voice_lines"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["script_id"],
            ["dialog_lines.id"],
            name=op.f("fk_voice_takes_script_id_dialog_lines"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["voice_id"],
            ["voices.id"],
            name=op.f("fk_voice_takes_voice_id_voices"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_voice_takes")),
    )
    for column in ("character_id", "line_id", "script_id"):
        op.create_index(f"ix_voice_takes_{column}", "voice_takes", [column])
    op.create_table(
        "voice_samples",
        sa.Column("voice_id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("language", sa.VARCHAR(length=16), nullable=False),
        sa.Column("take_id", sa.VARCHAR(length=8), nullable=False),
        sa.ForeignKeyConstraint(
            ["voice_id"],
            ["voices.id"],
            name=op.f("fk_voice_samples_voice_id_voices"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["take_id"],
            ["voice_takes.id"],
            name=op.f("fk_voice_samples_take_id_voice_takes"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("voice_id", "language", name=op.f("pk_voice_samples")),
    )
    op.create_index("ix_voice_samples_take_id", "voice_samples", ["take_id"])


def downgrade() -> None:
    for table in ("voice_samples", "voice_takes", "voice_lines", "voices"):
        op.drop_table(table)
    op.execute(
        "UPDATE dialog_lines SET expression = substr(expression || ', ' || intent, 1, 60)"
        " WHERE intent != ''"
    )
    with op.batch_alter_table("dialog_lines", schema=None) as batch_op:
        batch_op.drop_column("intent")
