"""What changed, live: one stream of server-sent events for the whole page (docs/spec/sync.md).

Every change to a document the server writes (a board), and to a game's list of boards, is an
event with its id ``<epoch>:<seq>``, naming its game (``scope``, ``docsync.scope_of``). Asked
under a game's prefix (``/games/<id>/sync/stream``) the stream tells only that game's events;
asked without one (nothing of the page does), every game's (ADR 0009). The browser sends the last id back when it reconnects, and
the stream goes on from there; when it cannot (the server restarted, too much was missed) it
says ``reset`` and the page rereads what it shows.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping

from fastapi import APIRouter, Request
from fastapi.responses import StreamingResponse

from ....docsync import BUS, scope_of
from ....studio import Studio

router = APIRouter()

# How long one wait lasts before the stream looks whether the page is still there, and how long a
# quiet stream goes without a ping (so it is not taken for dead). A stopping server cancels it
# after its graceful second (workbench_core.server).
WAIT_S = 1.0
PING_S = 15.0
# How long the browser waits before it reconnects.
RETRY_MS = 1000


def _resumed(last_event_id: str | None) -> int | None:
    """Where a reconnecting page left off on this bus; None when it cannot go on from there."""
    epoch, _, seq = (last_event_id or "").partition(":")
    if epoch != BUS.epoch or not seq.isdigit():
        return None
    return int(seq) if BUS.since(int(seq)) is not None else None


def _event(name: str, data: Mapping[str, object], seq: int | None = None) -> str:
    head = f"id: {BUS.epoch}:{seq}\n" if seq is not None else ""
    return f"{head}event: {name}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def _told_here(request: Request) -> Callable[[Mapping[str, object]], bool]:
    """Which events this stream tells: under a game's prefix (web/game_scope.py puts its studio
    on the request) that game's and those of no game; without one, all of them."""
    studio: Studio | None = getattr(request.state, "named_studio", None)
    if studio is None:
        return lambda _event: True
    scope = scope_of(studio.folder)
    return lambda event: event.get("scope") in (None, scope)


@router.get("/sync/stream")
async def stream(request: Request):
    """``hello`` first (``{epoch, seq}``), or ``reset`` for a page that cannot go on from where it
    left off; then ``doc`` (``{doc, rev, client, batch}``) and ``list`` events as they come."""
    last_event_id = request.headers.get("last-event-id")  # the schema names it; FastAPI does not
    resumed = _resumed(last_event_id)
    told_here = _told_here(request)

    async def events():
        last = BUS.last if resumed is None else resumed
        yield f"retry: {RETRY_MS}\n\n"
        hello = "reset" if last_event_id and resumed is None else "hello"
        yield _event(hello, {"epoch": BUS.epoch, "seq": last}, last)
        quiet = 0.0
        while not await request.is_disconnected():
            found = await BUS.wait(last, WAIT_S)
            if found is None:
                last = BUS.last
                yield _event("reset", {"epoch": BUS.epoch, "seq": last}, last)
                continue
            said = False
            for event in found:
                # The bus numbers every event it tells, and the host names its kind.
                seq = event["seq"]
                last = seq if isinstance(seq, int) else last
                if told_here(event):
                    said = True
                    yield _event(str(event["kind"]), event, last)
            # Another game's events say nothing here: the stream is still quiet.
            quiet = 0.0 if said else quiet + WAIT_S
            if quiet >= PING_S:
                quiet = 0.0
                yield ": ping\n\n"

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
