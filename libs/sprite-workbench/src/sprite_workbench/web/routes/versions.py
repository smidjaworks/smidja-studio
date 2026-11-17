"""A set's versions: listing them, making one the current again, forgetting one."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from ...chain import Workbench
from ..deps import get_workbench
from ..errors import Invalid

router = APIRouter()


@router.get("/versions.json")
def versions(workbench: Workbench = Depends(get_workbench)) -> dict:
    """Every version of the open set, newest first, with which is the current one and which
    edit works on."""
    return dict(workbench.versions.as_dict())


@router.post("/versions/{n}/current")
def make_current(n: int, workbench: Workbench = Depends(get_workbench)) -> dict:
    """Version ``n`` made the current again: the next version, the ones after it kept."""
    return dict(workbench.make_current(n))


@router.delete("/versions/{n}")
def forget(n: int, workbench: Workbench = Depends(get_workbench)) -> dict:
    """Version ``n`` and its frames gone; not the first, the current, the one edit works on or
    the one the current pick was made from."""
    workbench.versions.known(n)
    try:
        workbench.forget_version(n)
    except ValueError:
        raise Invalid(
            "versions.keep_this_one",
            "v{version} is the first, the current, edit's or what the current pick was made from; "
            "it stays",
            version=n,
        ) from None
    return dict(workbench.versions.as_dict())
