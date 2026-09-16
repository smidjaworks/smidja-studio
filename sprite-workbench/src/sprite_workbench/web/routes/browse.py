"""`GET /browse`: the folder picker's directory listings."""

from __future__ import annotations

from fastapi import APIRouter, Query

from ...services import fsbrowse

router = APIRouter()


@router.get("/browse")
def browse(path: str | None = Query(default=None)) -> dict:
    # An empty `?path=` is no path at all, same as the old query parsing.
    return fsbrowse.browse(path or None)
