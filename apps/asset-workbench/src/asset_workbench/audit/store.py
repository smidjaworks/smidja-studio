"""The audit trail on disk: ``audit.sqlite3`` in the home, apart from the catalog.

A file of its own so its many small writes never wait on the catalog's writer, nor it on
them (SQLite locks a whole file), and so it can be cleared without touching anything else.
A request never waits on it either: ``record`` puts the entry on a queue and one writer
thread inserts what has gathered every fifth of a second. What it has written stays in a
short ring in memory too, which the log dock's live tail reads from.

Entries older than ``KEEP_DAYS`` are dropped when the file is opened, and agent sessions last
active before then with their turns. An llm entry that carries token counts also adds them to
``token_use`` (per day, model, provider, use and project), in the same transaction and as one
upsert, so a total is never half-counted and outlives the entries.

Other writes (an agent session's turn, ``sessions.py``) go through the same queue with
:meth:`AuditLog.later`, so they are written in order with the entries and never by a request.
"""

from __future__ import annotations

import json
import queue
import sys
import threading
from collections import deque
from datetime import UTC, datetime, timedelta
from pathlib import Path

import sqlalchemy as sa
from sqlalchemy import Engine, event
from sqlalchemy.dialects.sqlite import insert

from workbench_audit import AuditEntry

from .. import sqlite_upkeep
from ..catalog.db.database import MIGRATING
from ..clock import day_of
from .schema import entries, sessions, tokens, turns

FILENAME = "audit.sqlite3"
MIGRATIONS = Path(__file__).resolve().parent / "migrations"
KEEP_DAYS = 30
RING = 1000
FLUSH_S = 0.2
BATCH = 500
_CLOSE = object()
# What token_use is grouped by when asked (``by``), and the sums each group answers.
GROUPS = ("day", "provider", "model", "use", "project")
SUMS = ("calls", "tokens_in", "tokens_out", "cache_in", "searches", "cost", "priced")


def open_engine(path: Path) -> Engine:
    engine = sa.create_engine(f"sqlite:///{path}", connect_args={"check_same_thread": False})

    @event.listens_for(engine, "connect")
    def _pragmas(connection, _record):  # noqa: ANN001
        cursor = connection.cursor()
        # Readers (the dock) never wait on the writer, and a lost last fifth of a second
        # on a power cut is an acceptable price for not syncing every batch.
        cursor.execute("PRAGMA journal_mode = WAL")
        cursor.execute("PRAGMA synchronous = NORMAL")
        cursor.close()

    return engine


def upgrade(engine: Engine) -> None:
    from alembic import command  # loaded here, off the server's way up (see catalog.db.database)
    from alembic.config import Config

    config = Config()
    config.set_main_option("script_location", str(MIGRATIONS))
    with MIGRATING, engine.begin() as connection:
        config.attributes["connection"] = connection
        command.upgrade(config, "head")


def _row(entry: AuditEntry) -> dict:
    row = entry.to_dict()
    row["detail"] = json.dumps(row["detail"], ensure_ascii=False, default=str)
    return row


def _day(at: str) -> str:
    """The local calendar day an entry fell on (``at`` is UTC)."""
    return day_of(at) or at[:10]


def _whole(value: object) -> int:
    """A count from an entry's detail: a number as a whole one, anything else none."""
    return int(value) if isinstance(value, int | float) else 0


def _counted(entry: AuditEntry) -> dict | None:
    """The token counts an entry adds to ``token_counts``, if it carries any."""
    detail = entry.detail or {}
    if entry.source != "llm" or "tokens_in" not in detail:
        return None
    cost = detail.get("cost")
    return {
        "day": _day(entry.at),
        "model": str(detail.get("model") or "")[:300],
        "provider": str(detail.get("provider") or "")[:80],
        "use": str(detail.get("use") or "")[:80],
        "project": entry.project or "",
        "calls": 1,
        "tokens_in": _whole(detail.get("tokens_in")),
        "tokens_out": _whole(detail.get("tokens_out")),
        "cache_in": _whole(detail.get("cache_in")),
        "searches": _whole(detail.get("searches")),
        "cost": float(cost) if isinstance(cost, (int, float)) else 0.0,
        "priced": 1 if isinstance(cost, (int, float)) else 0,
    }


def _count(connection, counts: dict) -> None:
    add = insert(tokens).values(**counts)
    keys = [tokens.c[name] for name in ("day", "model", "provider", "use", "project")]
    connection.execute(
        add.on_conflict_do_update(
            index_elements=keys,
            set_={name: tokens.c[name] + add.excluded[name] for name in SUMS},
        )
    )


def _wire(row) -> dict:
    out = dict(row._mapping) if hasattr(row, "_mapping") else dict(row)
    detail = out.get("detail")
    out["detail"] = json.loads(detail) if isinstance(detail, str) and detail else (detail or {})
    return out


class AuditLog:
    """The sink the server installs: entries queued, written in batches, tailed from memory."""

    def __init__(self, path: Path) -> None:
        self.path = Path(path)
        self._queue: queue.SimpleQueue = queue.SimpleQueue()
        self._engine: Engine | None = None
        self._open_lock = threading.Lock()
        self._broken: Exception | None = None  # why the file could not be opened, said once
        self._dropping = False  # a batch could not be written; said once until one is again
        self._ring: deque[dict] = deque(maxlen=RING)
        self._written = threading.Condition()
        self._last_id = 0
        self.closed = False
        # Opened (migrated, and its old entries dropped) by the writer as it starts, off the
        # server's way up; a read before then waits on the lock in ``_open``.
        self._thread = threading.Thread(target=self._work, name="audit-writer", daemon=True)
        self._thread.start()

    # ---- the file -------------------------------------------------------------------

    def _open(self) -> Engine:
        with self._open_lock:
            if self._broken is not None:
                raise self._broken
            if self._engine is None:
                engine = None
                try:
                    self.path.parent.mkdir(parents=True, exist_ok=True)
                    engine = open_engine(self.path)
                    upgrade(engine)
                    cutoff = (datetime.now(UTC) - timedelta(days=KEEP_DAYS)).isoformat()
                    with engine.begin() as connection:
                        connection.execute(entries.delete().where(entries.c.at < cutoff))
                        _forget_sessions(connection, cutoff)
                        self._last_id = (
                            connection.execute(sa.select(sa.func.max(entries.c.id))).scalar() or 0
                        )
                    # The entries just dropped leave free pages: compacted here when they add up.
                    sqlite_upkeep.on_open(engine)
                except Exception as error:
                    # Opened on the writer, so nothing would say it: say it once, on stderr (not
                    # through logging, whose handler feeds this very queue), and stop trying, so a
                    # newer build's file or a locked one is not migrated again on every batch.
                    if engine is not None:
                        engine.dispose()
                    self._broken = error
                    print(f"audit trail: could not open {self.path}: {error}", file=sys.stderr)
                    raise
                self._engine = engine
            return self._engine

    def close(self) -> None:
        """Write what is queued, then let go of the file."""
        self.closed = True
        if self._thread.is_alive():
            self._queue.put(_CLOSE)
            self._thread.join(5)
        with self._open_lock:
            if self._engine is not None:
                sqlite_upkeep.on_close(self._engine)
                self._engine.dispose()
                self._engine = None

    # ---- writing ----------------------------------------------------------------------

    def record(self, entry: AuditEntry) -> None:
        self._queue.put(entry)

    def later(self, write) -> None:
        """``write(connection)`` on the writer, in order with the entries around it."""
        self._queue.put(_Later(write))

    def reading(self) -> Engine:
        """The file, to read from (opened and migrated first)."""
        return self._open()

    def _work(self) -> None:
        try:
            self._open()
        except Exception:  # noqa: BLE001 -- said once by _open; reads then answer the error
            pass
        while True:
            batch, marks, closing = self._take_batch()
            if batch:
                self._write(batch)
            for mark in marks:
                mark.set()
            if closing:
                return

    def _take_batch(self) -> tuple[list[AuditEntry | _Later], list[threading.Event], bool]:
        """The next entries to write, the flush marks among them, and whether to close after."""
        batch, marks, closing = [], [], False
        item = self._queue.get()
        while True:
            if item is _CLOSE:
                closing = True
            elif isinstance(item, threading.Event):
                marks.append(item)  # flush(): set once everything ahead of it is written
            else:
                batch.append(item)
            if len(batch) >= BATCH:
                break
            try:
                # The first entry waits a little for company; the rest are taken as they are.
                item = self._queue.get(
                    timeout=FLUSH_S if len(batch) == 1 and not (marks or closing) else 0
                )
            except queue.Empty:
                break
        return batch, marks, closing

    def _write(self, batch: list[AuditEntry | _Later]) -> None:
        try:
            engine = self._open()
            written = []
            with engine.begin() as connection:
                for entry in batch:
                    if isinstance(entry, _Later):
                        entry.write(connection)
                        continue
                    row = _row(entry)
                    row["id"] = connection.execute(
                        entries.insert().values(**row)
                    ).inserted_primary_key[0]
                    written.append(row)
                    counts = _counted(entry)
                    if counts:
                        _count(connection, counts)
        except Exception as error:  # noqa: BLE001 -- a broken trail must not take the server with it
            # Said once (on stderr, not through logging, which feeds this queue) until a batch
            # is written again, so a full disk or a locked file is not lost without a word.
            if self._broken is None and not self._dropping:
                print(
                    f"audit trail: {len(batch)} entries not written to {self.path}: {error}",
                    file=sys.stderr,
                )
            self._dropping = True
            return
        self._dropping = False
        with self._written:
            for row in written:
                self._ring.append(_wire(row))
                self._last_id = row["id"]
            self._written.notify_all()

    def flush(self, timeout: float = 5.0) -> None:
        """Wait until everything recorded so far is written (the tests)."""
        mark = threading.Event()
        self._queue.put(mark)
        mark.wait(timeout)

    # ---- reading ---------------------------------------------------------------------

    @property
    def last_id(self) -> int:
        if self.closed:
            return self._last_id  # never opened again once let go of
        try:
            self._open()  # the newest id is read when the file is opened
        except Exception:  # noqa: BLE001 -- the trail answers what it has
            pass
        return self._last_id

    def tail(self, after_id: int) -> list[dict]:
        """What was written after ``after_id``, oldest first, from memory."""
        with self._written:
            return [e for e in self._ring if e["id"] > after_id]

    def wait(self, after_id: int, timeout: float) -> list[dict]:
        """``tail(after_id)``, waiting up to ``timeout`` seconds for something to arrive."""
        with self._written:
            if self._last_id <= after_id:
                self._written.wait(timeout)
            return [e for e in self._ring if e["id"] > after_id]

    def query(
        self,
        *,
        before_id: int | None = None,
        level: str | None = None,
        source: list[str] | None = None,
        project: str | None = None,
        q: str | None = None,
        limit: int = 200,
    ) -> list[dict]:
        """Entries newest first, filtered; ``before_id`` pages back through older ones."""
        engine = self._open()
        query = sa.select(entries).order_by(entries.c.id.desc()).limit(max(1, min(limit, 1000)))
        if before_id is not None:
            query = query.where(entries.c.id < before_id)
        if level == "warn":
            query = query.where(entries.c.level.in_(("warn", "error")))
        elif level == "error":
            query = query.where(entries.c.level == "error")
        if source:
            query = query.where(entries.c.source.in_(source))
        if project:
            query = query.where(entries.c.project == project)
        if q:
            like = f"%{q}%"
            query = query.where(
                sa.or_(
                    *(
                        column.ilike(like)
                        for column in (
                            entries.c.action,
                            entries.c.target,
                            entries.c.status,
                            entries.c.request_id,
                            entries.c.job_id,
                            entries.c.detail,
                        )
                    )
                )
            )
        with engine.connect() as connection:
            return [_wire(row) for row in connection.execute(query)]

    def tokens(
        self,
        *,
        days: int = 30,
        project: str | None = None,
        by: str | None = None,
        day: str | None = None,
    ) -> dict:
        """What the models used: today's totals and one row per day and model, newest first; or,
        ``by`` one of :data:`GROUPS`, the period's totals and one row per group (one ``day``'s
        only, when given: ``YYYY-MM-DD``, local)."""
        if by is not None:
            return self._grouped(days, project, by, day)
        engine = self._open()
        since = (datetime.now().astimezone().date() - timedelta(days=max(0, days - 1))).isoformat()
        query = (
            sa.select(
                tokens.c.day,
                tokens.c.model,
                sa.func.sum(tokens.c.calls).label("calls"),
                sa.func.sum(tokens.c.tokens_in).label("tokens_in"),
                sa.func.sum(tokens.c.tokens_out).label("tokens_out"),
            )
            .where(tokens.c.day >= since)
            .group_by(tokens.c.day, tokens.c.model)
            .order_by(tokens.c.day.desc(), tokens.c.model)
        )
        if project:
            query = query.where(tokens.c.project == project)
        with engine.connect() as connection:
            rows = [dict(row._mapping) for row in connection.execute(query)]
        today = datetime.now().astimezone().date().isoformat()
        total = {"calls": 0, "tokens_in": 0, "tokens_out": 0}
        for row in rows:
            if row["day"] == today:
                for name in total:
                    total[name] += row[name]
        return {"today": {"day": today, **total}, "days": rows}

    def _grouped(self, days: int, project: str | None, by: str, day: str | None = None) -> dict:
        engine = self._open()
        key = tokens.c[by]
        within = tokens.c.day == day if day else tokens.c.day >= _since(days)
        query = (
            sa.select(key.label("key"), *(sa.func.sum(tokens.c[n]).label(n) for n in SUMS))
            .where(within)
            .group_by(key)
            .order_by(key.desc() if by == "day" else sa.func.sum(tokens.c.tokens_in).desc())
        )
        if project:
            query = query.where(tokens.c.project == project)
        with engine.connect() as connection:
            rows = [_sums(dict(row._mapping)) for row in connection.execute(query)]
        total = {name: sum(row[name] for row in rows) for name in SUMS}
        answer = {"by": by, "days": days, "total": _sums(total), "rows": rows}
        if day:
            answer["day"] = day
        return answer


class _Later:
    """A write handed to the writer (:meth:`AuditLog.later`)."""

    def __init__(self, write) -> None:
        self.write = write


def _since(days: int) -> str:
    """The first local day of the last ``days``, today included."""
    return (datetime.now().astimezone().date() - timedelta(days=max(0, days - 1))).isoformat()


def _sums(row: dict) -> dict:
    """A group's sums as answered: whole counts, the cost rounded to a millionth of a dollar."""
    out = {k: (int(v or 0) if k not in ("cost", "key") else v) for k, v in row.items()}
    out["cost"] = round(float(row.get("cost") or 0.0), 6)
    return out


def _forget_sessions(connection, cutoff: str) -> None:
    """Agent sessions last active before ``cutoff``, and their turns."""
    old = sa.select(sessions.c.id).where(sessions.c.last < cutoff)
    connection.execute(turns.delete().where(turns.c.session_id.in_(old)))
    connection.execute(sessions.delete().where(sessions.c.last < cutoff))
