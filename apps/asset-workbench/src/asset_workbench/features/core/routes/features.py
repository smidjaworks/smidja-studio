"""The features: which the workbench shows, and turning them (settings › features).

What the features are is ``feature_registry.py``; ``GET /features.json`` answers each with its
switch and whether it is enabled, and ``POST /features`` turns some. The page reads them once
as it starts and leaves a feature that is not enabled out of its rail, routes, palette and keys.
These routes are the only way to change a switch: the settings form does not take ``features``.
The other routes do not check flags.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict

from ....services.feature_service import FeatureService
from ....web.deps import get_features

router = APIRouter()


class FeaturesBody(BaseModel):
    """The switches to turn, ``{id: true | false}``; a feature left out keeps its switch."""

    model_config = ConfigDict(extra="forbid")

    # Each value is checked by the service, so a wrong one is refused with its feature's id.
    changes: dict[str, object]


@router.get("/features.json")
def read(features: FeatureService = Depends(get_features)) -> dict:
    return features.answer()


@router.post("/features")
def change(body: FeaturesBody, features: FeatureService = Depends(get_features)) -> dict:
    return features.change(body.changes)
