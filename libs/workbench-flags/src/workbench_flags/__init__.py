"""Features a workbench can turn on and off: listed once, switched in its settings."""

from __future__ import annotations

from .errors import BadRegistry, FeatureError, LockedFeature, NotAFlag, UnknownFeature
from .model import Feature
from .registry import Registry
from .state import FeatureState, feature_of

__all__ = [
    "BadRegistry",
    "Feature",
    "FeatureError",
    "FeatureState",
    "LockedFeature",
    "NotAFlag",
    "Registry",
    "UnknownFeature",
    "feature_of",
]
