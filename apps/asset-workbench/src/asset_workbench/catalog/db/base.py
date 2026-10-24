"""Names for every constraint, so Alembic's batch mode can find them on SQLite.

SQLite cannot ``ALTER`` most things; a migration rebuilds the table, and it can only
drop or rename a constraint it can name. Set before any entity is declared.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlmodel import SQLModel

SQLModel.metadata.naming_convention = {
    "ix": "ix_%(table_name)s_%(column_0_N_name)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


def now() -> str:
    """An ISO-8601 UTC stamp to the second, ``Z``-suffixed, for the catalog's rows (the JSON files
    take ``clock.now``'s ``+00:00``; both parse with ``fromisoformat``)."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def new_id() -> str:
    return uuid.uuid4().hex[:8]
