"""The catalog's schema and the lists a new catalog starts with.

The history before 2026-11-19 (revisions 0001-0030) was flattened into this one: the files
then at 0030 were restamped 0001 and their tables left as they were. A change to an entity
is a new revision on top of this, ``0002`` onwards.

Revision ID: 0001
Revises:
Create Date: 2026-11-19

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0001"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "activity_counts",
        sa.Column("day", sa.VARCHAR(length=10), nullable=False),
        sa.Column("project", sa.VARCHAR(length=1000), nullable=False),
        sa.Column("kind", sa.VARCHAR(length=40), nullable=False),
        sa.Column("n", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("day", "project", "kind", name=op.f("pk_activity_counts")),
    )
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
        "game_info",
        sa.Column("id", sa.Integer(), autoincrement=False, nullable=False),
        sa.Column("view", sa.VARCHAR(length=16), nullable=True),
        sa.CheckConstraint(
            "view IN ('side', 'top_down', 'isometric')", name=op.f("ck_game_info_view")
        ),
        sa.CheckConstraint("id = 1", name=op.f("ck_game_info_one_row")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_game_info")),
    )
    op.create_table(
        "layer_presets",
        sa.Column("id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("name", sa.VARCHAR(length=64), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_layer_presets")),
        sa.UniqueConstraint("name", name="uq_layer_presets_name"),
    )
    op.create_table(
        "library_collections",
        sa.Column("id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("name", sa.VARCHAR(length=60), nullable=False),
        sa.Column("name_key", sa.VARCHAR(length=60), nullable=False),
        sa.Column("query", sa.VARCHAR(length=500), nullable=False),
        sa.Column("created", sa.VARCHAR(length=40), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_library_collections")),
        sa.UniqueConstraint("name_key", name=op.f("uq_library_collections_name_key")),
        sa.UniqueConstraint("position", name=op.f("uq_library_collections_position")),
    )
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
        sa.Column("state", sa.VARCHAR(length=12), server_default="kept", nullable=False),
        sa.Column("extra", sa.JSON(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_library_entries")),
        sa.UniqueConstraint("position", name=op.f("uq_library_entries_position")),
    )
    with op.batch_alter_table("library_entries", schema=None) as batch_op:
        batch_op.create_index("ix_library_entries_project", ["project"], unique=False)
        batch_op.create_index("ix_library_entries_render_id", ["render_id"], unique=False)
        batch_op.create_index("ix_library_entries_state", ["state"], unique=False)
        batch_op.create_index("ux_library_entries_file", ["file"], unique=True)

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
        "prompt_styles",
        sa.Column("id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("name", sa.VARCHAR(length=60), nullable=False),
        sa.Column("name_key", sa.VARCHAR(length=60), nullable=False),
        sa.Column("line", sa.VARCHAR(length=4000), nullable=False),
        sa.Column("project", sa.VARCHAR(length=200), nullable=False),
        sa.Column("created", sa.VARCHAR(length=40), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_prompt_styles")),
        sa.UniqueConstraint("name_key", name=op.f("uq_prompt_styles_name_key")),
        sa.UniqueConstraint("position", name=op.f("uq_prompt_styles_position")),
    )
    op.create_table(
        "saved_prompts",
        sa.Column("id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("prompt", sa.VARCHAR(length=4000), nullable=False),
        sa.Column("key", sa.VARCHAR(length=4000), nullable=False),
        sa.Column("label", sa.VARCHAR(length=200), nullable=False),
        sa.Column("project", sa.VARCHAR(length=200), nullable=False),
        sa.Column("created", sa.VARCHAR(length=40), nullable=False),
        sa.Column("parent_id", sa.VARCHAR(length=8), nullable=True),
        sa.Column("lyrics", sa.VARCHAR(length=8000), nullable=True),
        sa.ForeignKeyConstraint(
            ["parent_id"],
            ["saved_prompts.id"],
            name=op.f("fk_saved_prompts_parent_id_saved_prompts"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_saved_prompts")),
        sa.UniqueConstraint("key", name=op.f("uq_saved_prompts_key")),
        sa.UniqueConstraint("position", name=op.f("uq_saved_prompts_position")),
    )
    with op.batch_alter_table("saved_prompts", schema=None) as batch_op:
        batch_op.create_index("ix_saved_prompts_parent_id", ["parent_id"], unique=False)
        batch_op.create_index("ix_saved_prompts_project", ["project"], unique=False)

    op.create_table(
        "saved_searches",
        sa.Column("id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("name", sa.VARCHAR(length=60), nullable=False),
        sa.Column("name_key", sa.VARCHAR(length=60), nullable=False),
        sa.Column("query", sa.VARCHAR(length=500), nullable=False),
        sa.Column("created", sa.VARCHAR(length=40), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_saved_searches")),
        sa.UniqueConstraint("name_key", name=op.f("uq_saved_searches_name_key")),
        sa.UniqueConstraint("position", name=op.f("uq_saved_searches_position")),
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
        batch_op.create_index("ix_status_log_owner", ["owner_kind", "owner_id"], unique=False)

    op.create_table(
        "tags",
        sa.Column("id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("name", sa.VARCHAR(length=24), nullable=False),
        sa.Column("made", sa.Boolean(), server_default=sa.text("0"), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_tags")),
        sa.UniqueConstraint("name", name=op.f("uq_tags_name")),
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
        sa.Column("grip_x", sa.Float(), nullable=True),
        sa.Column("grip_y", sa.Float(), nullable=True),
        sa.Column("slot_id", sa.VARCHAR(length=8), nullable=True),
        sa.Column("usually", sa.VARCHAR(length=12), nullable=True),
        sa.Column("layer", sa.VARCHAR(length=8), nullable=True),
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
        sa.Column("scroll", sa.Float(), nullable=True),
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
            ["area_id"], ["areas.id"], name=op.f("fk_backgrounds_area_id_areas"), ondelete="CASCADE"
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
        sa.Column("variation_label", sa.VARCHAR(length=64), nullable=True),
        sa.Column("standing_height", sa.Integer(), nullable=True),
        sa.Column("portrait_kind", sa.VARCHAR(length=16), nullable=True),
        sa.Column("portrait_ref", sa.VARCHAR(length=1024), nullable=True),
        sa.Column("portrait_project", sa.VARCHAR(length=1024), nullable=True),
        sa.Column("artist", sa.VARCHAR(length=128), nullable=False),
        sa.Column("license", sa.VARCHAR(length=128), nullable=False),
        sa.Column("notes", sa.VARCHAR(length=2048), nullable=False),
        sa.Column("created", sa.VARCHAR(length=20), nullable=False),
        sa.Column("updated", sa.VARCHAR(length=20), nullable=False),
        sa.CheckConstraint("directions IN (1, 2, 4, 8)", name=op.f("ck_characters_directions")),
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
        batch_op.create_index("ix_characters_template_id", ["template_id"], unique=False)

    op.create_table(
        "item_slots",
        sa.Column("id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("name", sa.VARCHAR(length=48), nullable=False),
        sa.Column("point", sa.VARCHAR(length=32), nullable=True),
        sa.Column("layer", sa.VARCHAR(length=8), nullable=False),
        sa.Column("drawn_only", sa.Boolean(), nullable=False),
        sa.Column("type_id", sa.VARCHAR(length=8), nullable=True),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.CheckConstraint("layer IN ('front', 'behind')", name=op.f("ck_item_slots_layer")),
        sa.ForeignKeyConstraint(
            ["type_id"],
            ["asset_types.id"],
            name=op.f("fk_item_slots_type_id_asset_types"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_item_slots")),
        sa.UniqueConstraint("name", name="uq_item_slots_name"),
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
        batch_op.create_index("ix_layer_preset_layers_preset_id", ["preset_id"], unique=False)

    op.create_table(
        "levels",
        sa.Column("id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("area_id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("w", sa.Integer(), nullable=False),
        sa.Column("h", sa.Integer(), nullable=False),
        sa.Column("view_w", sa.Integer(), nullable=False),
        sa.Column("view_h", sa.Integer(), nullable=False),
        sa.Column("tile", sa.Integer(), nullable=False),
        sa.Column("actor_h", sa.Integer(), nullable=False),
        sa.Column("doc", sa.Text(), nullable=False),
        sa.Column("created", sa.VARCHAR(length=20), nullable=False),
        sa.Column("updated", sa.VARCHAR(length=20), nullable=False),
        sa.ForeignKeyConstraint(
            ["area_id"], ["areas.id"], name=op.f("fk_levels_area_id_areas"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_levels")),
        sa.UniqueConstraint("area_id", name="uq_levels_area_id"),
    )
    op.create_table(
        "library_tags",
        sa.Column("entry_id", sa.VARCHAR(length=40), nullable=False),
        sa.Column("tag_id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("ordinal", sa.Integer(), nullable=False),
        sa.Column("source", sa.VARCHAR(length=8), server_default=sa.text("'hand'"), nullable=False),
        sa.ForeignKeyConstraint(
            ["entry_id"],
            ["library_entries.id"],
            name=op.f("fk_library_tags_entry_id_library_entries"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["tag_id"], ["tags.id"], name=op.f("fk_library_tags_tag_id_tags"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("entry_id", "tag_id", name=op.f("pk_library_tags")),
    )
    with op.batch_alter_table("library_tags", schema=None) as batch_op:
        batch_op.create_index("ix_library_tags_tag_id", ["tag_id"], unique=False)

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

    op.create_table(
        "look_tags",
        sa.Column("look_id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("tag_id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("ordinal", sa.Integer(), nullable=False),
        sa.Column("source", sa.VARCHAR(length=8), server_default=sa.text("'hand'"), nullable=False),
        sa.Column("role", sa.VARCHAR(length=8), server_default=sa.text("'kept'"), nullable=False),
        sa.ForeignKeyConstraint(
            ["tag_id"], ["tags.id"], name=op.f("fk_look_tags_tag_id_tags"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("look_id", "tag_id", name=op.f("pk_look_tags")),
    )
    with op.batch_alter_table("look_tags", schema=None) as batch_op:
        batch_op.create_index("ix_look_tags_tag_id", ["tag_id"], unique=False)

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
            "ix_prompt_outputs_item", ["kind", "project", "item_id"], unique=False
        )
        batch_op.create_index(
            "ux_prompt_outputs_pair", ["prompt_id", "kind", "project", "item_id"], unique=True
        )

    op.create_table(
        "prompt_tags",
        sa.Column("prompt_id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("tag_id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("ordinal", sa.Integer(), nullable=False),
        sa.Column("source", sa.VARCHAR(length=8), server_default=sa.text("'hand'"), nullable=False),
        sa.ForeignKeyConstraint(
            ["prompt_id"],
            ["saved_prompts.id"],
            name=op.f("fk_prompt_tags_prompt_id_saved_prompts"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["tag_id"], ["tags.id"], name=op.f("fk_prompt_tags_tag_id_tags"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("prompt_id", "tag_id", name=op.f("pk_prompt_tags")),
    )
    with op.batch_alter_table("prompt_tags", schema=None) as batch_op:
        batch_op.create_index("ix_prompt_tags_tag_id", ["tag_id"], unique=False)

    op.create_table(
        "prompt_versions",
        sa.Column("id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("prompt_id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("prompt", sa.VARCHAR(length=4000), nullable=False),
        sa.Column("label", sa.VARCHAR(length=200), nullable=False),
        sa.Column("created", sa.VARCHAR(length=40), nullable=False),
        sa.Column("note", sa.VARCHAR(length=80), nullable=False),
        sa.ForeignKeyConstraint(
            ["prompt_id"],
            ["saved_prompts.id"],
            name=op.f("fk_prompt_versions_prompt_id_saved_prompts"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_prompt_versions")),
    )
    with op.batch_alter_table("prompt_versions", schema=None) as batch_op:
        batch_op.create_index(
            "ix_prompt_versions_prompt_id", ["prompt_id", "created"], unique=False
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
        "tag_aliases",
        sa.Column("alias", sa.VARCHAR(length=24), nullable=False),
        sa.Column("tag_id", sa.VARCHAR(length=8), nullable=False),
        sa.ForeignKeyConstraint(
            ["tag_id"], ["tags.id"], name=op.f("fk_tag_aliases_tag_id_tags"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("alias", name=op.f("pk_tag_aliases")),
    )
    with op.batch_alter_table("tag_aliases", schema=None) as batch_op:
        batch_op.create_index("ix_tag_aliases_tag_id", ["tag_id"], unique=False)

    op.create_table(
        "tag_pairs",
        sa.Column("a_id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("b_id", sa.VARCHAR(length=8), nullable=False),
        sa.CheckConstraint("a_id < b_id", name=op.f("ck_tag_pairs_ordered")),
        sa.ForeignKeyConstraint(
            ["a_id"], ["tags.id"], name=op.f("fk_tag_pairs_a_id_tags"), ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["b_id"], ["tags.id"], name=op.f("fk_tag_pairs_b_id_tags"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("a_id", "b_id", name=op.f("pk_tag_pairs")),
    )
    with op.batch_alter_table("tag_pairs", schema=None) as batch_op:
        batch_op.create_index("ix_tag_pairs_b_id", ["b_id"], unique=False)

    op.create_table(
        "tag_rules",
        sa.Column("id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("field", sa.VARCHAR(length=16), nullable=False),
        sa.Column("op", sa.VARCHAR(length=16), nullable=False),
        sa.Column("value", sa.VARCHAR(length=120), nullable=False),
        sa.Column("tag_id", sa.VARCHAR(length=8), nullable=False),
        sa.ForeignKeyConstraint(
            ["tag_id"], ["tags.id"], name=op.f("fk_tag_rules_tag_id_tags"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_tag_rules")),
    )
    with op.batch_alter_table("tag_rules", schema=None) as batch_op:
        batch_op.create_index("ix_tag_rules_tag_id", ["tag_id"], unique=False)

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
        sa.PrimaryKeyConstraint("template_id", "anim_type_id", name=op.f("pk_template_anims")),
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
        sa.Column("sheet_ref", sa.VARCHAR(length=40), nullable=True),
        sa.Column("anim_name", sa.VARCHAR(length=64), nullable=True),
        sa.Column("anim_ref", sa.VARCHAR(length=40), nullable=True),
        sa.Column("notes", sa.VARCHAR(length=2048), nullable=False),
        sa.Column("created", sa.VARCHAR(length=20), nullable=False),
        sa.Column("updated", sa.VARCHAR(length=20), nullable=False),
        sa.CheckConstraint(
            "(character_id IS NULL) != (asset_id IS NULL)", name=op.f("ck_animations_one_owner")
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
            "character_id", "anim_type_id", "direction", name="uq_animations_character_slot"
        ),
    )
    with op.batch_alter_table("animations", schema=None) as batch_op:
        batch_op.create_index("ix_animations_asset_id", ["asset_id"], unique=False)
        batch_op.create_index("ix_animations_character_id", ["character_id"], unique=False)

    op.create_table(
        "asset_tags",
        sa.Column("asset_id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("tag_id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("ordinal", sa.Integer(), nullable=False),
        sa.Column("source", sa.VARCHAR(length=8), server_default=sa.text("'hand'"), nullable=False),
        sa.ForeignKeyConstraint(
            ["asset_id"],
            ["assets.id"],
            name=op.f("fk_asset_tags_asset_id_assets"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["tag_id"], ["tags.id"], name=op.f("fk_asset_tags_tag_id_tags"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("asset_id", "tag_id", name=op.f("pk_asset_tags")),
    )
    with op.batch_alter_table("asset_tags", schema=None) as batch_op:
        batch_op.create_index("ix_asset_tags_tag_id", ["tag_id"], unique=False)

    op.create_table(
        "background_tags",
        sa.Column("background_id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("tag_id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("ordinal", sa.Integer(), nullable=False),
        sa.Column("source", sa.VARCHAR(length=8), server_default=sa.text("'hand'"), nullable=False),
        sa.ForeignKeyConstraint(
            ["background_id"],
            ["backgrounds.id"],
            name=op.f("fk_background_tags_background_id_backgrounds"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["tag_id"], ["tags.id"], name=op.f("fk_background_tags_tag_id_tags"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("background_id", "tag_id", name=op.f("pk_background_tags")),
    )
    with op.batch_alter_table("background_tags", schema=None) as batch_op:
        batch_op.create_index("ix_background_tags_tag_id", ["tag_id"], unique=False)

    op.create_table(
        "character_boards",
        sa.Column("id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("character_id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("project", sa.VARCHAR(length=1024), nullable=False),
        sa.Column("board_id", sa.VARCHAR(length=16), nullable=False),
        sa.Column("item_ids", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(
            ["character_id"],
            ["characters.id"],
            name=op.f("fk_character_boards_character_id_characters"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_character_boards")),
    )
    with op.batch_alter_table("character_boards", schema=None) as batch_op:
        batch_op.create_index("ix_character_boards_character_id", ["character_id"], unique=False)

    op.create_table(
        "character_items",
        sa.Column("character_id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("slot_id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("asset_id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("how", sa.VARCHAR(length=12), nullable=False),
        sa.Column("layer", sa.VARCHAR(length=8), nullable=False),
        sa.Column("loop_ref", sa.VARCHAR(length=40), nullable=True),
        sa.CheckConstraint("how IN ('attached', 'drawn_in')", name=op.f("ck_character_items_how")),
        sa.CheckConstraint("layer IN ('front', 'behind')", name=op.f("ck_character_items_layer")),
        sa.ForeignKeyConstraint(
            ["asset_id"],
            ["assets.id"],
            name=op.f("fk_character_items_asset_id_assets"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["character_id"],
            ["characters.id"],
            name=op.f("fk_character_items_character_id_characters"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["slot_id"],
            ["item_slots.id"],
            name=op.f("fk_character_items_slot_id_item_slots"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("character_id", "slot_id", name=op.f("pk_character_items")),
    )
    with op.batch_alter_table("character_items", schema=None) as batch_op:
        batch_op.create_index("ix_character_items_asset_id", ["asset_id"], unique=False)

    op.create_table(
        "character_refs",
        sa.Column("id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("character_id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("kind", sa.VARCHAR(length=16), nullable=False),
        sa.Column("ref", sa.VARCHAR(length=1024), nullable=False),
        sa.Column("project", sa.VARCHAR(length=1024), nullable=True),
        sa.Column("role", sa.VARCHAR(length=16), server_default="reference", nullable=False),
        sa.Column("caption", sa.VARCHAR(length=120), server_default="", nullable=False),
        sa.ForeignKeyConstraint(
            ["character_id"],
            ["characters.id"],
            name=op.f("fk_character_refs_character_id_characters"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_character_refs")),
    )
    with op.batch_alter_table("character_refs", schema=None) as batch_op:
        batch_op.create_index("ix_character_refs_character_id", ["character_id"], unique=False)

    op.create_table(
        "character_relations",
        sa.Column("id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("from_id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("to_id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("kind", sa.VARCHAR(length=8), nullable=False),
        sa.Column("label", sa.VARCHAR(length=80), nullable=False),
        sa.Column("mutual", sa.Boolean(), nullable=False),
        sa.Column("note", sa.Text(), nullable=False),
        sa.Column("created", sa.VARCHAR(length=20), nullable=False),
        sa.Column("updated", sa.VARCHAR(length=20), nullable=False),
        sa.CheckConstraint(
            "kind IN ('family', 'friend', 'ally', 'rival', 'enemy', 'mentor', 'serves', 'other')",
            name=op.f("ck_character_relations_kind"),
        ),
        sa.CheckConstraint("from_id != to_id", name=op.f("ck_character_relations_two_ends")),
        sa.ForeignKeyConstraint(
            ["from_id"],
            ["characters.id"],
            name=op.f("fk_character_relations_from_id_characters"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["to_id"],
            ["characters.id"],
            name=op.f("fk_character_relations_to_id_characters"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_character_relations")),
        sa.UniqueConstraint("from_id", "to_id", name="uq_character_relations_from_id_to_id"),
    )
    with op.batch_alter_table("character_relations", schema=None) as batch_op:
        batch_op.create_index("ix_character_relations_to_id", ["to_id"], unique=False)

    op.create_table(
        "character_req",
        sa.Column("character_id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("anim_type_id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("mode", sa.VARCHAR(length=8), nullable=False),
        sa.CheckConstraint("mode IN ('add', 'remove')", name=op.f("ck_character_req_mode")),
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
        sa.PrimaryKeyConstraint("character_id", "anim_type_id", name=op.f("pk_character_req")),
    )
    op.create_table(
        "character_sounds",
        sa.Column("id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("character_id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("anim_type_id", sa.VARCHAR(length=8), nullable=True),
        sa.Column("voice", sa.VARCHAR(length=48), nullable=True),
        sa.Column("track_ref", sa.VARCHAR(length=40), nullable=False),
        sa.Column("frame", sa.Integer(), nullable=True),
        sa.Column("gain_db", sa.Float(), nullable=False),
        sa.CheckConstraint(
            "(anim_type_id IS NULL) != (voice IS NULL)", name=op.f("ck_character_sounds_one_action")
        ),
        sa.ForeignKeyConstraint(
            ["anim_type_id"],
            ["anim_types.id"],
            name=op.f("fk_character_sounds_anim_type_id_anim_types"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["character_id"],
            ["characters.id"],
            name=op.f("fk_character_sounds_character_id_characters"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_character_sounds")),
    )
    with op.batch_alter_table("character_sounds", schema=None) as batch_op:
        batch_op.create_index("ix_character_sounds_character_id", ["character_id"], unique=False)

    op.create_table(
        "character_tags",
        sa.Column("character_id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("tag_id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("ordinal", sa.Integer(), nullable=False),
        sa.Column("source", sa.VARCHAR(length=8), server_default=sa.text("'hand'"), nullable=False),
        sa.ForeignKeyConstraint(
            ["character_id"],
            ["characters.id"],
            name=op.f("fk_character_tags_character_id_characters"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["tag_id"], ["tags.id"], name=op.f("fk_character_tags_tag_id_tags"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("character_id", "tag_id", name=op.f("pk_character_tags")),
    )
    with op.batch_alter_table("character_tags", schema=None) as batch_op:
        batch_op.create_index("ix_character_tags_tag_id", ["tag_id"], unique=False)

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
            ["asset_id"], ["assets.id"], name=op.f("fk_scenes_asset_id_assets"), ondelete="CASCADE"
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
    _seed()


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table("dialog_lines")
    with op.batch_alter_table("scene_layers", schema=None) as batch_op:
        batch_op.drop_index("ix_scene_layers_scene_id")

    op.drop_table("scene_layers")
    with op.batch_alter_table("scene_cues", schema=None) as batch_op:
        batch_op.drop_index("ix_scene_cues_scene_id")

    op.drop_table("scene_cues")
    op.drop_table("quest_step_who")
    op.drop_table("dialogs")
    with op.batch_alter_table("scenes", schema=None) as batch_op:
        batch_op.drop_index("ix_scenes_character_id")
        batch_op.drop_index("ix_scenes_asset_id")

    op.drop_table("scenes")
    op.drop_table("quest_steps")
    op.drop_table("quest_relations")
    with op.batch_alter_table("character_tags", schema=None) as batch_op:
        batch_op.drop_index("ix_character_tags_tag_id")

    op.drop_table("character_tags")
    with op.batch_alter_table("character_sounds", schema=None) as batch_op:
        batch_op.drop_index("ix_character_sounds_character_id")

    op.drop_table("character_sounds")
    op.drop_table("character_req")
    with op.batch_alter_table("character_relations", schema=None) as batch_op:
        batch_op.drop_index("ix_character_relations_to_id")

    op.drop_table("character_relations")
    with op.batch_alter_table("character_refs", schema=None) as batch_op:
        batch_op.drop_index("ix_character_refs_character_id")

    op.drop_table("character_refs")
    with op.batch_alter_table("character_items", schema=None) as batch_op:
        batch_op.drop_index("ix_character_items_asset_id")

    op.drop_table("character_items")
    with op.batch_alter_table("character_boards", schema=None) as batch_op:
        batch_op.drop_index("ix_character_boards_character_id")

    op.drop_table("character_boards")
    with op.batch_alter_table("background_tags", schema=None) as batch_op:
        batch_op.drop_index("ix_background_tags_tag_id")

    op.drop_table("background_tags")
    with op.batch_alter_table("asset_tags", schema=None) as batch_op:
        batch_op.drop_index("ix_asset_tags_tag_id")

    op.drop_table("asset_tags")
    with op.batch_alter_table("animations", schema=None) as batch_op:
        batch_op.drop_index("ix_animations_character_id")
        batch_op.drop_index("ix_animations_asset_id")

    op.drop_table("animations")
    op.drop_table("template_anims")
    with op.batch_alter_table("tag_rules", schema=None) as batch_op:
        batch_op.drop_index("ix_tag_rules_tag_id")

    op.drop_table("tag_rules")
    with op.batch_alter_table("tag_pairs", schema=None) as batch_op:
        batch_op.drop_index("ix_tag_pairs_b_id")

    op.drop_table("tag_pairs")
    with op.batch_alter_table("tag_aliases", schema=None) as batch_op:
        batch_op.drop_index("ix_tag_aliases_tag_id")

    op.drop_table("tag_aliases")
    op.drop_table("quests")
    with op.batch_alter_table("prompt_versions", schema=None) as batch_op:
        batch_op.drop_index("ix_prompt_versions_prompt_id")

    op.drop_table("prompt_versions")
    with op.batch_alter_table("prompt_tags", schema=None) as batch_op:
        batch_op.drop_index("ix_prompt_tags_tag_id")

    op.drop_table("prompt_tags")
    with op.batch_alter_table("prompt_outputs", schema=None) as batch_op:
        batch_op.drop_index("ux_prompt_outputs_pair")
        batch_op.drop_index("ix_prompt_outputs_item")

    op.drop_table("prompt_outputs")
    with op.batch_alter_table("look_tags", schema=None) as batch_op:
        batch_op.drop_index("ix_look_tags_tag_id")

    op.drop_table("look_tags")
    with op.batch_alter_table("lineage_links", schema=None) as batch_op:
        batch_op.drop_index("ux_lineage_links_child")
        batch_op.drop_index("ix_lineage_links_parent")

    op.drop_table("lineage_links")
    with op.batch_alter_table("library_tags", schema=None) as batch_op:
        batch_op.drop_index("ix_library_tags_tag_id")

    op.drop_table("library_tags")
    op.drop_table("levels")
    with op.batch_alter_table("layer_preset_layers", schema=None) as batch_op:
        batch_op.drop_index("ix_layer_preset_layers_preset_id")

    op.drop_table("layer_preset_layers")
    op.drop_table("item_slots")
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
    op.drop_table("saved_searches")
    with op.batch_alter_table("saved_prompts", schema=None) as batch_op:
        batch_op.drop_index("ix_saved_prompts_project")
        batch_op.drop_index("ix_saved_prompts_parent_id")

    op.drop_table("saved_prompts")
    op.drop_table("prompt_styles")
    with op.batch_alter_table("lineage_items", schema=None) as batch_op:
        batch_op.drop_index("ux_lineage_items_ref")
        batch_op.drop_index("ix_lineage_items_project")

    op.drop_table("lineage_items")
    with op.batch_alter_table("library_entries", schema=None) as batch_op:
        batch_op.drop_index("ux_library_entries_file")
        batch_op.drop_index("ix_library_entries_state")
        batch_op.drop_index("ix_library_entries_render_id")
        batch_op.drop_index("ix_library_entries_project")

    op.drop_table("library_entries")
    op.drop_table("library_collections")
    op.drop_table("layer_presets")
    op.drop_table("game_info")
    with op.batch_alter_table("asset_types", schema=None) as batch_op:
        batch_op.drop_index("ix_asset_types_parent_id")

    op.drop_table("asset_types")
    op.drop_table("areas")
    op.drop_table("anim_types")
    op.drop_table("acts")
    with op.batch_alter_table("activity_events", schema=None) as batch_op:
        batch_op.drop_index("ix_activity_events_project")
        batch_op.drop_index("ix_activity_events_at")

    op.drop_table("activity_events")
    op.drop_table("activity_counts")


def _seed() -> None:
    """The lists a new catalog starts with; all of them are editable afterwards. The ids are
    derived from the names, so these are exactly the rows an empty catalog reads as."""
    from asset_workbench.catalog import seed

    def table(name: str, *columns: str) -> sa.TableClause:
        return sa.table(name, *[sa.column(c) for c in columns])

    op.bulk_insert(
        table("anim_types", "id", "name", "category", "loops", "frames", "fps", "position"),
        seed.anim_types(),
    )
    op.bulk_insert(
        table("asset_types", "id", "name", "parent_id", "default_status", "position"),
        seed.asset_types() + seed.item_types(),
    )
    op.bulk_insert(
        table("item_slots", "id", "name", "point", "layer", "drawn_only", "type_id", "position"),
        seed.item_slots(),
    )
    presets = seed.layer_presets()
    op.bulk_insert(
        table("layer_presets", "id", "name"), [{"id": p["id"], "name": p["name"]} for p in presets]
    )
    op.bulk_insert(
        table("layer_preset_layers", "id", "preset_id", "name", "type", "position"),
        [layer for p in presets for layer in p["layers"]],
    )
