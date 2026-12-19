"""The page's remembered choices: the shared ones and the open project's.

The page reads a project's value before the shared one; a choice made is
written to both (``scope: "both"``), or only to the shared file for a choice
that belongs to no project, such as the theme (``scope: "global"``).
"""

from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict

from ....preferences import Preferences, check
from ....services.registry import Registry
from ....web.deps import get_preferences, get_registry

router = APIRouter()


class PreferencesBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # A null forgets the key.
    values: dict[str, Any]  # pyright: ignore[reportExplicitAny] -- any JSON value, checked by the registry
    scope: Literal["both", "global"] = "both"


def _payload(shared: Preferences, registry: Registry) -> dict:
    studio = registry.current()
    return {
        "global": shared.get(),
        "project": studio.preferences.get() if studio is not None else None,
    }


@router.get("/preferences.json")
def read(
    shared: Preferences = Depends(get_preferences), registry: Registry = Depends(get_registry)
) -> dict:
    return _payload(shared, registry)


@router.post("/preferences")
def change(
    body: PreferencesBody,
    shared: Preferences = Depends(get_preferences),
    registry: Registry = Depends(get_registry),
) -> dict:
    check(body.values)
    shared.update(body.values)
    studio = registry.current()
    if body.scope == "both" and studio is not None:
        studio.preferences.update(body.values)
    return _payload(shared, registry)
