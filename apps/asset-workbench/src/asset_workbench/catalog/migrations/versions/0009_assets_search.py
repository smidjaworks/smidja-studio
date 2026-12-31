"""The assets' search: a word index, a date index over every state, and the busy backgrounds.

``library_words`` is SQLite's own word index over each asset's name, tags and prompt, kept by
triggers (``catalog/db/words.py``). ``busy`` keeps whether a picture's background is one flat
colour, measured when a search first asks. Nothing is rebuilt but the index filled: a few seconds
on a catalog of thousands of assets, once.

Revision ID: 0009
Revises: 0008
Create Date: 2026-12-31

"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from asset_workbench.catalog.db import words

# revision identifiers, used by Alembic.
revision: str = "0009"
down_revision: str | Sequence[str] | None = "0008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("library_entries", sa.Column("busy", sa.Boolean(), nullable=True))
    op.create_index("ix_library_entries_created", "library_entries", ["created", "position"])
    for statement in words.CREATE:
        op.execute(statement)


def downgrade() -> None:
    for statement in words.DROP:
        op.execute(statement)
    op.drop_index("ix_library_entries_created", table_name="library_entries")
    op.drop_column("library_entries", "busy")
