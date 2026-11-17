"""a character's looks: the game's slots, each look's items in them, and a look's own animations

Revision ID: 0027
Revises: 0026
Create Date: 2026-11-17 12:00:00.000000

``item_slots`` (seeded: main hand, off hand, head, shoulders, back, waist, outfit),
``character_looks`` and ``look_slots``; an item's fields on ``assets`` (plain ADD COLUMNs, no
rebuild: the rebuild's DROP would take every asset's animations with it); Weapon, Accessory and
Outfit under the seeded "Item" type; and ``animations.look_id``, a look's own slots.

``animations`` is rebuilt for its owner check and its unique key. With foreign keys on (they
cannot be turned off inside the migration's transaction), dropping the old table sets every
``scene_layers.animation_id`` that pointed into it to null, so they are read first and written
back once the new table holds the same ids.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0027"
down_revision: str | Sequence[str] | None = "0026"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _animations(*, with_look: bool) -> sa.Table:
    """The animations table as it stands before (or, ``with_look``, after) this revision, for the
    batch to copy from: reflection would not keep every constraint's name."""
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


def _create_tables() -> None:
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


def _seed() -> None:
    """Weapon, Accessory and Outfit under "Item" (left out when the game removed "Item" or already
    has a type of that name under it), and the slots, each pointing at its item type when the
    game has it."""
    from asset_workbench.catalog import seed, vocab

    bind = op.get_bind()
    parent = seed.stable_id("asset_type:" + vocab.ITEM_PARENT)
    has_parent = bind.execute(
        sa.text("SELECT 1 FROM asset_types WHERE id = :id"), {"id": parent}
    ).first()
    types = sa.table(
        "asset_types",
        sa.column("id"),
        sa.column("name"),
        sa.column("parent_id"),
        sa.column("default_status"),
        sa.column("position"),
    )
    if has_parent:
        taken = {
            row[0]
            for row in bind.execute(
                sa.text("SELECT name FROM asset_types WHERE parent_id = :id"), {"id": parent}
            )
        }
        op.bulk_insert(types, [t for t in seed.item_types() if t["name"] not in taken])
    known = {row[0] for row in bind.execute(sa.text("SELECT id FROM asset_types"))}
    slots = [
        {**slot, "type_id": slot["type_id"] if slot["type_id"] in known else None}
        for slot in seed.item_slots()
    ]
    op.bulk_insert(
        sa.table(
            "item_slots",
            sa.column("id"),
            sa.column("name"),
            sa.column("point"),
            sa.column("layer"),
            sa.column("drawn_only"),
            sa.column("type_id"),
            sa.column("position"),
        ),
        slots,
    )


def upgrade() -> None:
    """Upgrade schema."""
    _create_tables()
    for column in (
        sa.Column("grip_x", sa.Float(), nullable=True),
        sa.Column("grip_y", sa.Float(), nullable=True),
        sa.Column("slot_id", sa.VARCHAR(length=8), nullable=True),
        sa.Column("usually", sa.VARCHAR(length=12), nullable=True),
        sa.Column("layer", sa.VARCHAR(length=8), nullable=True),
    ):
        op.add_column("assets", column)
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
    _seed()


def downgrade() -> None:
    """Downgrade schema."""
    op.execute("DELETE FROM animations WHERE look_id IS NOT NULL")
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
    for name in ("layer", "usually", "slot_id", "grip_y", "grip_x"):
        op.drop_column("assets", name)
    op.drop_index("ix_look_slots_asset_id", table_name="look_slots")
    op.drop_table("look_slots")
    op.drop_index("ix_character_looks_character_id", table_name="character_looks")
    op.drop_table("character_looks")
    op.drop_table("item_slots")
    from asset_workbench.catalog import seed

    for kind in seed.item_types():
        op.execute(sa.text("DELETE FROM asset_types WHERE id = :id").bindparams(id=kind["id"]))
