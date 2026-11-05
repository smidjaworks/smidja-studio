"""The renders of one project, in line, run on the server one at a time.

A render used to be one long request, and the line behind it lived in the page: a reload
lost the line (a copy in ``waiting.json`` had to be offered back), a dropped request left
the page guessing, and a busy project answered 409. Here the line belongs to the project's
studio and a worker thread of its own takes the renders in the order they were asked for;
the page only asks (``POST /renders``) and watches (``GET /renders``, and ``GET
/progress/{id}`` for the one running, whose board job has the entry's id).

The line is kept in ``render_queue.json`` in the project's ``.asset-workbench/``, written
on every change of state and whenever an image of the running render starts or ends. So
a server stopped mid-render loses nothing that was done: the render opens as
``interrupted`` with the images it had made, the line opens paused, and **resume** carries
on with exactly the images still to make (their seeds and words were written down), ahead
of the renders that were waiting.

Pausing holds the line: nothing new starts, and the running render holds once the image it
is on is done (see :meth:`ProgressBoard.pause`). Stopping takes renders off the line, and
stops the running one after its image or at once (an abort interrupts ComfyUI).
A render that failed because ComfyUI stopped answering pauses the line too (``reason``
``comfy``) when renders wait behind it, since they would only fail the same way.

What a render *is* -- which images, made how -- is the runner's business, handed in by
:meth:`RenderQueue.bind`; this only keeps the line, so tests drive it with a fake.
"""

from __future__ import annotations

import copy
import threading
import uuid
from collections.abc import Callable
from contextlib import AbstractContextManager as ContextManager
from contextlib import nullcontext
from pathlib import Path

from comfy_batch import Unreachable
from sprite_workbench.web.errors import Invalid

from ... import clock
from ...projectdir import project_file

# What the runner knows how to render. ``items`` is a list of exact images (prompt, words,
# seed): what an interrupted render resumes as.
KINDS = ("queue", "retry", "more", "prompts", "items", "edit")
ENDED = ("done", "failed", "stopped")
STATES = ("waiting", "running", "interrupted", *ENDED)
# A line this long is a mistake, not a plan; keep the file bounded.
MAX_WAITING = 100
# Finished renders stay listed for a while, so a page that was away can read how they went.
MAX_ENDED = 30
MAX_LABEL = 80
MAX_ID = 80
# An item's own status that means it still has to be made.
UNFINISHED = ("queued", "running")
# What an image is, enough to make it again exactly.
ITEM_KEYS = ("prompt_index", "image_index", "seed", "prompt", "lyrics", "from_id")
# How often a wait for a render looks whether its caller gave up on it (a refine loop stopped).
WAIT_S = 0.25


def _is_entry(e) -> bool:
    return (
        isinstance(e, dict)
        and isinstance(e.get("id"), str)
        and e.get("kind") in KINDS
        and isinstance(e.get("body"), dict)
        and e.get("state") in STATES
    )


class RenderQueue:
    """One project's line of renders, backed by render_queue.json in its folder.

    ``runner`` (from :meth:`bind`) has ``validate(kind, body)``, which raises a ValueError
    for a render that cannot run, and ``run(entry_id, kind, body, keep)``, which renders
    under the board job ``entry_id`` and returns its answer; ``keep(plan=..., items=...)``
    records how the render is made and where each image stands, for a resume. ``board`` is
    the progress board the runner's jobs are on, for pausing and stopping the running one.
    """

    def __init__(self, folder: Path) -> None:
        self.file = project_file(Path(folder), "queue")
        self.path = self.file.path
        # The page's waiting list from before the line was kept here, taken in once.
        legacy_file = project_file(Path(folder), "waiting")
        legacy_waiting = [
            e
            for e in legacy_file.read()
            if isinstance(e, dict)
            and isinstance(e.get("id"), str)
            and isinstance(e.get("body"), dict)
        ]
        self._lock = threading.RLock()
        self._changed = threading.Condition(self._lock)
        self._runner = None
        self._board = None
        self._thread: threading.Thread | None = None
        self._closing = False
        # The full answer of each finished render and the error of each failed one, for a
        # caller waiting on it; kept in memory only, the file has a summary.
        self._answers: dict[str, dict] = {}
        self._errors: dict[str, BaseException] = {}
        # Which generate tab a render is asked in, and how to run it as that tab's (the
        # Studio points these at its tabs); a render from before tabs is the first tab's.
        self.tab_of: Callable[[], str] = lambda: "1"
        self.scope: Callable[[str | None], ContextManager] = lambda tab: nullcontext()
        self.entries: list[dict] = []
        for kept in self.file.read():
            if not _is_entry(kept):
                continue
            if kept["state"] == "running":
                # It did not finish: the server stopped under it.
                kept = {**kept, "state": "interrupted"}
            self.entries.append(kept)
        known = {e["id"] for e in self.entries}
        for old in legacy_waiting:
            if old["id"] not in known and old.get("kind") in KINDS:
                self.entries.append(
                    self._new(old["kind"], old["body"], old.get("label", ""), old["id"])
                )
        # After a restart nothing starts by itself: the GPU stays quiet until the person says so.
        stale = any(e["state"] in ("waiting", "interrupted") for e in self.entries)
        self.paused = stale
        self.reason: str | None = "restarted" if stale else None
        if legacy_file.path.exists():
            self._save()
            legacy_file.path.unlink(missing_ok=True)

    # ---- wiring ----------------------------------------------------------------

    def bind(self, runner, board) -> None:
        """Hand over what renders and the board it reports on; starts the worker once."""
        with self._lock:
            if self._runner is not None or self._closing:
                return
            self._runner, self._board = runner, board
            self._thread = threading.Thread(
                target=self._work, name=f"renders-{self.path.parent.parent.name}", daemon=True
            )
            self._thread.start()

    def close(self) -> None:
        """The project is closing: the worker takes nothing more. A render running goes on
        to its end (the server stopping leaves it interrupted, to resume next time)."""
        with self._lock:
            self._closing = True
            self._changed.notify_all()

    def join(self, timeout: float = 5.0) -> None:
        if self._thread is not None:
            self._thread.join(timeout)

    # ---- reading ---------------------------------------------------------------

    def state(self) -> dict:
        with self._lock:
            return {
                "paused": self.paused,
                "reason": self.reason,
                "running": self._running_id(),
                "entries": [copy.deepcopy(e) for e in self.entries],
            }

    def get(self, entry_id: str) -> dict:
        with self._lock:
            return copy.deepcopy(self._find(entry_id))

    @property
    def busy(self) -> bool:
        """Whether anything is running or waiting its turn."""
        with self._lock:
            return any(e["state"] in ("running", "waiting") for e in self.entries)

    def _running_id(self) -> str | None:
        return next((e["id"] for e in self.entries if e["state"] == "running"), None)

    def _find(self, entry_id: str) -> dict:
        for e in self.entries:
            if e["id"] == entry_id:
                return e
        raise KeyError(entry_id)

    # ---- asking ------------------------------------------------------------------

    def _new(self, kind: str, body: dict, label: str, entry_id: str | None) -> dict:
        return {
            "id": entry_id or "rq-" + uuid.uuid4().hex[:12],
            "kind": kind,
            "body": body,
            "tab": self.tab_of(),
            "label": str(label or "rendering")[:MAX_LABEL],
            "state": "waiting",
            "asked_at": clock.now(),
            "started_at": None,
            "ended_at": None,
            "plan": None,
            "items": [],
            "result": None,
            "error": None,
            "resumed": False,
        }

    def submit(self, kind: str, body: dict, label: str = "", entry_id: str | None = None) -> dict:
        """Put a render at the end of the line; answers at once with its entry."""
        if kind not in KINDS:
            raise Invalid(
                "line.kind_unknown", "kind must be one of {allowed}", allowed=", ".join(KINDS)
            )
        if not isinstance(body, dict):
            raise Invalid("line.body_not_object", "a render's body must be an object")
        if entry_id is not None and not (isinstance(entry_id, str) and 0 < len(entry_id) <= MAX_ID):
            raise Invalid("line.bad_id", "a render's id must be a short string")
        with self._lock:
            if self._runner is not None:
                # Refused now rather than when its turn comes: no prompts, no such workflow.
                with self.scope(self.tab_of()):
                    self._runner.validate(kind, body)
            if sum(e["state"] == "waiting" for e in self.entries) >= MAX_WAITING:
                raise Invalid("line.full", "at most {max} renders can wait", max=MAX_WAITING)
            if entry_id is not None:
                same = next((e for e in self.entries if e["id"] == entry_id), None)
                if same is not None and same["state"] not in ENDED:
                    # Asked again under the same id (a page retrying its request): the same render.
                    return copy.deepcopy(same)
                # An id used again after its render ended is a new render.
                self.entries = [e for e in self.entries if e["id"] != entry_id]
                self._answers.pop(entry_id, None)
                self._errors.pop(entry_id, None)
                if self._board is not None:
                    self._board.unmark_stopped(entry_id)
            entry = self._new(kind, body, label, entry_id)
            self.entries.append(entry)
            self._trim()
            self._save()
            self._changed.notify_all()
            return copy.deepcopy(entry)

    def wait(self, entry_id: str, gave_up: Callable[[], bool] | None = None) -> dict:
        """Block until the render ends and return its answer, or raise what it raised.

        ``gave_up`` is asked while it waits; a True takes a render that has not started off
        the line (a refine loop stopped while its render was waiting) and answers as stopped.
        """
        with self._lock:
            entry = None
            while True:
                entry = next((e for e in self.entries if e["id"] == entry_id), None)
                # Gone means taken off the line before its turn.
                if entry is None or entry["state"] in ENDED or entry["state"] == "interrupted":
                    break
                if entry["state"] == "waiting" and gave_up is not None and gave_up():
                    self._end(entry, "stopped")
                    self._save()
                    break
                self._changed.wait(WAIT_S)
            if entry_id in self._errors:
                raise self._errors.pop(entry_id)
            answer = self._answers.pop(entry_id, None)
            if answer is not None:
                return answer
            made = ((entry or {}).get("result") or {}).get("run_image_ids") or []
            return {"run_image_ids": list(made), "failed": [], "skipped": [], "stopped": True}

    # ---- controlling -----------------------------------------------------------------

    def pause(self) -> dict:
        """Hold the line; the running render holds once the image it is on is done."""
        with self._lock:
            self.paused, self.reason = True, "asked"
            running = self._running_id()
            if running is not None and self._board is not None:
                self._board.pause_when_opened(running)
            self._changed.notify_all()
            return self.state()

    def resume(self) -> dict:
        """Let the line go on. An interrupted render goes first, with only what it had left."""
        with self._lock:
            for e in self.entries:
                if e["state"] == "interrupted":
                    self._requeue(e)
            # Interrupted renders were the oldest work; they lead the line again (a stable sort,
            # so everything else keeps its order).
            self.entries.sort(
                key=lambda e: 0 if e["state"] == "waiting" and e.get("resumed") else 1
            )
            self.paused, self.reason = False, None
            running = self._running_id()
            if running is not None and self._board is not None:
                self._board.resume(running)
            self._save()
            self._changed.notify_all()
            return self.state()

    def stop(self, *, now: bool = True, clear: bool = True) -> dict:
        """Stop the running render (at once, or after its image) and, with ``clear``, every
        render waiting. A line emptied this way is no longer paused, so the next render runs."""
        with self._lock:
            if clear:
                for e in self.entries:
                    if e["state"] in ("waiting", "interrupted"):
                        self._end(e, "stopped")
                self.paused, self.reason = False, None
            running = self._running_id()
            if running is not None and self._board is not None:
                (self._board.abort if now else self._board.cancel)(running)
                # A paused render is holding; it has to be let go to see the stop.
                self._board.resume(running)
            self._save()
            self._changed.notify_all()
            return self.state()

    def stop_entry(self, entry_id: str, *, now: bool = True) -> dict:
        """Stop one render: off the line if it is waiting, stopped if it is running."""
        with self._lock:
            entry = self._find(entry_id)
            if entry["state"] in ("waiting", "interrupted"):
                self._end(entry, "stopped")
            elif entry["state"] == "running" and self._board is not None:
                (self._board.abort if now else self._board.cancel)(entry_id)
                self._board.resume(entry_id)
            self._save()
            self._changed.notify_all()
            return copy.deepcopy(entry)

    def remove(self, entry_id: str) -> None:
        """Take a waiting render off the line, or forget an ended one; a running one is refused."""
        with self._lock:
            entry = self._find(entry_id)
            if entry["state"] == "running":
                raise Invalid("line.running", "that render is running; stop it first")
            if entry["state"] in ("waiting", "interrupted") and self._board is not None:
                self._board.mark_stopped(entry_id)
            self.entries = [e for e in self.entries if e["id"] != entry_id]
            if not any(
                e["state"] in ("waiting", "interrupted") for e in self.entries
            ) and self.reason in ("restarted", "comfy"):
                self.paused, self.reason = False, None
            self._save()
            self._changed.notify_all()

    def running_entry(self, entry_id: str) -> dict:
        """The entry, refused unless it is the one running (prompt controls act on it)."""
        with self._lock:
            entry = self._find(entry_id)
            if entry["state"] != "running":
                raise Invalid("line.not_running", "that render is not running")
            return copy.deepcopy(entry)

    # ---- the worker -------------------------------------------------------------

    def _next(self) -> dict | None:
        return next((e for e in self.entries if e["state"] == "waiting"), None)

    def _work(self) -> None:
        while True:
            with self._lock:
                while not self._closing and (self.paused or self._next() is None):
                    self._changed.wait()
                if self._closing:
                    return
                entry = self._next()
                if self._board.was_cancelled(entry["id"]):
                    # Its caller stopped it while it waited (a refine loop).
                    self._end(entry, "stopped")
                    self._save()
                    continue
                entry.update(state="running", started_at=clock.now())
                kind, body, entry_id = entry["kind"], copy.deepcopy(entry["body"]), entry["id"]
                tab = entry.get("tab")
                self._save()
                self._changed.notify_all()
            try:
                with self.scope(tab):
                    answer = self._runner.run(entry_id, kind, body, self._keeper(entry_id))
            except Exception as e:  # noqa: BLE001 -- handed to whoever waits, kept as text
                with self._lock:
                    self._errors[entry_id] = e
                    self._end(self._find(entry_id), "failed", error=str(e))
                    # ComfyUI stopped answering: what waits would fail the same way, so the line
                    # holds it until the person resumes, once ComfyUI is back.
                    if isinstance(e, Unreachable) and self._next() is not None:
                        self.paused, self.reason = True, "comfy"
                    self._save()
                    self._changed.notify_all()
                continue
            with self._lock:
                self._answers[entry_id] = answer
                stopped = bool(answer.get("stopped"))
                self._end(
                    self._find(entry_id), "stopped" if stopped else "done", result=_summary(answer)
                )
                if stopped:
                    self._release_if_idle()
                self._save()
                self._changed.notify_all()

    def _release_if_idle(self) -> None:
        """A stopped render with nothing behind it leaves nothing to hold: a pause asked for
        it would otherwise keep the next render waiting with no control on the page to free it."""
        if self.reason == "asked" and not any(
            e["state"] in ("waiting", "interrupted") for e in self.entries
        ):
            self.paused, self.reason = False, None

    def _keeper(self, entry_id: str):
        last: list = [None]

        def keep(plan: dict | None = None, items: list[dict] | None = None) -> None:
            with self._lock:
                try:
                    entry = self._find(entry_id)
                except KeyError:
                    return
                if plan is not None:
                    entry["plan"] = plan
                if items is not None:
                    shape = [(i.get("status"), i.get("image_id")) for i in items]
                    if shape == last[0] and plan is None:
                        return  # a sampler step: nothing a resume needs
                    last[0] = shape
                    entry["items"] = [
                        {k: i.get(k) for k in (*ITEM_KEYS, "status", "image_id")} for i in items
                    ]
                self._save()

        return keep

    # ---- keeping ------------------------------------------------------------------

    def _end(
        self, entry: dict, state: str, *, result: dict | None = None, error: str | None = None
    ) -> None:
        entry.update(state=state, ended_at=clock.now())
        if result is not None:
            entry["result"] = result
        if error is not None:
            entry["error"] = error
        if state == "stopped" and entry.get("started_at") is None and self._board is not None:
            # Never started: tell anyone asking the board about it (the refine loop) it was stopped.
            self._board.mark_stopped(entry["id"])

    def _requeue(self, entry: dict) -> None:
        """An interrupted render back in line, as exactly the images it had still to make."""
        left = [i for i in entry.get("items") or [] if i.get("status") in UNFINISHED]
        plan = entry.get("plan")
        if plan and entry.get("items"):
            if not left:
                self._end(
                    entry,
                    "done",
                    result={
                        "run_image_ids": [
                            i["image_id"] for i in entry["items"] if i.get("image_id")
                        ]
                    },
                )
                return
            entry["kind"] = "items"
            entry["body"] = {
                **plan,
                "items": [{k: i.get(k) for k in ITEM_KEYS if i.get(k) is not None} for i in left],
            }
            entry["items"] = []
        # With no plan written it never got as far as its first image: it runs again as asked.
        entry.update(state="waiting", started_at=None, resumed=True)

    def _trim(self) -> None:
        ended = [e for e in self.entries if e["state"] in ENDED]
        if len(ended) > MAX_ENDED:
            drop = {e["id"] for e in ended[: len(ended) - MAX_ENDED]}
            self.entries = [e for e in self.entries if e["id"] not in drop]
            # Nobody waited for these; their answers would only pile up.
            for entry_id in drop:
                self._answers.pop(entry_id, None)
                self._errors.pop(entry_id, None)

    def _save(self) -> None:
        self._trim()
        self.file.write(self.entries)


def _summary(answer: dict) -> dict:
    """What the file keeps of a render's answer: enough to say how it went."""
    return {
        "run_image_ids": list(answer.get("run_image_ids") or []),
        "failed": len(answer.get("failed") or [])
        or sum(1 for o in answer.get("retried") or [] if o.get("error")),
        "stopped": bool(answer.get("stopped")),
        "aborted": answer.get("aborted", 0),
        "not_rendered": answer.get("not_rendered", 0),
        # Overrides the preset could not take, named node.widget.
        "skipped": list(answer.get("skipped") or []),
    }
