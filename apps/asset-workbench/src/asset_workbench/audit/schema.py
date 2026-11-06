"""The audit file's tables, on a metadata of its own (not the catalog's)."""

from __future__ import annotations

import sqlalchemy as sa

metadata = sa.MetaData(
    naming_convention={"pk": "pk_%(table_name)s", "ix": "ix_%(table_name)s_%(column_0_name)s"}
)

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

# What the models used, counted per local day, model, provider, use (which part of the workbench
# asked: ``board.chat``, ``prompts.write``; "" before uses were named) and project ("" for none).
# Kept when the entries it was counted from are dropped; added to in the transaction that writes
# them. ``cost`` sums the estimates of the ``priced`` calls (PydanticAI's price list).
tokens = sa.Table(
    "token_use",
    metadata,
    sa.Column("day", sa.String(10), primary_key=True),
    sa.Column("model", sa.String(300), primary_key=True),
    sa.Column("provider", sa.String(80), primary_key=True),
    sa.Column("use", sa.String(80), primary_key=True),
    sa.Column("project", sa.String(1000), primary_key=True),
    sa.Column("calls", sa.Integer, nullable=False, default=0),
    sa.Column("tokens_in", sa.Integer, nullable=False, default=0),
    sa.Column("tokens_out", sa.Integer, nullable=False, default=0),
    sa.Column("cache_in", sa.Integer, nullable=False, default=0),
    sa.Column("searches", sa.Integer, nullable=False, default=0),
    sa.Column("cost", sa.Float, nullable=False, default=0.0),
    sa.Column("priced", sa.Integer, nullable=False, default=0),
)

# Agent sessions (docs/adr/0001): a board's chat until it is cleared, an MCP agent's calls under
# one client until it is idle, each with its turns. Dropped with the entries, by ``last``.
sessions = sa.Table(
    "agent_sessions",
    metadata,
    sa.Column("id", sa.String(40), primary_key=True),
    sa.Column("kind", sa.String(16), nullable=False),
    sa.Column("project", sa.String(1000), nullable=False, default=""),
    sa.Column("board", sa.String(40), nullable=False, default=""),
    sa.Column("client", sa.String(80), nullable=False, default=""),
    sa.Column("title", sa.String(300), nullable=False, default=""),
    sa.Column("model", sa.String(300), nullable=False, default=""),
    sa.Column("started", sa.String(40), nullable=False),
    sa.Column("last", sa.String(40), nullable=False, index=True),
    sa.Column("turns", sa.Integer, nullable=False, default=0),
    sa.Column("calls", sa.Integer, nullable=False, default=0),
    sa.Column("tokens_in", sa.Integer, nullable=False, default=0),
    sa.Column("tokens_out", sa.Integer, nullable=False, default=0),
    sa.Column("cost", sa.Float, nullable=False, default=0.0),
)

turns = sa.Table(
    "agent_turns",
    metadata,
    sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
    sa.Column("session_id", sa.String(40), nullable=False, index=True),
    sa.Column("at", sa.String(40), nullable=False),
    sa.Column("provider", sa.String(80), nullable=False, default=""),
    sa.Column("model", sa.String(300), nullable=False, default=""),
    sa.Column("ms", sa.Integer, nullable=False, default=0),
    sa.Column("requests", sa.Integer, nullable=False, default=0),
    sa.Column("tokens_in", sa.Integer, nullable=False, default=0),
    sa.Column("tokens_out", sa.Integer, nullable=False, default=0),
    sa.Column("cache_in", sa.Integer, nullable=False, default=0),
    sa.Column("searches", sa.Integer, nullable=False, default=0),
    sa.Column("cost", sa.Float),
    sa.Column("ended", sa.String(16), nullable=False),
    sa.Column("line", sa.Text, nullable=False, default=""),
    sa.Column("text", sa.Text, nullable=False, default=""),
    sa.Column("calls", sa.Text, nullable=False, default="[]"),
    sa.Column("request_id", sa.String(40)),
    sa.Column("transcript", sa.Text),
)
