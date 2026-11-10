"""The log dock: the audit trail, paged back from the file and tailed live."""

from __future__ import annotations

import asyncio
import json
import time

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import StreamingResponse
from starlette.concurrency import run_in_threadpool

from sprite_workbench.web.errors import Invalid
from workbench_audit import LEVELS, SOURCES

from ....audit import AuditLog
from ....audit.store import GROUPS
from ....web.deps import get_audit

router = APIRouter()

# How often the live tail looks for new entries, and how long a quiet one goes without a ping.
TAIL_S = 0.25
PING_S = 15.0


@router.get("/audit.json")
def entries(
    before_id: int | None = None,
    level: str | None = Query(None, description="info (all), warn (warnings and errors) or error"),
    source: str | None = Query(None, description="comma-separated sources to keep"),
    project: str | None = None,
    q: str | None = None,
    limit: int = 200,
    audit: AuditLog = Depends(get_audit),
) -> dict:
    """Entries newest first; ``before_id`` pages back through older ones."""
    if level is not None and level not in LEVELS:
        raise Invalid(
            "audit.level_unknown", "level must be one of {allowed}", allowed=", ".join(LEVELS)
        )
    sources = [s for s in (source or "").split(",") if s]
    unknown = [s for s in sources if s not in SOURCES]
    if unknown:
        raise Invalid(
            "audit.source_unknown", "source must be among {allowed}", allowed=", ".join(SOURCES)
        )
    found = audit.query(
        before_id=before_id,
        level=None if level == "info" else level,
        source=sources or None,
        project=project or None,
        q=(q or "").strip() or None,
        limit=limit,
    )
    return {"entries": found, "last_id": audit.last_id}


@router.get("/audit/tokens.json")
def token_counts(
    days: int = Query(30, ge=1, le=366, description="how many days back, today included"),
    project: str | None = None,
    audit: AuditLog = Depends(get_audit),
) -> dict:
    """Tokens the models used: today's totals, and per day and model."""
    return audit.tokens(days=days, project=project or None)


@router.get("/audit/usage.json")
def token_use(
    by: str = Query("day", description="day, provider, model, use or project"),
    days: int = Query(30, ge=1, le=366, description="how many days back, today included"),
    project: str | None = None,
    day: str | None = Query(None, pattern=r"^\d{4}-\d{2}-\d{2}$", description="one local day"),
    audit: AuditLog = Depends(get_audit),
) -> dict:
    """The period's token use in total and one row per ``by`` group, with cache reads, searches
    and the cost estimate; with ``day``, that day's only."""
    if by not in GROUPS:
        raise Invalid("audit.by_unknown", "by must be one of {allowed}", allowed=", ".join(GROUPS))
    return audit.tokens(days=days, project=project or None, by=by, day=day)


def _resumed(last_event_id: str | None) -> int | None:
    """The entry a reconnecting page saw last, or None when it sent no id to go on from."""
    text = (last_event_id or "").strip()
    return int(text) if text.isdigit() else None


@router.get("/audit/stream")
async def stream(
    request: Request, after_id: int | None = None, audit: AuditLog = Depends(get_audit)
):
    """Server-sent events: one ``entry`` event per entry written after ``after_id`` (by default,
    from now on), and a comment line now and then so a quiet stream is not taken for dead. A
    reconnecting page's ``Last-Event-ID`` wins over ``after_id``, as on ``/sync/stream``."""
    resumed = _resumed(request.headers.get("last-event-id"))  # the schema names it
    start = resumed if resumed is not None else after_id
    # Off the event loop: the writer may still be opening (migrating) the file at start-up.
    last = await run_in_threadpool(lambda: audit.last_id) if start is None else start

    async def events():
        nonlocal last
        pinged = time.monotonic()
        yield f": tailing after {last}\n\n"
        while not audit.closed and not await request.is_disconnected():
            fresh = audit.tail(last)
            for entry in fresh:
                last = entry["id"]
                yield f"id: {last}\nevent: entry\ndata: {json.dumps(entry, ensure_ascii=False)}\n\n"
            if not fresh and time.monotonic() - pinged > PING_S:
                pinged = time.monotonic()
                yield ": ping\n\n"
            await asyncio.sleep(TAIL_S)

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
