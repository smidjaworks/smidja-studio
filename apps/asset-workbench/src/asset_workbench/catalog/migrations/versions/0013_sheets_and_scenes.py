"""sheets and scenes

Revision ID: 0013
Revises: 0012
Create Date: 2026-10-23 09:20:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0013"
down_revision: str | Sequence[str] | None = "0012"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    with op.batch_alter_table("animations", schema=None) as batch_op:
        batch_op.add_column(sa.Column("sheet_ref", sa.VARCHAR(length=40), nullable=True))
        batch_op.add_column(sa.Column("anim_ref", sa.VARCHAR(length=40), nullable=True))

    op.create_table(
        "scenes",
        sa.Column("id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("character_id", sa.VARCHAR(length=8), nullable=True),
        sa.Column("asset_id", sa.VARCHAR(length=8), nullable=True),
        sa.Column("name", sa.VARCHAR(length=64), nullable=False),
        sa.Column("status", sa.VARCHAR(length=16), nullable=False),
        sa.Column("priority", sa.VARCHAR(length=8), nullable=False),
        sa.Column("length_ms", sa.Integer(), nullable=True),
        sa.Column("source_kind", sa.VARCHAR(length=16), nullable=True),
        sa.Column("source_ref", sa.VARCHAR(length=1024), nullable=True),
        sa.Column("source_project", sa.VARCHAR(length=1024), nullable=True),
        sa.Column("notes", sa.VARCHAR(length=2048), nullable=False),
        sa.Column("created", sa.VARCHAR(length=20), nullable=False),
        sa.Column("updated", sa.VARCHAR(length=20), nullable=False),
        sa.CheckConstraint(
            "(character_id IS NULL) != (asset_id IS NULL)", name=op.f("ck_scenes_one_owner")
        ),
        sa.ForeignKeyConstraint(
            ["asset_id"],
            ["assets.id"],
            name=op.f("fk_scenes_asset_id_assets"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["character_id"],
            ["characters.id"],
            name=op.f("fk_scenes_character_id_characters"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_scenes")),
        sa.UniqueConstraint("asset_id", "name", name="uq_scenes_asset_name"),
        sa.UniqueConstraint("character_id", "name", name="uq_scenes_character_name"),
    )
    with op.batch_alter_table("scenes", schema=None) as batch_op:
        batch_op.create_index("ix_scenes_asset_id", ["asset_id"], unique=False)
        batch_op.create_index("ix_scenes_character_id", ["character_id"], unique=False)

    op.create_table(
        "scene_layers",
        sa.Column("id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("scene_id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("animation_id", sa.VARCHAR(length=8), nullable=True),
        sa.Column("label", sa.VARCHAR(length=64), nullable=False),
        sa.ForeignKeyConstraint(
            ["animation_id"],
            ["animations.id"],
            name=op.f("fk_scene_layers_animation_id_animations"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["scene_id"],
            ["scenes.id"],
            name=op.f("fk_scene_layers_scene_id_scenes"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_scene_layers")),
    )
    with op.batch_alter_table("scene_layers", schema=None) as batch_op:
        batch_op.create_index("ix_scene_layers_scene_id", ["scene_id"], unique=False)

    op.create_table(
        "scene_cues",
        sa.Column("id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("scene_id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("track_ref", sa.VARCHAR(length=40), nullable=True),
        sa.Column("label", sa.VARCHAR(length=128), nullable=False),
        sa.Column("at_ms", sa.Integer(), nullable=False),
        sa.Column("frame", sa.Integer(), nullable=True),
        sa.Column("gain_db", sa.Float(), nullable=False),
        sa.ForeignKeyConstraint(
            ["scene_id"],
            ["scenes.id"],
            name=op.f("fk_scene_cues_scene_id_scenes"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_scene_cues")),
    )
    with op.batch_alter_table("scene_cues", schema=None) as batch_op:
        batch_op.create_index("ix_scene_cues_scene_id", ["scene_id"], unique=False)


def downgrade() -> None:
    """Downgrade schema."""
    with op.batch_alter_table("scene_cues", schema=None) as batch_op:
        batch_op.drop_index("ix_scene_cues_scene_id")
    op.drop_table("scene_cues")
    with op.batch_alter_table("scene_layers", schema=None) as batch_op:
        batch_op.drop_index("ix_scene_layers_scene_id")
    op.drop_table("scene_layers")
    with op.batch_alter_table("scenes", schema=None) as batch_op:
        batch_op.drop_index("ix_scenes_character_id")
        batch_op.drop_index("ix_scenes_asset_id")
    op.drop_table("scenes")
    with op.batch_alter_table("animations", schema=None) as batch_op:
        batch_op.drop_column("anim_ref")
        batch_op.drop_column("sheet_ref")
