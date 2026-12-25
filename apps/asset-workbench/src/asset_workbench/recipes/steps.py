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

import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from sprite_workbench.services.saves import SaveFlow

    from ..services.comfy_service import ComfyService
    from ..services.describe_service import DescribeService
    from ..services.gallery_service import GalleryService
    from ..services.llm_service import LlmService
    from ..services.progress import ProgressBoard
    from ..services.settings_service import SettingsService
    from ..studio import Studio


# How often a run held by its line's pause looks whether it may go on.
HOLD_S = 0.2


class Stopped(Exception):
    """The run was stopped while a step was working."""


@dataclass(frozen=True)
class Wait:
    """A step's answer when it needs the person: what for, said to the page in English (``why``)
    and as a code the page words by itself (``code``, ``recipe.wait.*``; its params are in
    ``detail``)."""

    why: str
    detail: dict = field(default_factory=dict)
    code: str = ""


class AppServices(Protocol):
    """The app's services a step reaches (the app's state has them by these names)."""

    comfy: ComfyService
    llm: LlmService
    describe: DescribeService
    gallery: GalleryService
    settings: SettingsService
    progress: ProgressBoard
    build_flow: SaveFlow


@dataclass
class StepContext:
    """What a step is given beside its args: the run, the studio and app it runs for, what
    the person gave a parked step, and how to know the run was stopped."""

    run_id: str
    studio: Studio
    app: AppServices
    # What the run is called (a tab made for it is named so).
    name: str = ""
    given: dict | None = None
    stopped: Callable[[], bool] = lambda: False
    # Whether the run is held (its line was paused): it waits at its next safe point.
    held: Callable[[], bool] = lambda: False
    # The run's board job; a step's own work (a render, a describe) opens a job of its own,
    # under :meth:`job_for`'s id, which the page follows from the run.
    job_id: str = ""
    # What owns the run, when something does (a refine loop's store), for its steps.
    owner: object = None
    # Inside a loop: this round (from 1) and the most there can be; 0 outside one.
    round: int = 0
    rounds: int = 0
    # The id of the step running, in the plan.
    step: str = ""
    _made: int = 0

    def at_step(self, step_id: str) -> None:
        """The walk is at this step now: its jobs are numbered from 1 again."""
        self.step, self._made = step_id, 0

    def job_for(self, what: str) -> str:
        """A board job id for a step's work: the run's, the step's and the round's, numbered
        within the step. A walk resumed or gone on asks the same work under the same id (a
        render already made is found again), and another round under another."""
        self._made += 1
        where = f"{self.step}-r{self.round}" if self.round else self.step
        return f"{self.run_id}-{where}-{what}-{self._made}"[:80]

    def check(self) -> None:
        """The run's safe point (the walk calls it before every step, a step between its parts):
        waits here while the line is paused, and raises :class:`Stopped` when the run was asked
        to stop."""
        while self.held() and not self.stopped():
            time.sleep(HOLD_S)
        if self.stopped():
            raise Stopped()


Run = Callable[[StepContext, dict], "dict | Wait"]


def _is_blank(value: object) -> bool:
    return value is None or (isinstance(value, str) and not value.strip())


@dataclass(frozen=True)
class Step:
    id: str
    gives: str
    run: Run
    # The kinds an input taken from an earlier step may be, by arg; an arg not named takes any.
    takes: dict[str, tuple[str, ...]] = field(default_factory=dict)
    # Whether the step stops for the person (drawn as a stop; it answers Wait).
    stops: bool = False
    # What it is called where a person reads it, and its args as a JSON Schema (the page draws
    # a step's form from it; an arg not in it is a link from an earlier step).
    label: str = ""
    schema: dict = field(default_factory=dict)

    def called(self, ctx: StepContext, args: Mapping[str, object]) -> dict[str, object] | Wait:
        """The step run, every arg left out or emptied standing at its schema's default."""
        filled = dict(args)
        for name, field_schema in self.schema.get("properties", {}).items():
            if "default" in field_schema and _is_blank(filled.get(name)):
                filled[name] = field_schema["default"]
        return self.run(ctx, filled)

    def described(self) -> dict:
        """The step as the page and a planner read it."""
        return {
            "id": self.id,
            "label": self.label or self.id,
            "gives": self.gives,
            "takes": {arg: list(kinds) for arg, kinds in self.takes.items()},
            "stops": self.stops,
            "schema": self.schema,
        }


STEPS: dict[str, Step] = {}


def step(
    id: str,
    *,
    gives: str,
    takes: dict[str, tuple[str, ...]] | None = None,
    stops: bool = False,
    label: str = "",
    schema: dict | None = None,
) -> Callable[[Run], Run]:
    """Register the decorated ``(ctx, args) -> answer | Wait`` as the step ``id``."""

    def register(run: Run) -> Run:
        STEPS[id] = Step(id, gives, run, dict(takes or {}), stops, label, dict(schema or {}))
        return run

    return register


# Steps that run only in a run something owns (the refine loop's ``refine.*``: its store
# hands them what they work on). They check in their owner's plans only, and are never listed.
OWNED_PREFIXES = ("refine.",)


def is_owned(step_id: str) -> bool:
    return step_id.startswith(OWNED_PREFIXES)


def listed(hidden_prefix: str = "t.") -> list[dict]:
    """Every step a plan may name, as described, in registration order; a test's steps
    (``t.``) and the owned ones left out."""
    return [
        s.described()
        for s in STEPS.values()
        if not s.id.startswith(hidden_prefix) and not is_owned(s.id)
    ]


def step_of(id: object) -> Step | None:
    """The step registered as ``id``; None for any other id, or one that is not a string."""
    return STEPS.get(id) if isinstance(id, str) else None
