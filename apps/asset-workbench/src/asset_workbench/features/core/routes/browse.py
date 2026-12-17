"""The folder/preset picker: list a directory's subfolders (and workflows)."""

from __future__ import annotations

from fastapi import APIRouter, Query

from sprite_workbench import VIDEO_SUFFIXES
from sprite_workbench.web.errors import Invalid

from .. import fsbrowse

router = APIRouter()

# What each pick mode also surfaces alongside directories.
FILES_BY_PICK = {
    "folder": (),
    "workflow": (".json",),
    "video": tuple(sorted(VIDEO_SUFFIXES)),
    # an image editor's program, for settings › programs (editors take an .exe on Windows)
    "program": (".exe",),
}


@router.get("/browse")
def browse(
    path: str | None = Query(default=None),
    pick: str = Query(default="folder"),
) -> dict:
    if pick not in FILES_BY_PICK:
        raise Invalid(
            "browse.pick_unknown", "pick must be 'folder', 'workflow', 'video' or 'program'"
        )
    return fsbrowse.browse(path, files=FILES_BY_PICK[pick])
