"""The page's remembered choices: the shared ones and the open project's.

The page reads a project's value before the shared one; a choice made is
written to both (``scope: "both"``), or only to the shared file for a choice
that belongs to no project, such as the theme (``scope: "global"``).
"""

from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, ConfigDict

from ...preferences import Preferences, check
from ..deps import get_preferences

router = APIRouter()


class PreferencesBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # A null forgets the key.
    values: dict[str, Any]
    scope: Literal["both", "global"] = "both"


def _payload(shared: Preferences, request: Request) -> dict:
    studio = request.app.state.registry.active()
    return {
        "global": shared.get(),
        "project": studio.preferences.get() if studio is not None else None,
    }


@router.get("/preferences.json")
def read(request: Request, shared: Preferences = Depends(get_preferences)) -> dict:
    return _payload(shared, request)


@router.post("/preferences")
def change(
    body: PreferencesBody, request: Request, shared: Preferences = Depends(get_preferences)
) -> dict:
    check(body.values)
    shared.update(body.values)
    studio = request.app.state.registry.active()
    if body.scope == "both" and studio is not None:
        studio.preferences.update(body.values)
    return _payload(shared, request)
