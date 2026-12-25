"""Where a long request says what it is doing, for the page to poll.

A route that wants to be watched is sent a client-chosen id in an
``X-Progress-Id`` header; it opens a :class:`Job` under that id here, and
``GET /progress/{id}`` reads the job while the request is still running. Routes
stay synchronous -- they answer on the threadpool, so the poll is answered
alongside them. An entry lives only as long as its request.

A job says more than "done of total": the phase it is in, one item per prompt
or image with its own status (and, for an image, its sampler step), the time
it has been running, and whether the person asked it to stop.

A render can also be paused (it holds once the image it is on is done), have single
prompts held or stopped, and be aborted: stopped now, with the image ComfyUI is on
interrupted. The render loop asks :meth:`Job.gate` before each image what to do next.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable

MAX_STOPPED = 64

EMPTY: dict = {
    "label": None,
    "phase": None,
    "done": 0,
    "total": None,
    "items": [],
    "error": None,
    "cancelled": False,
    "elapsed_ms": 0,
    "paused": False,
    "aborted": False,
    "held": [],
    "stopped_prompts": [],
    "waiting_for_comfy": False,
}


class Job:
    """One watched request's state, written by the route and read by the poll.

    Used as a context manager, it is done when the block ends, however it ends::

        with board.job(watch, "checking likeness", total=len(ids)) as job:
            ...
    """

    def __init__(self, board: ProgressBoard | None, id: str | None) -> None:
        self._board = board
        self._id = id

    def __enter__(self) -> Job:
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.done()

    def _write(self, change: Callable[[dict], None]) -> None:
        if self._board is not None and self._id is not None:
            self._board._update(self._id, change)

    def phase(self, name: str) -> None:
        self._write(lambda entry: entry.update(phase=name))

    def counts(self, done: int, total: int | None = None) -> None:
        self._write(lambda entry: entry.update(done=done, total=total))

    def set_items(self, items: list[dict]) -> None:
        self._write(lambda entry: entry.update(items=[dict(item) for item in items]))

    def update_item(self, index: int, **fields) -> None:
        """Change fields of the item at ``index`` (its position in the list)."""

        def change(entry: dict) -> None:
            if 0 <= index < len(entry["items"]):
                entry["items"][index].update(fields)

        self._write(change)

    def items(self) -> list[dict]:
        """A copy of the items as they stand."""
        if self._board is None or self._id is None:
            return []
        return self._board.get(self._id)["items"]

    def should_stop(self) -> bool:
        """True once the person has asked this job to stop."""
        if self._board is None or self._id is None:
            return False
        return self._board.is_cancelled(self._id)

    def gate(self, prompt_index: int) -> str:
        """What to do with the next image of prompt ``prompt_index``: ``"go"``, ``"hold"``
        (the job is paused, or that prompt is held), ``"skip"`` (that prompt was stopped)
        or ``"stop"``."""
        if self._board is None or self._id is None:
            return "go"
        return self._board.gate(self._id, prompt_index)

    def attach(self, interrupt: Callable[[str], object] | None) -> None:
        """How to interrupt one of this job's ComfyUI prompts, for an abort asked from another request."""
        self._write(lambda entry: entry.update(_interrupt=interrupt))

    def stops_with(self, stop: Callable[[], object] | None) -> None:
        """What stops this job's one ComfyUI run at once when it is aborted, for work that is not
        a render (a describe, a split); None once that run has ended."""

        interrupt = None if stop is None else (lambda _prompt, stop=stop: stop())

        def change(entry: dict) -> None:
            entry["_interrupt"] = interrupt
            entry["_current"] = None if interrupt is None else ("", -1)

        self._write(change)

    def submitted(self, prompt_id: str, prompt_index: int) -> None:
        """The ComfyUI prompt now rendering for ``prompt_index``, so an abort knows which to stop;
        one asked while ComfyUI was taking the prompt stops it here."""
        if self._board is not None and self._id is not None:
            self._board.submitted(self._id, prompt_id, prompt_index)

    def comfy_reached(self, reachable: bool) -> None:
        """ComfyUI stopped answering the job's wait (False), or answers again (True)."""
        self._write(lambda entry: entry.update(waiting_for_comfy=not reachable))

    def done(self) -> None:
        if self._board is not None:
            self._board.clear(self._id)


class ProgressBoard:
    """Live state per request id."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._entries: dict[str, dict] = {}
        # Jobs asked to stop that have since ended, newest last: the refine runner asks after a
        # step's job is over whether the person stopped it, to know not to go on.
        self._stopped: list[str] = []
        # Jobs to pause the moment they open: the render queue was paused before their turn.
        self._pause_first: set[str] = set()

    def job(self, id: str | None, label: str, total: int | None = None) -> Job:
        """Open a job under ``id``. With no id nobody is watching, so the job
        records nothing and the caller never has to branch."""
        if id is not None:
            with self._lock:
                entry = {
                    "label": label,
                    "phase": None,
                    "done": 0,
                    "total": total,
                    "items": [],
                    "error": None,
                    "cancelled": False,
                    "paused": False,
                    "aborted": False,
                    "held": [],
                    "stopped_prompts": [],
                    # ComfyUI stopped answering while the job waits on it; it goes on when
                    # ComfyUI answers again (or fails once ComfyUI has been silent too long).
                    "waiting_for_comfy": False,
                    "started": time.monotonic(),
                    # Paused time is not running time: the clock leaves it out.
                    "_paused_at": None,
                    "_paused_ms": 0.0,
                    "_interrupt": None,
                    "_current": None,
                }
                if id in self._pause_first:
                    self._pause_first.discard(id)
                    self._set_paused(entry, True)
                self._entries[id] = entry
        return Job(self if id is not None else None, id)

    def _update(self, id: str, change: Callable[[dict], None]) -> None:
        with self._lock:
            entry = self._entries.get(id)
            if entry is not None:
                change(entry)

    def cancel(self, id: str) -> bool:
        """Ask the job under ``id`` to stop at its next chance; False if none is open.

        One not open yet (a render waiting its turn in the line) is still noted as stopped,
        so the line does not start it.
        """
        with self._lock:
            entry = self._entries.get(id)
            if entry is None:
                if id not in self._stopped:
                    self._stopped = [*self._stopped[-(MAX_STOPPED - 1) :], id]
                return False
            entry["cancelled"] = True
            return True

    def abort(self, id: str) -> bool:
        """Stop the job under ``id`` now: no more images, and the one ComfyUI is on interrupted."""
        with self._lock:
            entry = self._entries.get(id)
            if entry is None:
                return False
            entry["cancelled"] = True
            entry["aborted"] = True
            current, interrupt = entry["_current"], entry["_interrupt"]
        self._interrupt(current, interrupt)
        return True

    def submitted(self, id: str, prompt_id: str, prompt_index: int) -> None:
        """Note the prompt ComfyUI is on, and interrupt it when it was stopped before it had an id."""
        with self._lock:
            entry = self._entries.get(id)
            if entry is None:
                return
            entry["_current"] = (prompt_id, prompt_index)
            unwanted = entry["aborted"] or prompt_index in entry["stopped_prompts"]
            interrupt = entry["_interrupt"]
        if unwanted:
            self._interrupt((prompt_id, prompt_index), interrupt)

    def pause(self, id: str) -> bool:
        """Hold the job under ``id`` once the image it is on is done; False if none is open."""
        with self._lock:
            entry = self._entries.get(id)
            if entry is None:
                return False
            self._set_paused(entry, True)
            return True

    def pause_when_opened(self, id: str) -> None:
        """Pause ``id`` now if it is open, else the moment it opens."""
        with self._lock:
            if id in self._entries:
                self._set_paused(self._entries[id], True)
            else:
                self._pause_first.add(id)

    def resume(self, id: str) -> bool:
        with self._lock:
            self._pause_first.discard(id)
            entry = self._entries.get(id)
            if entry is None:
                return False
            self._set_paused(entry, False)
            return True

    def hold_prompt(self, id: str, prompt_index: int) -> bool:
        """Pass prompt ``prompt_index`` over for now; the job goes on with the others."""

        def hold(entry: dict) -> None:
            if prompt_index not in entry["held"] and prompt_index not in entry["stopped_prompts"]:
                entry["held"].append(prompt_index)

        return self._edit(id, hold)

    def release_prompt(self, id: str, prompt_index: int) -> bool:
        def release(entry: dict) -> None:
            if prompt_index in entry["held"]:
                entry["held"].remove(prompt_index)

        return self._edit(id, release)

    def stop_prompt(self, id: str, prompt_index: int) -> bool:
        """Render nothing more of prompt ``prompt_index``, interrupting its image if one is on."""
        with self._lock:
            entry = self._entries.get(id)
            if entry is None:
                return False
            if prompt_index not in entry["stopped_prompts"]:
                entry["stopped_prompts"].append(prompt_index)
            if prompt_index in entry["held"]:
                entry["held"].remove(prompt_index)
            current, interrupt = entry["_current"], entry["_interrupt"]
        if current is not None and current[1] == prompt_index:
            self._interrupt(current, interrupt)
        return True

    def gate(self, id: str, prompt_index: int) -> str:
        with self._lock:
            entry = self._entries.get(id)
            if entry is None:
                return "go"
            if entry["cancelled"]:
                return "stop"
            if prompt_index in entry["stopped_prompts"]:
                return "skip"
            if entry["paused"] or prompt_index in entry["held"]:
                return "hold"
            return "go"

    def _edit(self, id: str, change: Callable[[dict], None]) -> bool:
        with self._lock:
            entry = self._entries.get(id)
            if entry is None:
                return False
            change(entry)
            return True

    @staticmethod
    def _set_paused(entry: dict, paused: bool) -> None:
        if paused and not entry["paused"]:
            entry["_paused_at"] = time.monotonic()
        elif not paused and entry["paused"] and entry["_paused_at"] is not None:
            entry["_paused_ms"] += (time.monotonic() - entry["_paused_at"]) * 1000
            entry["_paused_at"] = None
        entry["paused"] = paused

    @staticmethod
    def _interrupt(current, interrupt) -> None:
        # Outside the lock, since it is a request to ComfyUI. One that cannot be reached has
        # nothing running to interrupt, and the gate stops the job before its next image anyway.
        if current is None or interrupt is None:
            return
        try:
            interrupt(current[0])
        except Exception:  # noqa: BLE001
            pass

    def is_cancelled(self, id: str) -> bool:
        """Whether ``id`` was asked to stop; cheap, since a render checks it per step."""
        with self._lock:
            entry = self._entries.get(id)
            return bool(entry and entry["cancelled"])

    def get(self, id: str) -> dict:
        """The entry for ``id``, or the empty shape when there is none."""
        with self._lock:
            entry = self._entries.get(id)
            if entry is None:
                return {**EMPTY, "items": [], "held": [], "stopped_prompts": []}
            copy = {k: v for k, v in entry.items() if k != "started" and not k.startswith("_")}
            copy["items"] = [dict(item) for item in entry["items"]]
            copy["held"] = list(entry["held"])
            copy["stopped_prompts"] = list(entry["stopped_prompts"])
            # A paused job's clock stands still.
            now = entry["_paused_at"] if entry["_paused_at"] is not None else time.monotonic()
            copy["elapsed_ms"] = max(
                0, round((now - entry["started"]) * 1000 - entry["_paused_ms"])
            )
            return copy

    def clear(self, id: str | None) -> None:
        if id is None:
            return
        with self._lock:
            self._pause_first.discard(id)
            entry = self._entries.pop(id, None)
            if entry and entry["cancelled"]:
                self._stopped = [*self._stopped[-(MAX_STOPPED - 1) :], id]

    def mark_stopped(self, id: str) -> None:
        """Note that ``id`` was asked to stop although it never opened (taken off the line)."""
        with self._lock:
            if id not in self._stopped:
                self._stopped = [*self._stopped[-(MAX_STOPPED - 1) :], id]

    def unmark_stopped(self, id: str) -> None:
        """Forget that ``id`` was stopped: the id is being used again, for a new job."""
        with self._lock:
            self._stopped = [s for s in self._stopped if s != id]

    def was_cancelled(self, id: str) -> bool:
        """Whether ``id`` was asked to stop, while it runs or after it ended."""
        with self._lock:
            entry = self._entries.get(id)
            return bool(entry and entry["cancelled"]) or id in self._stopped
