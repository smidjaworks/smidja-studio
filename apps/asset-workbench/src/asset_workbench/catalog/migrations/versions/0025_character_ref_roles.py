"""character refs: a role and a caption, the character's gallery

Revision ID: 0025
Revises: 0024
Create Date: 2026-11-17 10:00:00.000000

Every reference there was stays one (``role`` reference): only those are sent to a render.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0025"
down_revision: str | Sequence[str] | None = "0024"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    # Plain ADD COLUMNs, as 0021: no table rebuild.
    op.add_column(
        "character_refs",
        sa.Column("role", sa.VARCHAR(length=16), server_default="reference", nullable=False),
    )
    op.add_column(
        "character_refs",
        sa.Column("caption", sa.VARCHAR(length=120), server_default="", nullable=False),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column("character_refs", "caption")
    op.drop_column("character_refs", "role")
