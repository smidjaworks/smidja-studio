"""library entries: one per file

Revision ID: 0011
Revises: 0010
Create Date: 2026-10-22 20:10:00.000000

A unique index refuses a second entry for a file. An index rather than a constraint: a
constraint means rebuilding the table, and with foreign keys on, dropping the old one would
take the tags too. The copies earlier saves had made were folded into each file's oldest
entry by this revision once, on the one home that had them; that step is gone, so a file
that still holds two entries for one file fails here.
"""

from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = "0011"
down_revision: Union[str, Sequence[str], None] = "0010"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_index("ux_library_entries_file", "library_entries", ["file"], unique=True)


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index("ux_library_entries_file", table_name="library_entries")
