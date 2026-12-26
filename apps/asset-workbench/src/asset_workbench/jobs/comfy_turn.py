"""ComfyUI work that is not a render -- a describe, a split into layers -- taken in its turn.

ComfyUI is one GPU, and the render line is what serialises it: a describe asked while renders
wait goes after them, first come first served, as a job of the line's own (``describe``,
``split``: :attr:`Line.CALLED`). The caller waits for its answer here, as ``render_and_wait``
waits for a render; the page follows the job by its id like any job of the line, sees its place,
and can take it off.

With no game open there is no line, and nothing renders: the work runs at once.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import TYPE_CHECKING, cast

from sprite_workbench.web.errors import Conflict

from ..services.progress import Job, ProgressBoard

if TYPE_CHECKING:
    from ..services.comfy_service import ComfyService, StoppableClient
    from ..studio import Studio

# What a line job's ``work`` answers when it was stopped before it answered.
STOPPED = {"stopped": True}
# The kinds of ComfyUI work in turn on the render line.
DESCRIBE = "describe"
SPLIT = "split"


def in_turn(
    studio: Studio | None,
    comfy: ComfyService,
    board: ProgressBoard,
    run: Callable[[StoppableClient, Job], dict],
    *,
    kind: str,
    label: str,
    body: dict,
    entry_id: str | None = None,
    job: Job | None = None,
    gave_up: Callable[[], bool] | None = None,
) -> dict | None:
    """``run(client, job)`` in its turn on ``studio``'s render line, as a job ``entry_id`` of
    ``kind``: its answer, or None when it was taken off the line or stopped before it answered.

    ``client`` is a ComfyUI client the job's stop interrupts. ``job`` is the caller's own board
    job under ``entry_id`` (a likeness check describing frame after frame), which the run then
    reports on; without one the run opens its own, done when it ends. ``gave_up`` is asked while
    it waits and runs: True takes it off the line, or stops it at once. A stop asked of the job
    (its jobs bar row, ``POST /progress/{id}/cancel``) does the same. ``studio``'s lines are bound
    (``web.deps.get_studio`` does it); with no studio the run is done here and now. ``body`` names
    the pipeline it goes through (``workflow``), so it runs on the ComfyUI host that pipeline does.
    """

    def work(the_id: str | None) -> dict:
        client = comfy.stoppable()
        own = job is None
        reporting: Job = board.job(the_id, label, total=1) if job is None else job
        reporting.stops_with(client.stop)
        if own:
            reporting.phase("uploading")
        try:
            return run(client, reporting)
        except Exception:
            if reporting.should_stop():
                return dict(STOPPED)
            raise
        finally:
            reporting.stops_with(None)
            if own:
                reporting.done()

    if studio is None:
        with comfy.on(comfy.host_for(body.get("workflow"))):
            answer = work(entry_id)
        return None if answer.get("stopped") else answer

    def giving_up() -> bool:
        asked = entry_id is not None and board.was_cancelled(entry_id)
        return asked or (gave_up is not None and gave_up())

    line = studio.renders
    entry = line.call(kind, body, work, label, entry_id=entry_id)
    answer = line.wait(entry["id"], gave_up=giving_up, stops=True)
    return None if answer.get("stopped") else answer


def node_phase(graph: Mapping[str, object], job: Job) -> Callable[[str], None]:
    """An ``on_node`` for a ComfyUI run of ``graph``: says on ``job`` which node runs now
    (``running <its class_type>``)."""

    def phase(node: str) -> None:
        held = graph.get(node)
        found = (
            cast("dict[str, object]", held).get("class_type") if isinstance(held, dict) else None
        )
        job.phase(f"running {found or 'node'}")

    return phase


def taken_off() -> Conflict:
    """What a caller still waiting answers when its describe or split was taken off the line, or
    stopped, before it answered."""
    return Conflict("line.taken_off", "it was taken off the line before it answered")
