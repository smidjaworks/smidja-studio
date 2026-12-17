"""Checks that a service still answers, each asked again on its own interval in the background.

Generic, and stdlib only: it knows no service, no setting and no route. A **check** is an id, a
kind (``llm``, ``comfy``, ``websearch``, ...), a label and a ``run`` that asks its service once
and says what came back (an :class:`Outcome`). Checks come from **providers** registered on a
:class:`CheckRegistry`: a provider is called each time the checks are listed and answers the
checks there are now (an LLM check names the provider the settings point at today; a check of
a feature that is off is not answered at all). A new kind of service is one provider added,
never an edit here.

The :class:`Scheduler` runs on the server's event loop: every ``tick_s`` it starts each check
whose interval (``every``, minutes, 0 = only when asked) has come round since it last ran, one
run at a time per check, each in a thread of its own pool with a timeout, so a service that
hangs never holds a request or another check. It keeps each check's last answers in memory
(:data:`HISTORY` of them). Every check that has what it needs (``is_set_up``) is asked once as
the server starts, whatever its interval, so what does not answer is known before it is needed.
``run_now`` asks one at once (or waits for the run under way).

docs/spec/checks.md says what the workbench does with it.
"""

from __future__ import annotations

import asyncio
import logging
import time
from collections import deque
from collections.abc import Callable, Iterable, Mapping
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import TypedDict

log = logging.getLogger(__name__)

# The intervals a check may be asked at, in minutes; 0 is only at the start and when asked.
INTERVALS = (0, 1, 5, 15, 60)
# How many answers each check keeps, newest last.
HISTORY = 10
# How often the scheduler looks for a check whose time has come.
TICK_S = 5.0
# How long one run may take before it is called no answer.
TIMEOUT_S = 30.0


@dataclass(frozen=True)
class Outcome:
    """What one run of a check found: whether the service answered, a line on what it said or
    why not (English, for a log or an agent), and, on a failure, the error body a page
    translates (``{code, message, params, errors}``) when the provider has one."""

    ok: bool
    message: str = ""
    error: Mapping[str, object] | None = None


class AnswerDict(TypedDict):
    ok: bool
    message: str
    error: Mapping[str, object] | None
    latency_ms: int
    at: str


@dataclass(frozen=True)
class Answer:
    """One run as it is kept: its outcome, how long it took and when it ended (UTC, ISO)."""

    ok: bool
    message: str
    error: Mapping[str, object] | None
    latency_ms: int
    at: str

    def as_dict(self) -> AnswerDict:
        return {
            "ok": self.ok,
            "message": self.message,
            "error": self.error,
            "latency_ms": self.latency_ms,
            "at": self.at,
        }


@dataclass(frozen=True)
class Check:
    """One thing to ask. ``every`` is its default interval in minutes (0: only at
    the start and when asked); ``what`` says in a few words what it asks; ``paid`` that a run may
    cost money (a hosted model's tokens), which is why such a check has no interval until given
    one; ``is_set_up`` whether there is anything to ask yet (a key, a model): while there is not,
    the start leaves it alone. It is called off the event loop, so it may read the keyring."""

    id: str
    kind: str
    label: str
    run: Callable[[], Outcome]
    every: int = 0
    what: str = ""
    paid: bool = False
    timeout_s: float = TIMEOUT_S
    is_set_up: Callable[[], bool] = lambda: True


Provider = Callable[[], Iterable[Check]]


class UnknownCheck(LookupError):
    """No provider answers a check of this id now."""

    def __init__(self, check_id: str) -> None:
        super().__init__(check_id)
        self.check_id = check_id


@dataclass
class CheckRegistry:
    """The providers of checks; :meth:`checks` asks each of them, in the order they were added."""

    providers: list[Provider] = field(default_factory=list)

    def add(self, provider: Provider) -> Provider:
        """Register ``provider`` (usable as a decorator)."""
        self.providers.append(provider)
        return provider

    def checks(self) -> list[Check]:
        """Every check there is now; a provider that fails is left out and logged, the rest stand."""
        found: list[Check] = []
        seen: set[str] = set()
        for provider in self.providers:
            try:
                answered = list(provider())
            except Exception:
                log.exception("a check provider failed: %r", provider)
                continue
            for check in answered:
                if check.id in seen:
                    log.warning("two checks answer the id %s; the first stands", check.id)
                    continue
                seen.add(check.id)
                found.append(check)
        return found

    def get(self, check_id: str) -> Check:
        for check in self.checks():
            if check.id == check_id:
                return check
        raise UnknownCheck(check_id)


def _utc_now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


class Scheduler:
    """Runs a registry's checks at their intervals and keeps what they answered.

    ``every(check)`` answers the interval in force for a check (the person's choice, else its
    default); ``on_answer(check, answer)`` hears each answer as it is kept. ``clock`` is a
    monotonic clock in seconds and ``now`` the wall time an answer is stamped with, both for
    the tests. ``asks_at_start`` off leaves each check's first run one interval in.
    """

    def __init__(
        self,
        registry: CheckRegistry,
        every: Callable[[Check], int] | None = None,
        *,
        tick_s: float = TICK_S,
        history: int = HISTORY,
        clock: Callable[[], float] = time.monotonic,
        now: Callable[[], str] = _utc_now,
        on_answer: Callable[[Check, Answer], None] | None = None,
        workers: int = 4,
        asks_at_start: bool = True,
    ) -> None:
        self.registry = registry
        self._every = every or (lambda check: check.every)
        self._tick_s = tick_s
        self._history = history
        self._clock = clock
        self._now = now
        self._on_answer = on_answer
        self._asks_at_start = asks_at_start
        self._pool = ThreadPoolExecutor(max_workers=workers, thread_name_prefix="check")
        self._answers: dict[str, deque[Answer]] = {}
        # When each check was last started, by the clock; a check never started (not
        # set up at the start) counts from the scheduler's start.
        self._started_at: dict[str, float] = {}
        self._born = clock()
        self._running: dict[str, asyncio.Task[Answer]] = {}
        # A run that timed out but whose thread has not ended yet: not started again meanwhile.
        self._stuck: set[str] = set()
        self._task: asyncio.Task[None] | None = None

    # -- what is known -------------------------------------------------------------------

    def every(self, check: Check) -> int:
        return self._every(check)

    def answers(self, check_id: str) -> list[Answer]:
        """A check's kept answers, oldest first."""
        return list(self._answers.get(check_id, ()))

    def last(self, check_id: str) -> Answer | None:
        kept = self._answers.get(check_id)
        return kept[-1] if kept else None

    def forget(self, check_id: str) -> None:
        """Drop a check's answers: what it asks changed (another saved host or connection put
        in use), and what the last one said is not this one's."""
        self._answers.pop(check_id, None)

    def is_running(self, check_id: str) -> bool:
        return check_id in self._running or check_id in self._stuck

    # -- running -------------------------------------------------------------------------

    def start(self) -> None:
        """Start looking for checks whose time has come, on the running event loop."""
        if self._task is None or self._task.done():
            self._born = self._clock()
            self._task = asyncio.get_running_loop().create_task(self._loop(), name="checks")

    async def stop(self) -> None:
        """Stop looking, and give up the runs under way (their threads end on their own)."""
        task, self._task = self._task, None
        for running in list(self._running.values()):
            running.cancel()
        if task is not None:
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
        self._pool.shutdown(wait=False, cancel_futures=True)

    async def __aenter__(self) -> Scheduler:
        self.start()
        return self

    async def __aexit__(self, *_: object) -> None:
        await self.stop()

    async def _loop(self) -> None:
        if self._asks_at_start:
            await self.ask_at_start()
        while True:
            await self.tick()
            await asyncio.sleep(self._tick_s)

    async def ask_at_start(self) -> list[str]:
        """Start every check that has what it needs, whatever its interval; answers the ids
        started. One already asked since (``run_now``) is not asked twice."""
        loop = asyncio.get_running_loop()
        checks = self.registry.checks()
        ready = await asyncio.gather(
            *(loop.run_in_executor(self._pool, _is_set_up, check) for check in checks)
        )
        started = []
        for check, is_ready in zip(checks, ready, strict=True):
            if is_ready and check.id not in self._started_at:
                self._start(check)
                started.append(check.id)
        return started

    async def tick(self) -> list[str]:
        """Start every check whose interval has come round; answers the ids started."""
        started = []
        for check in self.registry.checks():
            minutes = self.every(check)
            if minutes <= 0 or self.is_running(check.id):
                continue
            since = self._started_at.get(check.id, self._born)
            if self._clock() - since >= minutes * 60:
                self._start(check)
                started.append(check.id)
        return started

    async def run_now(self, check_id: str) -> Answer:
        """Ask one check at once and answer what it said; a run under way is waited for
        instead of starting another. Raises :class:`UnknownCheck`."""
        running = self._running.get(check_id)
        if running is not None:
            return await asyncio.shield(running)
        check = self.registry.get(check_id)
        last = self.last(check_id)
        if check_id in self._stuck and last is not None:
            return last  # its last run has still not ended: still no answer

        return await asyncio.shield(self._start(check))

    def _start(self, check: Check) -> asyncio.Task[Answer]:
        self._started_at[check.id] = self._clock()
        task = asyncio.get_running_loop().create_task(self._run(check), name=f"check {check.id}")
        self._running[check.id] = task
        task.add_done_callback(lambda _: self._running.pop(check.id, None))
        return task

    async def _run(self, check: Check) -> Answer:
        loop = asyncio.get_running_loop()
        started = time.perf_counter()
        future = loop.run_in_executor(self._pool, _guarded, check.run)
        try:
            outcome = await asyncio.wait_for(asyncio.shield(future), check.timeout_s)
        except TimeoutError:
            self._stuck.add(check.id)
            future.add_done_callback(lambda _: self._stuck.discard(check.id))
            outcome = Outcome(False, f"no answer within {check.timeout_s:g} s")
        answer = Answer(
            ok=outcome.ok,
            message=outcome.message,
            error=outcome.error,
            latency_ms=round((time.perf_counter() - started) * 1000),
            at=self._now(),
        )
        self._keep(check, answer)
        return answer

    def _keep(self, check: Check, answer: Answer) -> None:
        self._answers.setdefault(check.id, deque(maxlen=self._history)).append(answer)
        if self._on_answer is not None:
            try:
                self._on_answer(check, answer)
            except Exception:
                log.exception("a listener of check %s failed", check.id)


def _is_set_up(check: Check) -> bool:
    """Whether ``check`` has what it needs; one that cannot tell is left for its interval."""
    try:
        return check.is_set_up()
    except Exception:
        log.exception("whether check %s is set up could not be read", check.id)
        return False


def _guarded(run: Callable[[], Outcome]) -> Outcome:
    """A check's run whose exception is its answer, not the scheduler's failure."""
    try:
        outcome = run()
    except Exception as exc:  # noqa: BLE001 -- whatever the service raised is why it did not answer
        return Outcome(False, str(exc) or type(exc).__name__)
    return outcome if isinstance(outcome, Outcome) else Outcome(False, "the check answered nothing")
