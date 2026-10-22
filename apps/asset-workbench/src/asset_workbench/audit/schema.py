"""The audit file's one table, on a metadata of its own (not the catalog's)."""

from __future__ import annotations

import sqlalchemy as sa

metadata = sa.MetaData(naming_convention={"pk": "pk_%(table_name)s", "ix": "ix_%(table_name)s_%(column_0_name)s"})

entries = sa.Table(
    "audit_entries",
    metadata,
    sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
    sa.Column("at", sa.String(40), nullable=False, index=True),
    sa.Column("level", sa.String(8), nullable=False, index=True),
    sa.Column("source", sa.String(16), nullable=False),
    sa.Column("action", sa.String(300), nullable=False),
    sa.Column("target", sa.String(300)),
    sa.Column("status", sa.String(40)),
    sa.Column("duration_ms", sa.Integer),
    sa.Column("project", sa.String(1000), index=True),
    sa.Column("request_id", sa.String(40)),
    sa.Column("job_id", sa.String(80)),
    sa.Column("detail", sa.Text, nullable=False, default="{}"),
)
