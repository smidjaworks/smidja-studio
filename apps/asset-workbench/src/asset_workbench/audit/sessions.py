"""Agent sessions (docs/adr/0001): what every agent did, kept in the audit file beside the trail.

A session is a board's chat from its first turn until it is cleared (``chat``), or an MCP agent's
calls under one ``X-Agent-Client`` until it is idle for :data:`IDLE` (``mcp``). A chat's turn is
recorded whole (``workbench_agent``'s ``TurnRecord``: its calls, the model, what it used, how it
ended, its transcript); an MCP call is a turn of one call and no tokens, the agent's model not
being ours. Writes go through the trail's writer (``AuditLog.later``); sessions last active
before the trail's ``KEEP_DAYS`` are dropped with its entries.
"""

from __future__ import annotations

import json
import uuid
from collections.abc import Callable
from datetime import UTC, datetime, timedelta

import sqlalchemy as sa
from pydantic_ai.messages import ModelMessagesTypeAdapter

from workbench_agent import CallRow, TurnRecord, Usage
from workbench_audit import current
from workbench_audit.model import now

from .schema import sessions, turns
from .store import AuditLog

KINDS = ("chat", "mcp")
IDLE = timedelta(minutes=30)
LISTED = 200


def new_id(kind: str) -> str:
    return f"{kind}-{uuid.uuid4().hex[:16]}"


class AgentSessions:
    """The sessions in one audit file."""

    def __init__(self, log: AuditLog, *, transcripts: Callable[[], bool] = lambda: True) -> None:
        self.log = log
        # Whether a turn keeps its transcript now (settings' keep_transcripts).
        self.transcripts = transcripts

    # ---- recording --------------------------------------------------------------------------

    def chat(self, session_id: str, *, project: str, board: str, line: str) -> ChatRecorder:
        """The recorder of one chat turn (a ``workbench_agent.Recorder``)."""
        return ChatRecorder(self, session_id, project, board, line)

    def chat_turn(
        self, session_id: str, *, project: str, board: str, line: str, record: TurnRecord
    ) -> None:
        at = now()
        session = {"kind": "chat", "project": project, "board": board, "client": f"chat-{board}"}
        row = _turn_row(session_id, at, record, line, current().get("request_id"))
        if not self.transcripts():
            row["transcript"] = None

        def write(connection) -> None:
            _add_turn(connection, session_id, session, row, title=line, model=record.model)

        self.log.later(write)

    def mcp_call(self, client: str, *, project: str, row: CallRow, ms: int) -> None:
        """One call an agent made through ``/agent/tools``, filed under its client's session."""
        at = now()
        record = TurnRecord(
            model="",
            provider="",
            calls=[row],
            usage=Usage(),
            ms=ms,
            # A tool's fault is the turn's failing, not a refusal (rows kept before said refused).
            ended=row["status"] if row.get("status") in ("done", "failed") else "refused",
        )
        turn = _turn_row("", at, record, "", current().get("request_id"))
        session = {"kind": "mcp", "project": project, "board": "", "client": client}

        def write(connection) -> None:
            session_id = _open_mcp_session(connection, client, project, at) or new_id("mcp")
            _add_turn(
                connection, session_id, session, {**turn, "session_id": session_id}, title=client
            )

        self.log.later(write)

    # ---- reading ----------------------------------------------------------------------------

    def listed(
        self,
        *,
        kind: str | None = None,
        project: str | None = None,
        board: str | None = None,
        days: int = 30,
        q: str | None = None,
    ) -> list[dict]:
        """Sessions newest first."""
        since = (datetime.now(UTC) - timedelta(days=days)).isoformat()
        query = (
            sa.select(sessions)
            .where(sessions.c.last >= since)
            .order_by(sessions.c.last.desc())
            .limit(LISTED)
        )
        if kind:
            query = query.where(sessions.c.kind == kind)
        if project:
            query = query.where(sessions.c.project == project)
        if board:
            query = query.where(sessions.c.board == board)
        if q:
            like = f"%{q}%"
            query = query.where(
                sa.or_(
                    sessions.c.title.ilike(like),
                    sessions.c.client.ilike(like),
                    sessions.c.model.ilike(like),
                )
            )
        with self.log.reading().connect() as connection:
            return [_session(row) for row in connection.execute(query)]

    def one(self, session_id: str) -> dict | None:
        """A session with its turns, oldest first."""
        with self.log.reading().connect() as connection:
            found = connection.execute(
                sa.select(sessions).where(sessions.c.id == session_id)
            ).first()
            if found is None:
                return None
            rows = connection.execute(
                sa.select(turns).where(turns.c.session_id == session_id).order_by(turns.c.id)
            )
            return {**_session(found), "turn_list": [_turn(row) for row in rows]}

    def forget(self, session_id: str) -> bool:
        """Drops a session and its turns; whether there was one."""
        with self.log.reading().begin() as connection:
            gone = connection.execute(sessions.delete().where(sessions.c.id == session_id))
            connection.execute(turns.delete().where(turns.c.session_id == session_id))
            return gone.rowcount > 0


class ChatRecorder:
    """Hands a chat turn's record to the sessions, under the chat's session."""

    def __init__(
        self, sessions_: AgentSessions, session_id: str, project: str, board: str, line: str
    ) -> None:
        self.sessions = sessions_
        self.session_id = session_id
        self.project = project
        self.board = board
        self.line = line

    def turn(self, record: TurnRecord) -> None:
        self.sessions.chat_turn(
            self.session_id, project=self.project, board=self.board, line=self.line, record=record
        )


# ---- rows ---------------------------------------------------------------------------------------


def _turn_row(session_id: str, at: str, record: TurnRecord, line: str, request_id) -> dict:
    usage = record.usage
    return {
        "session_id": session_id,
        "at": at,
        "provider": record.provider[:80],
        "model": record.model[:300],
        "ms": record.ms,
        "requests": usage.requests,
        "tokens_in": usage.tokens_in,
        "tokens_out": usage.tokens_out,
        "cache_in": usage.cache_in,
        "searches": usage.searches + _searched(record.calls),
        "cost": usage.cost,
        "ended": record.ended,
        "line": line,
        "text": record.text,
        "calls": json.dumps(record.calls, ensure_ascii=False, default=str),
        "request_id": request_id,
        "transcript": transcript(record.messages),
    }


def _searched(calls: list[CallRow]) -> int:
    """The web searches a turn's tools made (``web_search``), besides any its model made itself."""
    return sum(1 for call in calls if call.get("tool") == "web_search" and call["status"] == "done")


def _add_turn(
    connection, session_id: str, session: dict, row: dict, *, title: str, model: str = ""
) -> None:
    """The turn written, and its session made or brought up to date."""
    connection.execute(turns.insert().values(**row))
    calls = len(json.loads(row["calls"]))
    exists = connection.execute(sa.select(sessions.c.id).where(sessions.c.id == session_id)).first()
    if exists is None:
        connection.execute(
            sessions.insert().values(
                id=session_id,
                **session,
                title=title[:300],
                model=model[:300],
                started=row["at"],
                last=row["at"],
                turns=1,
                calls=calls,
                tokens_in=row["tokens_in"],
                tokens_out=row["tokens_out"],
                cost=row["cost"] or 0.0,
            )
        )
        return
    changes = {
        "last": row["at"],
        "turns": sessions.c.turns + 1,
        "calls": sessions.c.calls + calls,
        "tokens_in": sessions.c.tokens_in + row["tokens_in"],
        "tokens_out": sessions.c.tokens_out + row["tokens_out"],
        "cost": sessions.c.cost + (row["cost"] or 0.0),
    }
    if model:
        changes["model"] = model[:300]
    if session["project"]:  # one begun by work on plain files is the game's it went on to
        changes["project"] = session["project"]
    connection.execute(sessions.update().where(sessions.c.id == session_id).values(**changes))


def _open_mcp_session(connection, client: str, project: str, at: str) -> str | None:
    """The client's session in the game ``project`` still open at ``at`` (active within
    :data:`IDLE`), if one is. A call of no game (work on plain files) goes with whichever is open,
    and a session that began with such calls is the game's whose call comes next: every terminal
    is one client, so two of them in two games would otherwise be one session."""
    since = (datetime.fromisoformat(at) - IDLE).isoformat()
    query = sa.select(sessions.c.id).where(
        sessions.c.kind == "mcp", sessions.c.client == client, sessions.c.last >= since
    )
    if project:
        query = query.where(sessions.c.project.in_((project, "")))
    # Of two sessions active in the same millisecond the later call says which was last.
    newest = (
        sa.select(sa.func.max(turns.c.id)).where(turns.c.session_id == sessions.c.id)
    ).scalar_subquery()
    query = query.order_by(sessions.c.last.desc(), newest.desc()).limit(1)
    found = connection.execute(query).first()
    return found[0] if found else None


def _session(row) -> dict:
    return dict(row._mapping)


def _turn(row) -> dict:
    out = dict(row._mapping)
    out["calls"] = json.loads(out["calls"] or "[]")
    out["transcript"] = json.loads(out["transcript"]) if out["transcript"] else None
    return out


def transcript(messages: list) -> str | None:
    """A turn's messages as JSON, a picture's bytes left out (its type and size said instead)."""
    if not messages:
        return None
    dumped = json.loads(ModelMessagesTypeAdapter.dump_json(messages))
    return json.dumps(_without_bytes(dumped), ensure_ascii=False)


def _without_bytes(value):
    if isinstance(value, list):
        return [_without_bytes(item) for item in value]
    if not isinstance(value, dict):
        return value
    if value.get("kind") == "binary" and isinstance(value.get("data"), str):
        size = len(value["data"]) * 3 // 4
        return {**value, "data": f"<{value.get('media_type', 'bytes')}, about {size} bytes>"}
    return {key: _without_bytes(item) for key, item in value.items()}
