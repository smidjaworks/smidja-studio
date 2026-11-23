"""A set's versions: listing them, what each takes on disk, making one the current again,
forgetting some."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from ...chain import Workbench
from ..deps import get_workbench

router = APIRouter()


class ForgetBody(BaseModel):
    numbers: list[int] = Field(min_length=1)


@router.get("/versions.json", response_model=None)
def versions(workbench: Workbench = Depends(get_workbench)) -> dict[str, object]:
    """Every version of the open set, newest first, with which is the current one and which
    edit works on."""
    return dict(workbench.versions.as_dict())


@router.get("/versions/space.json", response_model=None)
def version_space(workbench: Workbench = Depends(get_workbench)) -> dict[str, object]:
    """Every version of the open set, newest first, with what it takes on disk and why it stays
    when it does (the first, the current, edit's, the current pick's, or what the host says
    holds it)."""
    return dict(workbench.version_space())


@router.post("/versions/{n}/current", response_model=None)
def make_current(n: int, workbench: Workbench = Depends(get_workbench)) -> dict[str, object]:
    """Version ``n`` made the current: a switch, no version made, the ones after it kept."""
    return dict(workbench.make_current(n))


@router.post("/versions/forget", response_model=None)
def forget_some(
    body: ForgetBody, workbench: Workbench = Depends(get_workbench)
) -> dict[str, object]:
    """These versions and their frames gone, all or none; refused for one that stays."""
    workbench.forget_versions(body.numbers)
    return dict(workbench.versions.as_dict())


@router.delete("/versions/{n}", response_model=None)
def forget(n: int, workbench: Workbench = Depends(get_workbench)) -> dict[str, object]:
    """Version ``n`` and its frames gone; not the first, the current, the one edit works on,
    the one the current pick was made from, nor one the host says holds it."""
    workbench.forget_version(n)
    return dict(workbench.versions.as_dict())
