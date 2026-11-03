"""Every feature a host has, checked once when it is listed.

The registry is the one list: a change to the switches is checked against it (``check``), and
the switches a settings file holds are read through it (``state``), so a file edited by hand
cannot turn what is locked or name what is not there.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator, Mapping

from .errors import BadRegistry, LockedFeature, NotAFlag, UnknownFeature
from .model import Feature
from .state import FeatureState


class Registry:
    """The features, in the order the host lists them."""

    def __init__(self, features: Iterable[Feature]) -> None:
        self._features: dict[str, Feature] = {}
        for feature in features:
            if feature.id in self._features:
                raise BadRegistry(f"{feature.id} is listed twice", feature.id)
            self._features[feature.id] = feature
        for feature in self._features.values():
            self._check_needs(feature)
        for feature in self._features.values():
            self._check_no_loop(feature.id, ())

    def _check_needs(self, feature: Feature) -> None:
        for needed in feature.needs():
            if needed not in self._features:
                raise BadRegistry(f"{feature.id} needs {needed}, which is not listed", feature.id)

    def _check_no_loop(self, feature_id: str, path: tuple[str, ...]) -> None:
        if feature_id in path:
            loop = " -> ".join((*path, feature_id))
            raise BadRegistry(f"a feature needs itself: {loop}", feature_id)
        for needed in self._features[feature_id].needs():
            self._check_no_loop(needed, (*path, feature_id))

    def __iter__(self) -> Iterator[Feature]:
        return iter(self._features.values())

    def __len__(self) -> int:
        return len(self._features)

    def __contains__(self, feature_id: object) -> bool:
        return feature_id in self._features

    def ids(self) -> list[str]:
        return list(self._features)

    def get(self, feature_id: str) -> Feature:
        try:
            return self._features[feature_id]
        except KeyError:
            raise UnknownFeature(feature_id) from None

    def check(self, changes: Mapping[str, object]) -> dict[str, bool]:
        """``changes`` as they may be kept, or the first thing wrong with them.

        Every id must be listed, not locked, and given true or false.
        """
        checked: dict[str, bool] = {}
        for feature_id, value in changes.items():
            feature = self.get(feature_id)
            if feature.locked:
                raise LockedFeature(feature_id)
            if not isinstance(value, bool):
                raise NotAFlag(feature_id)
            checked[feature_id] = value
        return checked

    def state(self, overrides: Mapping[str, object] | None = None) -> FeatureState:
        """The switches as ``overrides`` set them over the defaults.

        ``overrides`` is what a settings file holds, read as it is: an id not listed, a value
        that is not a bool and a locked feature's are ignored (and kept, see
        ``FeatureState.overrides_after``).
        """
        return FeatureState(self, dict(overrides or {}))
