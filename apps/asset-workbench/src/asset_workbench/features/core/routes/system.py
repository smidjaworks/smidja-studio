"""`GET /system.json`: what the page has to know of the system the server runs on. It reads it once
as it starts (`lib/system.ts`), and asks nothing else about systems: the server's files and
programs are what its paths and its program picker are about, wherever the browser is."""

from __future__ import annotations

from typing import TypedDict

from fastapi import APIRouter

from workbench_fs import current as files

from ....platforms import current

router = APIRouter()


class System(TypedDict):
    """``folds_case``: two paths that differ only in case are one file. ``program_endings``: what
    a program's file name ends in, without the dot; none where it may be anything."""

    folds_case: bool
    program_endings: list[str]


@router.get("/system.json", response_model=None)
def system() -> System:
    return {
        "folds_case": files().folds_case,
        "program_endings": list(current().programs.endings),
    }
