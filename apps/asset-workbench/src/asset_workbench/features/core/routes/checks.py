"""Whether each connection still answers: the checks, asked on their own intervals.

``GET /checks`` answers every check there is now (ComfyUI, the LLM, the web search while its
feature is on) with its interval and its last answers; ``POST /checks/run`` asks one now and
answers when it has; ``PUT /checks/{id}`` sets how often one is asked, kept in the settings'
``check_every`` (only what differs from its default). The checks themselves, and the scheduler
that runs them, are ``checks/`` (docs/spec/checks.md); settings › connections draws them.
"""

from __future__ import annotations

from typing import TypedDict

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict

from sprite_workbench.web.errors import Invalid, Missing

from ....checks import INTERVALS, AnswerDict, Check, Scheduler, UnknownCheck
from ....checks.kinds import EVERY
from ....services.settings_service import SettingsService
from ....web.deps import get_checks, get_settings

router = APIRouter()


class CheckState(TypedDict):
    id: str
    kind: str
    label: str
    what: str
    paid: bool
    every: int
    default_every: int
    running: bool
    last: AnswerDict | None
    history: list[AnswerDict]


class ChecksAnswer(TypedDict):
    intervals: list[int]
    checks: list[CheckState]


class RunBody(BaseModel):
    """The check to ask now, by its id."""

    model_config = ConfigDict(extra="forbid")

    id: str


class EveryBody(BaseModel):
    """How often the check is asked, in minutes: one of ``INTERVALS``, 0 only when asked."""

    model_config = ConfigDict(extra="forbid")

    every: int


def _state(checks: Scheduler, check: Check) -> CheckState:
    last = checks.last(check.id)
    return {
        "id": check.id,
        "kind": check.kind,
        "label": check.label,
        "what": check.what,
        "paid": check.paid,
        "every": checks.every(check),
        "default_every": check.every,
        "running": checks.is_running(check.id),
        "last": last.as_dict() if last else None,
        "history": [answer.as_dict() for answer in checks.answers(check.id)],
    }


def _check(checks: Scheduler, check_id: str) -> Check:
    try:
        return checks.registry.get(check_id)
    except UnknownCheck:
        raise Missing("check.unknown", "there is no check {id}", id=check_id) from None


@router.get("/checks", response_model=None)
def read(checks: Scheduler = Depends(get_checks)) -> ChecksAnswer:
    return {
        "intervals": list(INTERVALS),
        "checks": [_state(checks, check) for check in checks.registry.checks()],
    }


@router.post("/checks/run", response_model=None)
async def run(body: RunBody, checks: Scheduler = Depends(get_checks)) -> CheckState:
    """Ask one check now; answers once it has its answer (or one under way ends)."""
    check = _check(checks, body.id)
    await checks.run_now(check.id)
    return _state(checks, check)


@router.put("/checks/{check_id}", response_model=None)
def set_every(
    check_id: str,
    body: EveryBody,
    checks: Scheduler = Depends(get_checks),
    settings: SettingsService = Depends(get_settings),
) -> CheckState:
    """Ask a check every ``body.every`` minutes from now on; its default is not written down."""
    check = _check(checks, check_id)
    if body.every not in INTERVALS:
        raise Invalid(
            "check.every_unknown",
            "every must be one of {allowed} minutes",
            allowed=", ".join(str(minutes) for minutes in INTERVALS),
        )

    def kept_with(kept: object) -> dict[str, object]:
        chosen = {k: v for k, v in kept.items() if k != check.id} if isinstance(kept, dict) else {}
        return chosen if body.every == check.every else {**chosen, check.id: body.every}

    settings.put(EVERY, kept_with)
    return _state(checks, check)
