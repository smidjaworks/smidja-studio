"""A line of long jobs of one project, run on the server one at a time, kept on disk.

The render line was the first: a render used to be one long request, a reload lost the line,
and a busy project answered 409. Here a line belongs to the project's studio, a worker thread of
its own takes the jobs in the order they were asked for, and the page only asks and watches.
Every long job that must outlive a reload is on a line: what shares a resource (ComfyUI is one
GPU) shares a line, so the line is what serialises it.

The line is kept in its state file in the project's ``.asset-workbench/``, written on every
change of state and whenever the running job records progress (``keep``). So a server stopped
mid-job loses nothing that was done: the job opens as ``interrupted``, the line opens paused,
and **resume** carries on with what was left (:meth:`Line.resume_as` says what that is), ahead
of the jobs that were waiting. A line may hold a job the same way when it fails for a reason
that is not its own (:meth:`Line.keeps_job`: a recipe run when ComfyUI does not answer).

A job may also **park** (answer ``{"parked": {...}}``): it waits for the person, out of the
line, and :meth:`Line.go_on` puts it back at the head with what they gave.

Pausing holds the line: nothing new starts, and the running job holds at its next safe point
(the progress board's pause). Stopping takes jobs off the line and stops the running one at its
next safe point, or at once.

What a job *is* is the runner's business, handed in by :meth:`Line.bind`: ``validate(kind,
body)`` raises for a job that cannot run, and ``run(entry_id, kind, body, keep)`` does it under
the board job ``entry_id`` and answers. A line of a kind of work subclasses this for the parts
that are its own (the render line: which images were left, what a stopped render answers).

A job of a **called** kind (``CALLED``: the render line's describe and split) is handed its work
with it (:meth:`Line.call`): a function of the job's id, run in its turn, whose answer is kept
whole as the job's ``result`` for whoever reads it. The work lives in memory only: such a job
still in line when the server stops ends stopped as the line opens again (``RESTARTED``), since
nobody waits for it any more.
"""

from __future__ import annotations

import copy
import logging
import threading
import uuid
from collections.abc import Callable, Mapping, Sequence
from contextlib import AbstractContextManager as ContextManager
from contextlib import nullcontext
from datetime import datetime
from pathlib import Path
from typing import TypedDict, cast

from sprite_workbench.web.errors import Conflict, Invalid, Missing

from .. import clock
from ..projectdir import project_file

log = logging.getLogger(__name__)

ENDED = ("done", "failed", "stopped")
# ``parked``: the job stopped for the person (a review, a pick) and goes on when they say so;
# it holds no place in the line meanwhile, and a restart leaves it parked.
STATES = ("waiting", "running", "interrupted", "parked", *ENDED)
# Not running and not ended: what a stop of the whole line takes off it.
HELD = ("waiting", "interrupted", "parked")
# A line this long is a mistake, not a plan; keep the file bounded.
MAX_WAITING = 100
# Finished jobs stay listed for a while, so a page that was away can read how they went.
MAX_ENDED = 30
MAX_LABEL = 80
MAX_ID = 80
# How often a wait for a job looks whether its caller gave up on it.
WAIT_S = 0.25
# What tells how far an item is: the file is written again when one of these changes.
MADE_KEYS = ("status", "image_id", "prompt_id", "take")
# What a called job still in line at a restart ends with.
RESTARTED = "cut off by a restart"
# The state file the render line keeps its jobs in: the line itself, and whoever reads a project's
# line without its studio (a set renamed while its project is closed).
RENDER_LINE = "queue"
# How many of the last jobs that ended done a line learns its pace from (:meth:`Line.left`).
LEARN_FROM = 5
# What is still the line's to do: running, waiting its turn, or cut off and waiting for a resume.
AHEAD = ("running", "waiting", "interrupted")


class LineLeft(TypedDict):
    """The work left on a line: the jobs still ahead of it, and about how many seconds they take,
    as long as its last jobs that ended done took (None until one has, 0 with nothing ahead)."""

    jobs: int
    seconds: int | None


class AgainOf(TypedDict):
    """What a job asked again (``POST /generate/again``) renders, said on its row: the pipeline
    and the words, and the asset it is one more of (a library entry, or a held render)."""

    pipeline: str
    words: str
    library: str | None
    render: str | None


class Filed(TypedDict, total=False):
    """Where a job is filed when that is not the tab open as it is asked: its own ``tab`` (None:
    filed in no tab), and for a render asked again, what it is again of (``again``). ``host`` is
    the saved ComfyUI a render was asked for (the render line's own)."""

    tab: str | None
    again: AgainOf
    host: str


def _seconds_between(start: object, end: object) -> float | None:
    """The seconds from one stamp to another (``clock.now``); None when either is no stamp."""
    try:
        began, ended = datetime.fromisoformat(str(start)), datetime.fromisoformat(str(end))
    except (TypeError, ValueError):
        return None
    return max(0.0, (ended - began).total_seconds())


def work_left(entries: Sequence[Mapping[str, object]], now: str) -> LineLeft:
    """What is left of a line of ``entries`` at ``now``: each job ahead takes as long as the last
    few that ended done took on average; the running one, that less what it has run so far."""
    ahead = [e for e in entries if e.get("state") in AHEAD]
    took = [
        seconds
        for e in reversed(entries)
        if e.get("state") == "done"
        and (seconds := _seconds_between(e.get("started_at"), e.get("ended_at"))) is not None
    ][:LEARN_FROM]
    if not ahead:
        return {"jobs": 0, "seconds": 0}
    if not took:
        return {"jobs": len(ahead), "seconds": None}
    each = sum(took) / len(took)
    total = 0.0
    for e in ahead:
        ran = _seconds_between(e.get("started_at"), now) if e.get("state") == "running" else None
        total += max(each - (ran or 0.0), 0.0)
    return {"jobs": len(ahead), "seconds": round(total)}


def kept_entries(folder: Path, state_file: str) -> list[dict]:
    """The jobs a line keeps in ``folder``'s ``state_file``, read without a ``Line`` (a game that
    is not open): the rows as the file holds them, each a dict with a state of ``STATES``."""
    stored = project_file(Path(folder), state_file).read()
    return [
        row
        for row in (stored if isinstance(stored, list) else [])
        if isinstance(row, dict) and row.get("state") in STATES
    ]


class Line:
    """One project's line of jobs of the kinds in ``KINDS``, backed by a state file.

    ``runner`` (from :meth:`bind`) validates and runs a job; ``board`` is the progress board
    the runner's jobs are on, for pausing and stopping the running one.
    """

    # The kinds of job this line runs, the state file it is kept in, what a job is called in
    # a refusal and in its thread's name, and the label of one asked without a label.
    KINDS: tuple[str, ...] = ()
    STATE_FILE = ""
    NOUN = "job"
    DEFAULT_LABEL = "working"
    ID_PREFIX = "jb-"
    # The keys of a progress part (``items``) worth keeping for a resume.
    ITEM_KEYS: tuple[str, ...] = ()
    # The kinds (among KINDS) whose work is handed in with the job (:meth:`call`), not run by
    # the runner.
    CALLED: tuple[str, ...] = ()

    def __init__(self, folder: Path) -> None:
        self.file = project_file(Path(folder), self.STATE_FILE)
        self.path = self.file.path
        self._lock = threading.RLock()
        self._changed = threading.Condition(self._lock)
        self._runner = None
        self._board = None
        self._thread: threading.Thread | None = None
        self._closing = False
        # The full answer of each finished job and the error of each failed one, for a caller
        # waiting on it; kept in memory only, the file has a summary.
        self._answers: dict[str, dict] = {}
        self._errors: dict[str, BaseException] = {}
        # The work of each called job not yet run, by its id (:meth:`call`).
        self._calls: dict[str, Callable[[str], dict]] = {}
        # Which generate tab a job is asked in, and how to run it as that tab's (the Studio
        # points these at its tabs); a job from before tabs is the first tab's.
        self.tab_of: Callable[[], str] = lambda: "1"
        self.scope: Callable[[str | None], ContextManager] = lambda tab: nullcontext()
        self.entries: list[dict] = []
        stored = self.file.read()
        for kept in stored if isinstance(stored, list) else []:
            if not self._is_entry(kept):
                continue
            if kept["kind"] in self.CALLED and kept["state"] not in (*ENDED, "parked"):
                # Its work went with the server, and so did whoever waited for it.
                kept = {**kept, "state": "stopped", "ended_at": clock.now(), "error": RESTARTED}
            elif kept["state"] == "running":
                # It did not finish: the server stopped under it.
                kept = {**kept, "state": "interrupted"}
            self.entries.append(kept)
        self._open_paused_if_stale()

    def _open_paused_if_stale(self) -> None:
        # After a restart nothing starts by itself: the GPU stays quiet until the person says so.
        stale = any(e["state"] in ("waiting", "interrupted") for e in self.entries)
        self.paused = stale
        self.reason: str | None = "restarted" if stale else None

    def _is_entry(self, e) -> bool:
        return (
            isinstance(e, dict)
            and isinstance(e.get("id"), str)
            and e.get("kind") in self.KINDS
            and isinstance(e.get("body"), dict)
            and e.get("state") in STATES
        )

    # ---- what a kind of line says for itself -----------------------------------------

    def around(self, entry: Mapping[str, object]) -> ContextManager[None]:
        """What a job runs inside: as the tab's it was asked in."""
        return self.scope(cast("str | None", entry.get("tab")))

    def resume_as(self, entry: dict) -> dict | None:
        """An interrupted job back in line: change ``entry`` (kind, body) to what is left, or
        answer the result it ends with when nothing is. Runs it again as asked by default."""
        return None

    def item_keys(self, kind: str) -> tuple[str, ...]:
        """What the file keeps of each item of a ``kind`` job, beside how far it is."""
        return self.ITEM_KEYS

    def pictures_of(self, entry: Mapping[str, object]) -> list[str]:
        """The ids of the pictures a job has made so far, for the jobs page's pane; none by
        default (a line whose jobs make pictures says which)."""
        return []

    def summary(self, answer: dict) -> dict:
        """What the file keeps of a job's answer."""
        return {"stopped": bool(answer.get("stopped"))}

    def stopped_answer(self, entry: dict | None) -> dict:
        """What a wait answers for a job stopped before it could answer itself."""
        return {"stopped": True}

    def holds_line(self, error: BaseException) -> str | None:
        """A pause reason when a job's failure means the jobs behind it would fail the same way."""
        return None

    def failure_of(self, error: BaseException) -> Mapping[str, object] | None:
        """Why a job failed, as an Error object the page says in its own words (kept as the
        entry's ``failure``, beside ``error``'s text); None (the default) leaves the text alone."""
        return None

    def keeps_job(self, entry: dict, error: BaseException) -> str | None:
        """A pause reason when a job's failure is not its own doing and it can go on from where
        it was: the job does not end failed, it stays on the line cut off (``interrupted``, its
        ``error`` saying why) and the line holds, so **resume** carries on with it as after a
        restart. None (the default) lets the job fail."""
        return None

    # ---- wiring ----------------------------------------------------------------

    def bind(self, runner, board) -> None:
        """Hand over what runs the jobs and the board it reports on; starts the worker once."""
        with self._lock:
            if self._runner is not None or self._closing:
                return
            self._runner, self._board = runner, board
            name = f"{self.NOUN}s-{self.path.parent.parent.name}"
            self._thread = threading.Thread(target=self._work, name=name, daemon=True)
            self._thread.start()

    def close(self) -> None:
        """The project is closing: the worker takes nothing more. A job running goes on to its
        end (the server stopping, or failing it meanwhile, leaves it interrupted, to resume next
        time)."""
        with self._lock:
            self._closing = True
            self._changed.notify_all()

    def join(self, timeout: float = 5.0) -> None:
        if self._thread is not None:
            self._thread.join(timeout)

    # ---- reading ---------------------------------------------------------------

    def state(self) -> dict:
        """The line as the page reads it: each job with the pictures it has made so far
        (``pictures``), and the work left on it (``left``, a :class:`LineLeft`)."""
        with self._lock:
            return {
                "paused": self.paused,
                "reason": self.reason,
                "running": self._running_id(),
                "entries": [
                    {**copy.deepcopy(e), "pictures": self.pictures_of(e)} for e in self.entries
                ],
                "left": work_left(self.entries, clock.now()),
            }

    def get(self, entry_id: str) -> dict:
        with self._lock:
            return copy.deepcopy(self._find(entry_id))

    def has(self, entry_id: str) -> bool:
        with self._lock:
            return any(e["id"] == entry_id for e in self.entries)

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
        raise Missing("job.missing", "no job {id}", id=entry_id)

    # ---- asking ------------------------------------------------------------------

    def _new(
        self, kind: str, body: dict[str, object], label: str, entry_id: str | None, filed: Filed
    ) -> dict[str, object]:
        return {
            "id": entry_id or self.ID_PREFIX + uuid.uuid4().hex[:12],
            "kind": kind,
            "body": body,
            "tab": filed["tab"] if "tab" in filed else self.tab_of(),
            **({"again": filed["again"]} if "again" in filed else {}),
            "label": str(label or self.DEFAULT_LABEL)[:MAX_LABEL],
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

    def _check_asked(self, kind: str, body, entry_id) -> None:
        if kind not in self.KINDS:
            raise Invalid(
                "line.kind_unknown", "kind must be one of {allowed}", allowed=", ".join(self.KINDS)
            )
        if not isinstance(body, dict):
            raise Invalid("line.body_not_object", f"a {self.NOUN}'s body must be an object")
        if entry_id is not None and not (isinstance(entry_id, str) and 0 < len(entry_id) <= MAX_ID):
            raise Invalid("line.bad_id", f"a {self.NOUN}'s id must be a short string")

    def submit(
        self,
        kind: str,
        body: dict[str, object],
        label: str = "",
        entry_id: str | None = None,
        filed: Filed | None = None,
    ) -> dict[str, object]:
        """Put a job at the end of the line; answers at once with its entry. ``filed`` files it
        elsewhere than the tab open now (a render asked again: beside the asset it is again of)."""
        if kind in self.CALLED:
            raise Invalid(
                "line.kind_unknown",
                "kind must be one of {allowed}",
                allowed=", ".join(k for k in self.KINDS if k not in self.CALLED),
            )
        return self._put(kind, body, label, entry_id, None, filed or {})

    def call(
        self,
        kind: str,
        body: dict[str, object],
        work: Callable[[str], dict],
        label: str = "",
        entry_id: str | None = None,
    ) -> dict:
        """Put a job of a called kind at the end of the line with its ``work``, run in its turn
        as ``work(entry_id)``; answers at once with its entry. ``body`` says what it is (kept in
        the file, for the jobs bar); what ``work`` answers is kept whole as its ``result``."""
        if kind not in self.CALLED:
            raise Invalid(
                "line.kind_unknown", "kind must be one of {allowed}", allowed=", ".join(self.CALLED)
            )
        return self._put(kind, body, label, entry_id, work, {})

    def _put(
        self,
        kind: str,
        body: dict,
        label: str,
        entry_id: str | None,
        work: Callable[[str], dict] | None,
        filed: Filed,
    ) -> dict:
        self._check_asked(kind, body, entry_id)
        with self._lock:
            if self._runner is not None and work is None:
                # Refused now rather than when its turn comes.
                with self.scope(filed["tab"] if "tab" in filed else self.tab_of()):
                    self._runner.validate(kind, body)
            if sum(e["state"] == "waiting" for e in self.entries) >= MAX_WAITING:
                raise Invalid(
                    "line.full", f"at most {{max}} {self.NOUN}s can wait", max=MAX_WAITING
                )
            if entry_id is not None:
                same = next((e for e in self.entries if e["id"] == entry_id), None)
                if same is not None and same["state"] not in ENDED:
                    # Asked again under the same id (a page retrying its request): the same job.
                    return copy.deepcopy(same)
                self._forget_id(entry_id)
            entry = self._new(kind, body, label, entry_id, filed)
            self.entries.append(entry)
            if work is not None:
                self._calls[str(entry["id"])] = work
            self._save()
            self._changed.notify_all()
            return copy.deepcopy(entry)

    def _forget_id(self, entry_id: str) -> None:
        """An id used again after its job ended is a new job."""
        self.entries = [e for e in self.entries if e["id"] != entry_id]
        self._answers.pop(entry_id, None)
        self._errors.pop(entry_id, None)
        self._calls.pop(entry_id, None)
        if self._board is not None:
            self._board.unmark_stopped(entry_id)

    def wait(
        self, entry_id: str, gave_up: Callable[[], bool] | None = None, *, stops: bool = False
    ) -> dict:
        """Block until the job ends and return its answer, or raise what it raised.

        ``gave_up`` is asked while it waits; a True takes a job that has not started off the
        line (its caller stopped while it was waiting) and answers as stopped. With ``stops``
        a running job is stopped too, at once (a recipe run stopped stops the render it waits
        on). A job a restart interrupted is waited for: it goes on when the line is resumed.
        """
        with self._lock:
            entry = None
            stopping = False
            while True:
                entry = next((e for e in self.entries if e["id"] == entry_id), None)
                # Gone means taken off the line before its turn.
                if entry is None or entry["state"] in (*ENDED, "parked"):
                    break
                held = entry["state"] in ("waiting", "interrupted")
                if (held or (stops and not stopping)) and gave_up is not None and gave_up():
                    if held:
                        self._end(entry, "stopped")
                        self._save()
                        break
                    stopping = True
                    if self._board is not None:
                        self._stop_running(self._board, entry_id, True)
                self._changed.wait(WAIT_S)
            if entry_id in self._errors:
                raise self._errors.pop(entry_id)
            answer = self._answers.pop(entry_id, None)
            if answer is not None:
                return answer
            return self.stopped_answer(entry)

    # ---- controlling -----------------------------------------------------------------

    def pause(self) -> dict:
        """Hold the line; the running job holds at its next safe point."""
        with self._lock:
            self.paused, self.reason = True, "asked"
            running = self._running_id()
            if running is not None and self._board is not None:
                self._board.pause_when_opened(running)
            self._changed.notify_all()
            return self.state()

    def resume(self) -> dict:
        """Let the line go on. An interrupted job goes first, with only what it had left."""
        with self._lock:
            for e in self.entries:
                if e["state"] == "interrupted":
                    self._requeue(e)
            # Interrupted jobs were the oldest work; they lead the line again (a stable sort,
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
        """Stop the running job (at once, or at its next safe point) and, with ``clear``, every
        job waiting. A line emptied this way is no longer paused, so the next job runs."""
        with self._lock:
            if clear:
                for e in self.entries:
                    if e["state"] in HELD:
                        self._end(e, "stopped")
                self.paused, self.reason = False, None
            running = self._running_id()
            if running is not None and self._board is not None:
                called = self._find(running)["kind"] in self.CALLED
                self._stop_running(self._board, running, now or called)
            self._save()
            self._changed.notify_all()
            return self.state()

    @staticmethod
    def _stop_running(board, entry_id: str, now: bool) -> None:
        (board.abort if now else board.cancel)(entry_id)
        # A paused job is holding; it has to be let go to see the stop.
        board.resume(entry_id)

    def stop_entry(self, entry_id: str, *, now: bool = True) -> dict:
        """Stop one job: off the line if it is waiting, stopped if it is running."""
        with self._lock:
            entry = self._find(entry_id)
            if entry["state"] in HELD:
                self._end(entry, "stopped")
                self._release_own_hold()
            elif entry["state"] == "running" and self._board is not None:
                # A called job has no safe point to stop at: it stops at once.
                self._stop_running(self._board, entry_id, now or entry["kind"] in self.CALLED)
            self._save()
            self._changed.notify_all()
            return copy.deepcopy(entry)

    def go_on(self, entry_id: str, given: dict | None = None) -> dict:
        """A parked job back at the head of the line, with what the person gave it
        (``body["given"]``) and what it had done (see :meth:`resume_as`)."""
        with self._lock:
            entry = self._find(entry_id)
            if entry["state"] != "parked":
                raise Conflict("line.not_parked", f"that {self.NOUN} is not waiting for you")
            entry["body"] = {**entry["body"], "given": given or {}}
            entry.pop("parked", None)
            self._requeue(entry)
            self.entries.remove(entry)
            self.entries.insert(0, entry)
            self._save()
            self._changed.notify_all()
            return copy.deepcopy(entry)

    def remove(self, entry_id: str) -> None:
        """Take a waiting job off the line, or forget an ended one; a running one is refused."""
        with self._lock:
            entry = self._find(entry_id)
            if entry["state"] == "running":
                raise Conflict("line.running", f"that {self.NOUN} is running; stop it first")
            if entry["state"] in ("waiting", "interrupted") and self._board is not None:
                self._board.mark_stopped(entry_id)
            self.entries = [e for e in self.entries if e["id"] != entry_id]
            self._calls.pop(entry_id, None)
            self._release_own_hold()
            self._save()
            self._changed.notify_all()

    def _release_own_hold(self) -> None:
        """A hold the line put on itself (a restart, a failure) with nothing left to hold is
        over: the job taken off or stopped was the last it held, so the next one asked runs."""
        if self.reason not in (None, "asked") and not any(
            e["state"] in ("waiting", "interrupted") for e in self.entries
        ):
            self.paused, self.reason = False, None

    def running_entry(self, entry_id: str) -> dict:
        """The entry, refused unless it is the one running (controls that act on it)."""
        with self._lock:
            entry = self._find(entry_id)
            if entry["state"] != "running":
                raise Conflict("line.not_running", f"that {self.NOUN} is not running")
            return copy.deepcopy(entry)

    # ---- the worker -------------------------------------------------------------

    def _next(self) -> dict | None:
        return next((e for e in self.entries if e["state"] == "waiting"), None)

    def _take_next(self) -> dict | None:
        """The next job, marked running; None when the line is closing."""
        with self._lock:
            while True:
                while not self._closing and (self.paused or self._next() is None):
                    self._changed.wait()
                if self._closing:
                    return None
                entry = self._next()
                if entry is None:
                    continue
                if self._board is None or not self._board.was_cancelled(entry["id"]):
                    break
                # Its caller stopped it while it waited.
                self._end(entry, "stopped")
                self._save_quietly()
            entry.update(state="running", started_at=clock.now())
            self._save_quietly()
            self._changed.notify_all()
            return copy.deepcopy(entry)

    def _work(self) -> None:
        while (entry := self._take_next()) is not None:
            runner = self._runner
            if runner is None:  # the worker starts only once a runner is bound
                return
            try:
                self._run_one(runner, entry)
            except Exception as e:  # the worker outlives any one job's keeping
                # Keeping its end failed (a full disk, a locked file): the line goes on in
                # memory, and the job ends failed there rather than staying running for good.
                log.exception("the %s line could not keep %s", self.NOUN, entry["id"])
                self._fail_in_memory(entry["id"], e)

    def _run_one(self, runner, entry: dict) -> None:
        entry_id = entry["id"]
        try:
            with self.around(entry):
                if entry["kind"] in self.CALLED:
                    answer = self._called(entry_id)
                else:
                    answer = runner.run(
                        entry_id, entry["kind"], entry["body"], self._keeper(entry_id)
                    )
        except Exception as e:  # noqa: BLE001 -- handed to whoever waits, kept as text
            self._failed(entry_id, e)
            return
        self._finished(entry_id, answer)

    def _called(self, entry_id: str) -> dict:
        with self._lock:
            work = self._calls.pop(entry_id, None)
        if work is None:
            raise Conflict("line.work_gone", "that job has nothing to run any more")
        return work(entry_id)

    def _fail_in_memory(self, entry_id: str, error: Exception) -> None:
        with self._lock:
            try:
                entry = self._find(entry_id)
            except KeyError:
                return
            if entry["state"] == "running":
                self._errors[entry_id] = error
                self._end(entry, "failed", error=str(error))
            self._changed.notify_all()

    def _failed(self, entry_id: str, error: Exception) -> None:
        with self._lock:
            entry = self._find(entry_id)
            kept_for = self.keeps_job(entry, error)
            if self._closing and entry["kind"] not in self.CALLED:
                # What it needed closes with the workbench: cut off, as by a restart.
                entry.update(state="interrupted", error=str(error))
            elif kept_for is not None:
                # Held, not ended: whoever waits for it goes on waiting, as for a restart's.
                entry.update(state="interrupted", error=str(error))
                self.paused, self.reason = True, kept_for
            else:
                self._errors[entry_id] = error
                self._end(entry, "failed", error=str(error))
                failure = self.failure_of(error)
                if failure is not None:
                    entry["failure"] = dict(failure)
                reason = self.holds_line(error)
                if reason is not None and self._next() is not None:
                    self.paused, self.reason = True, reason
            self._save_quietly()
            self._changed.notify_all()

    def _finished(self, entry_id: str, answer: dict) -> None:
        with self._lock:
            if isinstance(answer.get("parked"), dict):
                self._park(self._find(entry_id), answer["parked"])
                self._save_quietly()
                self._changed.notify_all()
                return
            self._answers[entry_id] = answer
            stopped = bool(answer.get("stopped"))
            entry = self._find(entry_id)
            # A called job's answer is what its caller reads, so it is kept whole.
            kept = answer if entry["kind"] in self.CALLED else self.summary(answer)
            self._end(entry, "stopped" if stopped else "done", result=kept)
            if stopped:
                self._release_if_idle()
            self._save_quietly()
            self._changed.notify_all()

    def _release_if_idle(self) -> None:
        """A stopped job with nothing behind it leaves nothing to hold: a pause asked for it
        would otherwise keep the next job waiting with no control on the page to free it."""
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
                    # A copy: the job goes on changing its own while the line is read.
                    entry["plan"] = copy.deepcopy(plan)
                if items is not None:
                    # A prompt id is kept as soon as ComfyUI gives it: what a resume waits on.
                    shape = [tuple(i.get(key) for key in MADE_KEYS) for i in items]
                    if shape == last[0] and plan is None:
                        return  # a step inside an item: nothing a resume needs
                    last[0] = shape
                    keys = (*self.item_keys(entry["kind"]), "status", "image_id")
                    entry["items"] = [{k: i.get(k) for k in keys} for i in items]
                self._save_quietly()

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
        self._calls.pop(entry["id"], None)  # a called job ended unrun runs no more
        if state == "stopped" and entry.get("started_at") is None and self._board is not None:
            # Never started: tell anyone asking the board about it that it was stopped.
            self._board.mark_stopped(entry["id"])

    def _park(self, entry: dict, why: dict) -> None:
        entry.update(state="parked", parked=why, started_at=None)

    def _requeue(self, entry: dict) -> None:
        result = self.resume_as(entry)
        if result is not None:
            self._end(entry, "done", result=result)
            return
        # What cut it off (see :meth:`keeps_job`) is over once it is back in line.
        entry.update(state="waiting", started_at=None, resumed=True, error=None)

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

    def _save_quietly(self) -> None:
        """Keep the line where the worker changes it: a file that cannot be written is logged,
        and the line goes on in memory (the next save that works writes it all)."""
        try:
            self._save()
        except OSError:
            log.exception("the %s line could not be written to %s", self.NOUN, self.path)
