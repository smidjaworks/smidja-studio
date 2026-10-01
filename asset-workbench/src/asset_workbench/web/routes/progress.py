"""`GET /progress/{id}`: how far a watched request has got."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from ...services.progress import ProgressBoard
from ..deps import get_progress_board

router = APIRouter()


@router.get("/progress/{id}")
def progress(id: str, board: ProgressBoard = Depends(get_progress_board)) -> dict:
    return board.get(id)
