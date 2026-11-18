"""a by-look group's tags are rows: look_tags

Revision ID: 0030
Revises: 0029
Create Date: 2026-11-18 21:00:00.000000

A *by look* group (``looks.json``) kept its own tag (``look-a``), the tags it puts on its
pictures and the ones struck from it as names in the file, so renaming, merging or removing a tag
had to rewrite the file too. They are links to ``tags`` now, like every other owner's:
``look_tags(look_id, tag_id, ordinal, source, role)``, ``role`` being ``look``, ``kept`` or
``struck``. ``look_id`` is the group's ``id`` in ``looks.json``; there is no table of groups, so
it is no foreign key (the app forgets a group's links when the group goes).

Nothing is copied here: the file is the project's, not the catalog's. An older ``looks.json`` is
read once by the app (``TagService.looks``), its names put here and taken out of the file.

The downgrade drops the table; the groups' tags are lost (an older app reads its groups with none).
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0030"
down_revision: str | Sequence[str] | None = "0029"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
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
    op.create_index("ix_look_tags_tag_id", "look_tags", ["tag_id"], unique=False)


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index("ix_look_tags_tag_id", table_name="look_tags")
    op.drop_table("look_tags")
