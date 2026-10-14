"""initial schema

Revision ID: 0001
Revises:
Create Date: 2026-10-13 18:31:34.031568

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
import sqlmodel


# revision identifiers, used by Alembic.
revision: str = "0001"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "anim_types",
        sa.Column("id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("name", sa.VARCHAR(length=48), nullable=False),
        sa.Column("category", sa.VARCHAR(length=16), nullable=False),
        sa.Column("loops", sa.Boolean(), nullable=False),
        sa.Column("frames", sa.Integer(), nullable=True),
        sa.Column("fps", sa.Integer(), nullable=True),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_anim_types")),
        sa.UniqueConstraint("name", name="uq_anim_types_name"),
    )
    op.create_table(
        "areas",
        sa.Column("id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("name", sa.VARCHAR(length=64), nullable=False),
        sa.Column("kind", sa.VARCHAR(length=16), nullable=False),
        sa.Column("notes", sa.VARCHAR(length=2048), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_areas")),
        sa.UniqueConstraint("name", name="uq_areas_name"),
    )
    op.create_table(
        "asset_types",
        sa.Column("id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("name", sa.VARCHAR(length=64), nullable=False),
        sa.Column("parent_id", sa.VARCHAR(length=8), nullable=True),
        sa.Column("default_status", sa.VARCHAR(length=16), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["parent_id"],
            ["asset_types.id"],
            name=op.f("fk_asset_types_parent_id_asset_types"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_asset_types")),
    )
    with op.batch_alter_table("asset_types", schema=None) as batch_op:
        batch_op.create_index("ix_asset_types_parent_id", ["parent_id"], unique=False)

    op.create_table(
        "layer_presets",
        sa.Column("id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("name", sa.VARCHAR(length=64), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_layer_presets")),
        sa.UniqueConstraint("name", name="uq_layer_presets_name"),
    )
    op.create_table(
        "status_log",
        sa.Column("id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("owner_kind", sa.VARCHAR(length=16), nullable=False),
        sa.Column("owner_id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("label", sa.VARCHAR(length=160), nullable=False),
        sa.Column("from_status", sa.VARCHAR(length=16), nullable=False),
        sa.Column("to_status", sa.VARCHAR(length=16), nullable=False),
        sa.Column("at", sa.VARCHAR(length=20), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_status_log")),
    )
    with op.batch_alter_table("status_log", schema=None) as batch_op:
        batch_op.create_index(
            "ix_status_log_owner", ["owner_kind", "owner_id"], unique=False
        )

    op.create_table(
        "tags",
        sa.Column("owner_kind", sa.VARCHAR(length=16), nullable=False),
        sa.Column("owner_id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("tag", sa.VARCHAR(length=24), nullable=False),
        sa.PrimaryKeyConstraint("owner_kind", "owner_id", "tag", name=op.f("pk_tags")),
    )
    op.create_table(
        "templates",
        sa.Column("id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("name", sa.VARCHAR(length=64), nullable=False),
        sa.Column("notes", sa.VARCHAR(length=1024), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_templates")),
        sa.UniqueConstraint("name", name="uq_templates_name"),
    )
    op.create_table(
        "assets",
        sa.Column("id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("name", sa.VARCHAR(length=64), nullable=False),
        sa.Column("type_id", sa.VARCHAR(length=8), nullable=True),
        sa.Column("status", sa.VARCHAR(length=16), nullable=False),
        sa.Column("priority", sa.VARCHAR(length=8), nullable=False),
        sa.Column("w", sa.Integer(), nullable=True),
        sa.Column("h", sa.Integer(), nullable=True),
        sa.Column("source_kind", sa.VARCHAR(length=16), nullable=True),
        sa.Column("source_ref", sa.VARCHAR(length=1024), nullable=True),
        sa.Column("source_project", sa.VARCHAR(length=1024), nullable=True),
        sa.Column("artist", sa.VARCHAR(length=128), nullable=False),
        sa.Column("license", sa.VARCHAR(length=128), nullable=False),
        sa.Column("notes", sa.VARCHAR(length=2048), nullable=False),
        sa.Column("created", sa.VARCHAR(length=20), nullable=False),
        sa.Column("updated", sa.VARCHAR(length=20), nullable=False),
        sa.ForeignKeyConstraint(
            ["type_id"],
            ["asset_types.id"],
            name=op.f("fk_assets_type_id_asset_types"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_assets")),
    )
    with op.batch_alter_table("assets", schema=None) as batch_op:
        batch_op.create_index("ix_assets_type_id", ["type_id"], unique=False)

    op.create_table(
        "backgrounds",
        sa.Column("id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("area_id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("name", sa.VARCHAR(length=64), nullable=False),
        sa.Column("type", sa.VARCHAR(length=16), nullable=False),
        sa.Column("depth", sa.Integer(), nullable=False),
        sa.Column("w", sa.Integer(), nullable=True),
        sa.Column("h", sa.Integer(), nullable=True),
        sa.Column("tileable", sa.Boolean(), nullable=False),
        sa.Column("variant", sa.VARCHAR(length=32), nullable=False),
        sa.Column("status", sa.VARCHAR(length=16), nullable=False),
        sa.Column("priority", sa.VARCHAR(length=8), nullable=False),
        sa.Column("source_kind", sa.VARCHAR(length=16), nullable=True),
        sa.Column("source_ref", sa.VARCHAR(length=1024), nullable=True),
        sa.Column("source_project", sa.VARCHAR(length=1024), nullable=True),
        sa.Column("artist", sa.VARCHAR(length=128), nullable=False),
        sa.Column("license", sa.VARCHAR(length=128), nullable=False),
        sa.Column("notes", sa.VARCHAR(length=2048), nullable=False),
        sa.Column("created", sa.VARCHAR(length=20), nullable=False),
        sa.Column("updated", sa.VARCHAR(length=20), nullable=False),
        sa.ForeignKeyConstraint(
            ["area_id"],
            ["areas.id"],
            name=op.f("fk_backgrounds_area_id_areas"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_backgrounds")),
    )
    with op.batch_alter_table("backgrounds", schema=None) as batch_op:
        batch_op.create_index("ix_backgrounds_area_id", ["area_id"], unique=False)

    op.create_table(
        "characters",
        sa.Column("id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("name", sa.VARCHAR(length=64), nullable=False),
        sa.Column("description", sa.VARCHAR(length=2048), nullable=False),
        sa.Column("role", sa.VARCHAR(length=16), nullable=False),
        sa.Column("directions", sa.Integer(), nullable=False),
        sa.Column("template_id", sa.VARCHAR(length=8), nullable=True),
        sa.Column("variant_of", sa.VARCHAR(length=8), nullable=True),
        sa.Column("portrait_kind", sa.VARCHAR(length=16), nullable=True),
        sa.Column("portrait_ref", sa.VARCHAR(length=1024), nullable=True),
        sa.Column("portrait_project", sa.VARCHAR(length=1024), nullable=True),
        sa.Column("artist", sa.VARCHAR(length=128), nullable=False),
        sa.Column("license", sa.VARCHAR(length=128), nullable=False),
        sa.Column("notes", sa.VARCHAR(length=2048), nullable=False),
        sa.Column("created", sa.VARCHAR(length=20), nullable=False),
        sa.Column("updated", sa.VARCHAR(length=20), nullable=False),
        sa.CheckConstraint(
            "directions IN (1, 2, 4, 8)", name=op.f("ck_characters_directions")
        ),
        sa.ForeignKeyConstraint(
            ["template_id"],
            ["templates.id"],
            name=op.f("fk_characters_template_id_templates"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["variant_of"],
            ["characters.id"],
            name=op.f("fk_characters_variant_of_characters"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_characters")),
    )
    with op.batch_alter_table("characters", schema=None) as batch_op:
        batch_op.create_index(
            "ix_characters_template_id", ["template_id"], unique=False
        )

    op.create_table(
        "layer_preset_layers",
        sa.Column("id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("preset_id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("name", sa.VARCHAR(length=64), nullable=False),
        sa.Column("type", sa.VARCHAR(length=16), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["preset_id"],
            ["layer_presets.id"],
            name=op.f("fk_layer_preset_layers_preset_id_layer_presets"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_layer_preset_layers")),
    )
    with op.batch_alter_table("layer_preset_layers", schema=None) as batch_op:
        batch_op.create_index(
            "ix_layer_preset_layers_preset_id", ["preset_id"], unique=False
        )

    op.create_table(
        "template_anims",
        sa.Column("template_id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("anim_type_id", sa.VARCHAR(length=8), nullable=False),
        sa.ForeignKeyConstraint(
            ["anim_type_id"],
            ["anim_types.id"],
            name=op.f("fk_template_anims_anim_type_id_anim_types"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["template_id"],
            ["templates.id"],
            name=op.f("fk_template_anims_template_id_templates"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint(
            "template_id", "anim_type_id", name=op.f("pk_template_anims")
        ),
    )
    op.create_table(
        "animations",
        sa.Column("id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("character_id", sa.VARCHAR(length=8), nullable=True),
        sa.Column("asset_id", sa.VARCHAR(length=8), nullable=True),
        sa.Column("anim_type_id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("direction", sa.VARCHAR(length=16), nullable=False),
        sa.Column("status", sa.VARCHAR(length=16), nullable=False),
        sa.Column("priority", sa.VARCHAR(length=8), nullable=False),
        sa.Column("source_kind", sa.VARCHAR(length=16), nullable=True),
        sa.Column("source_ref", sa.VARCHAR(length=1024), nullable=True),
        sa.Column("source_project", sa.VARCHAR(length=1024), nullable=True),
        sa.Column("frames", sa.Integer(), nullable=True),
        sa.Column("fps", sa.Integer(), nullable=True),
        sa.Column("frame_w", sa.Integer(), nullable=True),
        sa.Column("frame_h", sa.Integer(), nullable=True),
        sa.Column("notes", sa.VARCHAR(length=2048), nullable=False),
        sa.Column("created", sa.VARCHAR(length=20), nullable=False),
        sa.Column("updated", sa.VARCHAR(length=20), nullable=False),
        sa.CheckConstraint(
            "(character_id IS NULL) != (asset_id IS NULL)",
            name=op.f("ck_animations_one_owner"),
        ),
        sa.ForeignKeyConstraint(
            ["anim_type_id"],
            ["anim_types.id"],
            name=op.f("fk_animations_anim_type_id_anim_types"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["asset_id"],
            ["assets.id"],
            name=op.f("fk_animations_asset_id_assets"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["character_id"],
            ["characters.id"],
            name=op.f("fk_animations_character_id_characters"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_animations")),
        sa.UniqueConstraint(
            "asset_id", "anim_type_id", "direction", name="uq_animations_asset_slot"
        ),
        sa.UniqueConstraint(
            "character_id",
            "anim_type_id",
            "direction",
            name="uq_animations_character_slot",
        ),
    )
    with op.batch_alter_table("animations", schema=None) as batch_op:
        batch_op.create_index("ix_animations_asset_id", ["asset_id"], unique=False)
        batch_op.create_index(
            "ix_animations_character_id", ["character_id"], unique=False
        )

    op.create_table(
        "character_req",
        sa.Column("character_id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("anim_type_id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("mode", sa.VARCHAR(length=8), nullable=False),
        sa.CheckConstraint(
            "mode IN ('add', 'remove')", name=op.f("ck_character_req_mode")
        ),
        sa.ForeignKeyConstraint(
            ["anim_type_id"],
            ["anim_types.id"],
            name=op.f("fk_character_req_anim_type_id_anim_types"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["character_id"],
            ["characters.id"],
            name=op.f("fk_character_req_character_id_characters"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint(
            "character_id", "anim_type_id", name=op.f("pk_character_req")
        ),
    )

    _seed()


def _seed() -> None:
    """The lists a new catalog starts with; all of them are editable afterwards."""
    from asset_workbench.catalog import seed

    def table(name: str, *columns: str):
        return sa.table(name, *[sa.column(c) for c in columns])

    op.bulk_insert(
        table("anim_types", "id", "name", "category", "loops", "frames", "fps", "position"),
        seed.anim_types(),
    )
    op.bulk_insert(
        table("asset_types", "id", "name", "parent_id", "default_status", "position"),
        seed.asset_types(),
    )
    presets = seed.layer_presets()
    op.bulk_insert(table("layer_presets", "id", "name"), [{"id": p["id"], "name": p["name"]} for p in presets])
    op.bulk_insert(
        table("layer_preset_layers", "id", "preset_id", "name", "type", "position"),
        [layer for p in presets for layer in p["layers"]],
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table("character_req")
    with op.batch_alter_table("animations", schema=None) as batch_op:
        batch_op.drop_index("ix_animations_character_id")
        batch_op.drop_index("ix_animations_asset_id")

    op.drop_table("animations")
    op.drop_table("template_anims")
    with op.batch_alter_table("layer_preset_layers", schema=None) as batch_op:
        batch_op.drop_index("ix_layer_preset_layers_preset_id")

    op.drop_table("layer_preset_layers")
    with op.batch_alter_table("characters", schema=None) as batch_op:
        batch_op.drop_index("ix_characters_template_id")

    op.drop_table("characters")
    with op.batch_alter_table("backgrounds", schema=None) as batch_op:
        batch_op.drop_index("ix_backgrounds_area_id")

    op.drop_table("backgrounds")
    with op.batch_alter_table("assets", schema=None) as batch_op:
        batch_op.drop_index("ix_assets_type_id")

    op.drop_table("assets")
    op.drop_table("templates")
    op.drop_table("tags")
    with op.batch_alter_table("status_log", schema=None) as batch_op:
        batch_op.drop_index("ix_status_log_owner")

    op.drop_table("status_log")
    op.drop_table("layer_presets")
    with op.batch_alter_table("asset_types", schema=None) as batch_op:
        batch_op.drop_index("ix_asset_types_parent_id")

    op.drop_table("asset_types")
    op.drop_table("areas")
    op.drop_table("anim_types")
