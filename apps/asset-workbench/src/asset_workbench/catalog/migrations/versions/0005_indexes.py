"""Indexes the catalog's reads and cascades were missing, and four that repeated another.

SQLite does not index a foreign key's column by itself: without one, removing a row scans every
table that points at it (a cascade, or a ``SET NULL``), and so does reading a parent's rows (a
dialog's lines, a quest's steps). Each such column gets its index, and so does every frame-set link
column, which renaming, moving and versioning a set look up.

The library's list (by state, newest first) is served in its order by one index, which replaces
the one on ``state`` alone; its search compares the project and the prompt case aside, through two
indexes over those expressions.

Dropped: a slot's and a scene's index on its owner, which the owner's unique constraint (leading
with the same column) already is.

Only indexes change: no table is rebuilt, and no row is touched.

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-20

"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0005"
down_revision: str | Sequence[str] | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# (table, index, columns): each made by the upgrade, dropped by the downgrade.
ADDED: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    # Foreign keys.
    ("characters", "ix_characters_variant_of", ("variant_of",)),
    ("template_anims", "ix_template_anims_anim_type_id", ("anim_type_id",)),
    ("character_req", "ix_character_req_anim_type_id", ("anim_type_id",)),
    ("character_sounds", "ix_character_sounds_anim_type_id", ("anim_type_id",)),
    ("animations", "ix_animations_anim_type_id", ("anim_type_id",)),
    ("scene_layers", "ix_scene_layers_animation_id", ("animation_id",)),
    ("item_slots", "ix_item_slots_type_id", ("type_id",)),
    ("character_items", "ix_character_items_slot_id", ("slot_id",)),
    ("quests", "ix_quests_act_id", ("act_id",)),
    ("quest_steps", "ix_quest_steps_quest_id", ("quest_id",)),
    ("quest_steps", "ix_quest_steps_area_id", ("area_id",)),
    ("quest_step_who", "ix_quest_step_who_character_id", ("character_id",)),
    ("quest_relations", "ix_quest_relations_to_id", ("to_id",)),
    ("dialog_lines", "ix_dialog_lines_dialog_id_position", ("dialog_id", "position")),
    ("dialog_lines", "ix_dialog_lines_speaker_id", ("speaker_id",)),
    # Frame-set links.
    ("animations", "ix_animations_source_set", ("source_set",)),
    ("assets", "ix_assets_source_set", ("source_set",)),
    ("backgrounds", "ix_backgrounds_source_set", ("source_set",)),
    ("scenes", "ix_scenes_source_set", ("source_set",)),
    ("characters", "ix_characters_portrait_set", ("portrait_set",)),
    ("character_refs", "ix_character_refs_set_id", ("set_id",)),
    # The library's list.
    ("library_entries", "ix_library_entries_state_created", ("state", "created", "position")),
)

# The library's search, case aside: written exactly as its queries write them, or SQLite will
# not use them.
EXPRESSIONS = (
    ("ix_library_entries_project_key", "lower(coalesce(project, ''))"),
    ("ix_library_entries_prompt_key", "lower(prompt)"),
)

# (table, index, columns): dropped by the upgrade, made again by the downgrade.
DROPPED: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    ("animations", "ix_animations_character_id", ("character_id",)),
    ("animations", "ix_animations_asset_id", ("asset_id",)),
    ("scenes", "ix_scenes_character_id", ("character_id",)),
    ("scenes", "ix_scenes_asset_id", ("asset_id",)),
    ("library_entries", "ix_library_entries_state", ("state",)),
)


def upgrade() -> None:
    for table, name, _ in DROPPED:
        op.drop_index(name, table_name=table)
    for table, name, columns in ADDED:
        op.create_index(name, table, list(columns), unique=False)
    for name, expression in EXPRESSIONS:
        op.create_index(name, "library_entries", [sa.text(expression)], unique=False)


def downgrade() -> None:
    for name, _ in EXPRESSIONS:
        op.drop_index(name, table_name="library_entries")
    for table, name, _ in ADDED:
        op.drop_index(name, table_name=table)
    for table, name, columns in DROPPED:
        op.create_index(name, table, list(columns), unique=False)
