"""a character's variations: looks become variations, their items a character's items

Revision ID: 0028
Revises: 0027
Create Date: 2026-11-17 18:00:00.000000

A look (0027) was the same character holding or wearing other things, with its own animations
under ``animations.look_id``. It is now a *variation*: a character row whose ``variant_of`` is its
base, which owns, follows or does not need each of the base's animations. Each look becomes such a
character (its name, picture and note; the base's role, directions and template), its slots move
to ``character_items`` and its own animations to the new character's id. ``characters`` gains
``variation_label`` (what a base is called among its variations).

``animations`` is rebuilt without ``look_id``, its check back to one of two owners. As in 0027,
the scene layers that point into it are read first and written back after the rebuild's DROP.

The downgrade brings back the empty look tables and ``look_id``; the variations stay characters
and what they hold is lost.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0028"
down_revision: str | Sequence[str] | None = "0027"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _animations(*, with_look: bool) -> sa.Table:
    """The animations table as it stands with (before this revision) or without ``look_id``, for
    the batch to copy from: reflection would not keep every constraint's name."""
    columns = [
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
        sa.Column("sheet_ref", sa.VARCHAR(length=40), nullable=True),
        sa.Column("anim_ref", sa.VARCHAR(length=40), nullable=True),
        sa.Column("anim_name", sa.VARCHAR(length=64), nullable=True),
    ]
    constraints: list[sa.Constraint | sa.Index] = [
        sa.ForeignKeyConstraint(
            ["anim_type_id"],
            ["anim_types.id"],
            name="fk_animations_anim_type_id_anim_types",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["asset_id"], ["assets.id"], name="fk_animations_asset_id_assets", ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["character_id"],
            ["characters.id"],
            name="fk_animations_character_id_characters",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_animations"),
        sa.UniqueConstraint(
            "asset_id", "anim_type_id", "direction", name="uq_animations_asset_slot"
        ),
        sa.UniqueConstraint(
            "character_id", "anim_type_id", "direction", name="uq_animations_character_slot"
        ),
    ]
    if with_look:
        columns.append(sa.Column("look_id", sa.VARCHAR(length=8), nullable=True))
        constraints += [
            sa.Index("ix_animations_look_id", "look_id"),
            sa.ForeignKeyConstraint(
                ["look_id"],
                ["character_looks.id"],
                name="fk_animations_look_id_character_looks",
                ondelete="CASCADE",
            ),
            sa.UniqueConstraint(
                "look_id", "anim_type_id", "direction", name="uq_animations_look_slot"
            ),
            sa.CheckConstraint(
                "(character_id IS NOT NULL) + (asset_id IS NOT NULL) + (look_id IS NOT NULL) = 1",
                name="ck_animations_one_owner",
            ),
        ]
    else:
        constraints.append(
            sa.CheckConstraint(
                "(character_id IS NULL) != (asset_id IS NULL)", name="ck_animations_one_owner"
            )
        )
    return sa.Table(
        "animations",
        sa.MetaData(),
        *columns,
        *constraints,
        sa.Index("ix_animations_asset_id", "asset_id"),
        sa.Index("ix_animations_character_id", "character_id"),
    )


def _layers_kept() -> list[tuple[str, str]]:
    """Each scene layer's slot, read before the rebuild's DROP sets them all to null."""
    rows = op.get_bind().execute(
        sa.text("SELECT id, animation_id FROM scene_layers WHERE animation_id IS NOT NULL")
    )
    return [(row[0], row[1]) for row in rows]


def _layers_back(kept: list[tuple[str, str]]) -> None:
    for layer_id, animation_id in kept:
        op.get_bind().execute(
            sa.text("UPDATE scene_layers SET animation_id = :slot WHERE id = :id"),
            {"slot": animation_id, "id": layer_id},
        )


def _create_items() -> None:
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
    op.create_index("ix_character_items_asset_id", "character_items", ["asset_id"], unique=False)


def _looks_to_variations() -> None:
    """Each look a variation of its character; its slots her items, its animations its own."""
    from asset_workbench.catalog.db.base import new_id

    bind = op.get_bind()
    looks = bind.execute(
        sa.text(
            "SELECT l.id, l.character_id, l.name, l.picture_kind, l.picture_ref,"
            " l.picture_project, l.note, l.created, l.updated, c.role, c.directions,"
            " c.template_id FROM character_looks l JOIN characters c ON c.id = l.character_id"
            " ORDER BY l.character_id, l.position"
        )
    ).all()
    for look in looks:
        made = new_id()
        bind.execute(
            sa.text(
                "INSERT INTO characters (id, name, description, role, directions, template_id,"
                " variant_of, portrait_kind, portrait_ref, portrait_project, artist, license,"
                " notes, created, updated) VALUES (:id, :name, '', :role, :directions,"
                " :template, :base, :kind, :ref, :project, '', '', :notes, :created, :updated)"
            ),
            {
                "id": made,
                "name": look.name,
                "role": look.role,
                "directions": look.directions,
                "template": look.template_id,
                "base": look.character_id,
                "kind": look.picture_kind,
                "ref": look.picture_ref,
                "project": look.picture_project,
                "notes": look.note,
                "created": look.created,
                "updated": look.updated,
            },
        )
        bind.execute(
            sa.text(
                "INSERT INTO character_items (character_id, slot_id, asset_id, how, layer,"
                " loop_ref) SELECT :id, slot_id, asset_id, how, layer, loop_ref FROM look_slots"
                " WHERE look_id = :look"
            ),
            {"id": made, "look": look.id},
        )
        bind.execute(
            sa.text(
                "UPDATE animations SET character_id = :id, look_id = NULL WHERE look_id = :look"
            ),
            {"id": made, "look": look.id},
        )


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column("characters", sa.Column("variation_label", sa.VARCHAR(length=64), nullable=True))
    _create_items()
    _looks_to_variations()
    kept = _layers_kept()
    with op.batch_alter_table(
        "animations", recreate="always", copy_from=_animations(with_look=True)
    ) as batch_op:
        batch_op.drop_index("ix_animations_look_id")
        batch_op.drop_constraint(op.f("ck_animations_one_owner"), type_="check")
        batch_op.drop_constraint("uq_animations_look_slot", type_="unique")
        batch_op.drop_constraint("fk_animations_look_id_character_looks", type_="foreignkey")
        batch_op.drop_column("look_id")
        batch_op.create_check_constraint(
            op.f("ck_animations_one_owner"), "(character_id IS NULL) != (asset_id IS NULL)"
        )
    _layers_back(kept)
    op.drop_index("ix_look_slots_asset_id", table_name="look_slots")
    op.drop_table("look_slots")
    op.drop_index("ix_character_looks_character_id", table_name="character_looks")
    op.drop_table("character_looks")


def _create_looks() -> None:
    op.create_table(
        "character_looks",
        sa.Column("id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("character_id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("name", sa.VARCHAR(length=64), nullable=False),
        sa.Column("slug", sa.VARCHAR(length=48), nullable=False),
        sa.Column("is_default", sa.Boolean(), nullable=False),
        sa.Column("picture_kind", sa.VARCHAR(length=16), nullable=True),
        sa.Column("picture_ref", sa.VARCHAR(length=1024), nullable=True),
        sa.Column("picture_project", sa.VARCHAR(length=1024), nullable=True),
        sa.Column("note", sa.VARCHAR(length=2048), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("created", sa.VARCHAR(length=20), nullable=False),
        sa.Column("updated", sa.VARCHAR(length=20), nullable=False),
        sa.ForeignKeyConstraint(
            ["character_id"],
            ["characters.id"],
            name=op.f("fk_character_looks_character_id_characters"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_character_looks")),
        sa.UniqueConstraint("character_id", "slug", name="uq_character_looks_slug"),
    )
    op.create_index(
        "ix_character_looks_character_id", "character_looks", ["character_id"], unique=False
    )
    op.create_table(
        "look_slots",
        sa.Column("look_id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("slot_id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("asset_id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("how", sa.VARCHAR(length=12), nullable=False),
        sa.Column("layer", sa.VARCHAR(length=8), nullable=False),
        sa.Column("loop_ref", sa.VARCHAR(length=40), nullable=True),
        sa.CheckConstraint("how IN ('attached', 'drawn_in')", name=op.f("ck_look_slots_how")),
        sa.CheckConstraint("layer IN ('front', 'behind')", name=op.f("ck_look_slots_layer")),
        sa.ForeignKeyConstraint(
            ["asset_id"],
            ["assets.id"],
            name=op.f("fk_look_slots_asset_id_assets"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["look_id"],
            ["character_looks.id"],
            name=op.f("fk_look_slots_look_id_character_looks"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["slot_id"],
            ["item_slots.id"],
            name=op.f("fk_look_slots_slot_id_item_slots"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("look_id", "slot_id", name=op.f("pk_look_slots")),
    )
    op.create_index("ix_look_slots_asset_id", "look_slots", ["asset_id"], unique=False)


def downgrade() -> None:
    """Downgrade schema: the look tables back, empty; the variations stay characters."""
    _create_looks()
    kept = _layers_kept()
    with op.batch_alter_table(
        "animations", recreate="always", copy_from=_animations(with_look=False)
    ) as batch_op:
        batch_op.drop_constraint(op.f("ck_animations_one_owner"), type_="check")
        batch_op.add_column(sa.Column("look_id", sa.VARCHAR(length=8), nullable=True))
        batch_op.create_foreign_key(
            "fk_animations_look_id_character_looks",
            "character_looks",
            ["look_id"],
            ["id"],
            ondelete="CASCADE",
        )
        batch_op.create_unique_constraint(
            "uq_animations_look_slot", ["look_id", "anim_type_id", "direction"]
        )
        batch_op.create_check_constraint(
            op.f("ck_animations_one_owner"),
            "(character_id IS NOT NULL) + (asset_id IS NOT NULL) + (look_id IS NOT NULL) = 1",
        )
        batch_op.create_index("ix_animations_look_id", ["look_id"], unique=False)
    _layers_back(kept)
    op.drop_index("ix_character_items_asset_id", table_name="character_items")
    op.drop_table("character_items")
    # A plain DROP COLUMN, as 0027's on assets: a rebuild's DROP would cascade.
    op.drop_column("characters", "variation_label")
