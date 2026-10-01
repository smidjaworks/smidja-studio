"""The folder/preset picker: list a directory's subfolders (and workflows)."""

from __future__ import annotations

from fastapi import APIRouter, Query

from ...services import fsbrowse

router = APIRouter()

# What each pick mode also surfaces alongside directories.
_FILES = {"folder": (), "workflow": (".json",)}


@router.get("/browse")
def browse(
    path: str | None = Query(default=None),
    pick: str = Query(default="folder"),
) -> dict:
    if pick not in _FILES:
        raise ValueError("pick must be 'folder' or 'workflow'")
    return fsbrowse.browse(path, files=_FILES[pick])
