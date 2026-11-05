"""`GET /progress/{id}`: how far a watched request has got."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from ....services.progress import ProgressBoard
from ....web.deps import get_progress_board

router = APIRouter()


@router.get("/progress/{id}")
def progress(id: str, board: ProgressBoard = Depends(get_progress_board)) -> dict:
    return board.get(id)


@router.post("/progress/{id}/cancel")
def cancel(id: str, board: ProgressBoard = Depends(get_progress_board)) -> dict:
    """Ask a running job to stop at its next chance. It keeps what it has made."""
    return {"cancelled": board.cancel(id)}
