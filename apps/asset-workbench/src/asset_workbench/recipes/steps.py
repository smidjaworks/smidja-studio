"""The steps a recipe is made of, registered by the areas that do them.

A step takes inputs (its ``args``, some of them an earlier step's answer: ``{"from": "s3"}``)
and gives one answer of the kind it names (``gives``: prompts, renders, notes, …), so a plan
can be checked before it runs. A step that needs the person (a review, a pick) answers
:class:`Wait` and the run parks until they say go on; run again then, it finds what they gave
in ``ctx.given``.

Base holds the registry and imports no area; each area registers its steps when its module is
imported (the app imports them where it wires the recipes line).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field


class Stopped(Exception):
    """The run was stopped while a step was working."""


@dataclass(frozen=True)
class Wait:
    """A step's answer when it needs the person: what for, said to the page."""

    why: str
    detail: dict = field(default_factory=dict)


@dataclass
class StepContext:
    """What a step is given beside its args: the run, the studio and app it runs for, what
    the person gave a parked step, and how to know the run was stopped."""

    run_id: str
    studio: object
    app: object
    given: dict | None = None
    stopped: Callable[[], bool] = lambda: False
    # The run's board job; a step's own work (a render, a describe) opens a job of its own,
    # under :meth:`job_for`'s id, which the page follows from the run.
    job_id: str = ""
    # What owns the run, when something does (a refine loop's store), for its steps.
    owner: object = None
    # Inside a loop: this round (from 1) and the most there can be; 0 outside one.
    round: int = 0
    rounds: int = 0
    _made: int = 0

    def job_for(self, what: str) -> str:
        """A new board job id for a step's work, unique within the run."""
        self._made += 1
        return f"{self.run_id}-{what}-{self._made}"[:80]

    def check(self) -> None:
        """Raise :class:`Stopped` when the run was asked to stop (a step calls it between parts)."""
        if self.stopped():
            raise Stopped()


Run = Callable[[StepContext, dict], "dict | Wait"]


@dataclass(frozen=True)
class Step:
    id: str
    gives: str
    run: Run
    # The kinds an input taken from an earlier step may be, by arg; an arg not named takes any.
    takes: dict[str, tuple[str, ...]] = field(default_factory=dict)
    # Whether the step stops for the person (drawn as a stop; it answers Wait).
    stops: bool = False


STEPS: dict[str, Step] = {}


def step(
    id: str, *, gives: str, takes: dict[str, tuple[str, ...]] | None = None, stops: bool = False
) -> Callable[[Run], Run]:
    """Register the decorated ``(ctx, args) -> answer | Wait`` as the step ``id``."""

    def register(run: Run) -> Run:
        STEPS[id] = Step(id, gives, run, dict(takes or {}), stops)
        return run

    return register


def step_of(id: str) -> Step | None:
    return STEPS.get(id)
