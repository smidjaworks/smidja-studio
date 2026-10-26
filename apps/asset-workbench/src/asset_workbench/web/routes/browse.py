"""The folder/preset picker: list a directory's subfolders (and workflows)."""

from __future__ import annotations

from fastapi import APIRouter, Query
from sprite_workbench import VIDEO_SUFFIXES
from sprite_workbench.web.errors import Invalid

from ...services import fsbrowse

router = APIRouter()

# What each pick mode also surfaces alongside directories.
_FILES = {
    "folder": (),
    "workflow": (".json",),
    "video": tuple(sorted(VIDEO_SUFFIXES)),
}


@router.get("/browse")
def browse(
    path: str | None = Query(default=None),
    pick: str = Query(default="folder"),
) -> dict:
    if pick not in _FILES:
        raise Invalid("browse.pick_unknown", "pick must be 'folder', 'workflow' or 'video'")
    return fsbrowse.browse(path, files=_FILES[pick])
