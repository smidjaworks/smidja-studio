"""assets: a review state on every library row

Revision ID: 0021
Revises: 0020
Create Date: 2026-10-31 12:00:00.000000

Every entry there was is kept (the library as it was). Rows for the renders nobody judged yet
are added by ``services/assets.py`` when the game is read, from its images.json: that is data,
not schema, and a game's renders are not in its catalog file.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0021"
down_revision: str | Sequence[str] | None = "0020"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    # A plain ADD COLUMN: a batch would rebuild the table, and with foreign keys on, dropping
    # the old one would take the tags too (see 0011).
    op.add_column(
        "library_entries",
        sa.Column("state", sa.VARCHAR(length=12), server_default="kept", nullable=False),
    )
    op.create_index("ix_library_entries_state", "library_entries", ["state"], unique=False)


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index("ix_library_entries_state", table_name="library_entries")
    op.execute("DELETE FROM library_entries WHERE state != 'kept'")
    op.drop_column("library_entries", "state")
