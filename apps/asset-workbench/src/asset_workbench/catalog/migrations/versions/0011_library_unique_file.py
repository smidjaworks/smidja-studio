"""library entries: one per file

Revision ID: 0011
Revises: 0010
Create Date: 2026-10-22 20:10:00.000000

Saving the kept images again recorded every one of them again, so a file could be in the
library three times. The copies of a file are folded into its oldest entry (its star kept if
any copy had one, its tags joined in order, links to a copy moved to it), and a unique index
then refuses a second entry for a file. An index rather than a constraint: a constraint means
rebuilding the table, and with foreign keys on, dropping the old one would take the tags too.
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "0011"
down_revision: Union[str, Sequence[str], None] = "0010"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# The most tags an entry may carry (marks.MAX_TAGS when this was written).
MAX_TAGS = 12

# Where the catalog links to a library entry: (table, the link's kind column, its ref column).
LINKS = (
    ("characters", "portrait_kind", "portrait_ref"),
    ("character_refs", "kind", "ref"),
    ("assets", "source_kind", "source_ref"),
    ("animations", "source_kind", "source_ref"),
    ("backgrounds", "source_kind", "source_ref"),
)


def _fold_copies(bind) -> None:
    held: dict[str, str] = {}  # file -> the entry kept for it
    gone: dict[str, str] = {}  # copy -> the entry it folds into
    starred: set[str] = set()
    for entry_id, file, star in bind.execute(
        sa.text("select id, file, starred from library_entries order by position")
    ):
        kept = held.setdefault(file, entry_id)
        if kept != entry_id:
            gone[entry_id] = kept
            if star:
                starred.add(kept)
    if not gone:
        return

    tags: dict[str, list[str]] = {}
    for entry_id, tag in bind.execute(
        sa.text("select entry_id, tag from library_tags order by entry_id, ordinal")
    ):
        tags.setdefault(entry_id, []).append(tag)
    joined: dict[str, list[str]] = {}
    for copy, kept in gone.items():
        into = joined.setdefault(kept, list(tags.get(kept, [])))
        into.extend(t for t in tags.get(copy, []) if t not in into)

    for copy, kept in gone.items():
        for table, kind, ref in LINKS:
            bind.execute(
                sa.text(f"update {table} set {ref} = :kept where {kind} = 'library' and {ref} = :copy"),
                {"kept": kept, "copy": copy},
            )
        bind.execute(sa.text("delete from library_tags where entry_id = :copy"), {"copy": copy})
        bind.execute(sa.text("delete from library_entries where id = :copy"), {"copy": copy})
    for kept, merged in joined.items():
        if merged == tags.get(kept, []):
            continue
        bind.execute(sa.text("delete from library_tags where entry_id = :kept"), {"kept": kept})
        for ordinal, tag in enumerate(merged[:MAX_TAGS]):
            bind.execute(
                sa.text("insert into library_tags (entry_id, tag, ordinal) values (:kept, :tag, :ordinal)"),
                {"kept": kept, "tag": tag, "ordinal": ordinal},
            )
    for kept in starred:
        bind.execute(sa.text("update library_entries set starred = 1 where id = :kept"), {"kept": kept})


def upgrade() -> None:
    """Upgrade schema."""
    _fold_copies(op.get_bind())
    op.create_index("ux_library_entries_file", "library_entries", ["file"], unique=True)


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index("ux_library_entries_file", table_name="library_entries")
