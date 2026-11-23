"""A set made the old way may be kept as it is (ADR 0004, amended 2026-11-23: a take is a version).

Adds ``frame_sets.fold_kept_at``: when the person chose to keep a set a background removal, a
resize or a normalise made before (``Fox-nobg``, ``Fox-h64``) as a set of its own rather than fold
it into the set it was made from as a version. Such a set is offered to be folded once; kept, it
is not offered again.

Revision ID: 0003
Revises: 0002
Create Date: 2026-11-23

"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0003"
down_revision: str | Sequence[str] | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("frame_sets", schema=None) as batch_op:
        batch_op.add_column(sa.Column("fold_kept_at", sa.VARCHAR(length=20), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("frame_sets", schema=None) as batch_op:
        batch_op.drop_column("fold_kept_at")
