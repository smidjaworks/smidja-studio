"""`GET /state.json`: the whole workbench as the page sees it."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from ...chain import Workbench
from ..deps import get_workbench

router = APIRouter()


@router.get("/state.json")
def state(workbench: Workbench = Depends(get_workbench)) -> dict:
    return workbench.state()
