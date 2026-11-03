"""The features' switches: which are on, and turning them (settings › features).

What the features are is ``feature_registry.py``; their switches are the settings file's
``features`` key, only what differs from a default, read fresh on every call like every other
setting. A change is checked against the registry and refused with a code the page can say in
its language; an id the file holds that the registry does not list is kept as it is.
"""

from __future__ import annotations

from collections.abc import Mapping

from workbench_flags import FeatureState, LockedFeature, NotAFlag, Registry, UnknownFeature

from sprite_workbench.web.errors import Invalid

from ..feature_registry import FEATURES
from .settings_service import SettingsService
from .updates import current_version

KEY = "features"


class FeatureService:
    """The registry's features, switched as the settings file says."""

    def __init__(self, settings: SettingsService, registry: Registry = FEATURES) -> None:
        self.settings = settings
        self.registry = registry

    def state(self) -> FeatureState:
        return self.registry.state(self.settings.get()[KEY])

    def answer(self) -> dict:
        """Every feature with its switch, and the version running (what "added in" is read
        against)."""
        return {"features": self.state().describe(), "version": current_version()}

    def change(self, changes: Mapping[str, object]) -> dict:
        """Turn the features ``changes`` names; nothing is written when one is refused."""
        checked = _checked(self.registry, changes)
        self.settings.put(
            KEY, lambda kept: self.registry.state(_switches(kept)).overrides_after(checked)
        )
        return self.answer()


def _switches(kept: object) -> dict:
    return dict(kept) if isinstance(kept, Mapping) else {}


def _checked(registry: Registry, changes: Mapping[str, object]) -> dict[str, bool]:
    """``changes`` as the registry lets them through, or the refusal the page can say."""
    try:
        return registry.check(changes)
    except UnknownFeature as refused:
        raise Invalid(
            "features.unknown", "there is no feature {feature}", feature=refused.feature
        ) from None
    except LockedFeature as refused:
        raise Invalid(
            "features.locked",
            "{feature} is always on; it cannot be turned off",
            feature=refused.feature,
        ) from None
    except NotAFlag as refused:
        raise Invalid(
            "features.not_bool", "{feature} must be true or false", feature=refused.feature
        ) from None
