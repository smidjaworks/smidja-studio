"""a saved prompt keeps a song's lyrics

Revision ID: 0015
Revises: 0014
Create Date: 2026-10-23 18:00:00.000000

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "0015"
down_revision: Union[str, Sequence[str], None] = "0014"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    with op.batch_alter_table("saved_prompts", schema=None) as batch_op:
        batch_op.add_column(sa.Column("lyrics", sa.VARCHAR(length=8000), nullable=True))


def downgrade() -> None:
    """Downgrade schema."""
    with op.batch_alter_table("saved_prompts", schema=None) as batch_op:
        batch_op.drop_column("lyrics")
