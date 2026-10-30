"""the story: acts, quests, steps, who is in a step, relations

Revision ID: 0019
Revises: 0018
Create Date: 2026-10-30 10:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0019"
down_revision: str | Sequence[str] | None = "0018"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "acts",
        sa.Column("id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("name", sa.VARCHAR(length=120), nullable=False),
        sa.Column("notes", sa.Text(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("created", sa.VARCHAR(length=20), nullable=False),
        sa.Column("updated", sa.VARCHAR(length=20), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_acts")),
    )
    op.create_table(
        "quests",
        sa.Column("id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("act_id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("name", sa.VARCHAR(length=120), nullable=False),
        sa.Column("kind", sa.VARCHAR(length=8), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("map_x", sa.Integer(), nullable=True),
        sa.Column("map_y", sa.Integer(), nullable=True),
        sa.Column("created", sa.VARCHAR(length=20), nullable=False),
        sa.Column("updated", sa.VARCHAR(length=20), nullable=False),
        sa.CheckConstraint("kind IN ('main', 'side', 'barks')", name=op.f("ck_quests_kind")),
        sa.ForeignKeyConstraint(
            ["act_id"], ["acts.id"], name=op.f("fk_quests_act_id_acts"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_quests")),
    )
    op.create_table(
        "quest_steps",
        sa.Column("id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("quest_id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("goal", sa.Text(), nullable=False),
        sa.Column("area_id", sa.VARCHAR(length=8), nullable=True),
        sa.Column("staging", sa.VARCHAR(length=8), nullable=False),
        sa.Column("state", sa.VARCHAR(length=8), nullable=False),
        sa.Column("needs", sa.Text(), nullable=False),
        sa.Column("gives", sa.Text(), nullable=False),
        sa.Column("created", sa.VARCHAR(length=20), nullable=False),
        sa.Column("updated", sa.VARCHAR(length=20), nullable=False),
        sa.CheckConstraint(
            "staging IN ('overlay', 'in_world', 'bark')", name=op.f("ck_quest_steps_staging")
        ),
        sa.CheckConstraint("state IN ('todo', 'begun', 'done')", name=op.f("ck_quest_steps_state")),
        sa.ForeignKeyConstraint(
            ["area_id"],
            ["areas.id"],
            name=op.f("fk_quest_steps_area_id_areas"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["quest_id"],
            ["quests.id"],
            name=op.f("fk_quest_steps_quest_id_quests"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_quest_steps")),
    )
    op.create_table(
        "quest_step_who",
        sa.Column("step_id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("character_id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["character_id"],
            ["characters.id"],
            name=op.f("fk_quest_step_who_character_id_characters"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["step_id"],
            ["quest_steps.id"],
            name=op.f("fk_quest_step_who_step_id_quest_steps"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("step_id", "character_id", name=op.f("pk_quest_step_who")),
    )
    op.create_table(
        "quest_relations",
        sa.Column("id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("from_id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("to_id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("label", sa.VARCHAR(length=80), nullable=False),
        sa.ForeignKeyConstraint(
            ["from_id"],
            ["quests.id"],
            name=op.f("fk_quest_relations_from_id_quests"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["to_id"],
            ["quests.id"],
            name=op.f("fk_quest_relations_to_id_quests"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_quest_relations")),
        sa.UniqueConstraint("from_id", "to_id", name="uq_quest_relations_from_id_to_id"),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table("quest_relations")
    op.drop_table("quest_step_who")
    op.drop_table("quest_steps")
    op.drop_table("quests")
    op.drop_table("acts")
