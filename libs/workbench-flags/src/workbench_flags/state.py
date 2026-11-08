"""Which features are on, read from the switches a host keeps.

A feature is *on* when its own switch is: its default, or what the settings say, unless it is
locked. It is *enabled* when it is on and everything it needs (its parent, what it requires) is
enabled too, so turning a step off takes its tools with it. A host shows and serves only what
is enabled; ``filter`` does that to any list whose entries name their feature.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from typing import TYPE_CHECKING, TypeVar, cast

if TYPE_CHECKING:
    from .registry import Registry

Item = TypeVar("Item")


def feature_of(item: object) -> str | None:
    """The feature an entry names: a mapping's ``"feature"``, else its ``feature`` attribute."""
    if isinstance(item, Mapping):
        named = cast("Mapping[str, object]", item).get("feature")
    else:
        named = getattr(item, "feature", None)
    return named if isinstance(named, str) else None


class FeatureState:
    """The registry's features with their switches as one settings file has them."""

    def __init__(self, registry: Registry, overrides: dict[str, object]) -> None:
        self.registry = registry
        # Kept whole, junk and all: what the host wrote is written back as it was.
        self.overrides = overrides
        self._enabled: dict[str, bool] = {}

    def is_on(self, feature_id: str) -> bool:
        """The feature's own switch, whatever its parent and requirements are."""
        feature = self.registry.get(feature_id)
        value = self.overrides.get(feature_id)
        if feature.locked or not isinstance(value, bool):
            return feature.default
        return value

    def is_enabled(self, feature_id: str) -> bool:
        """On, with everything it needs enabled too."""
        if feature_id not in self._enabled:
            feature = self.registry.get(feature_id)
            needs = feature.needs()
            self._enabled[feature_id] = self.is_on(feature_id) and all(
                self.is_enabled(needed) for needed in needs
            )
        return self._enabled[feature_id]

    def blocked_by(self, feature_id: str) -> list[str]:
        """What it needs that is not enabled: why a feature switched on is still off."""
        return [n for n in self.registry.get(feature_id).needs() if not self.is_enabled(n)]

    def enabled(self) -> list[str]:
        """Every enabled feature, in the registry's order."""
        return [feature.id for feature in self.registry if self.is_enabled(feature.id)]

    def overrides_after(self, changes: Mapping[str, object]) -> dict[str, object]:
        """The switches to keep once ``changes`` are made: only what differs from a default.

        ``changes`` are checked first (``Registry.check``). An id the registry does not list
        is kept as it was, so a feature a newer version added and an older one does not know
        keeps its switch; a listed one's junk value is dropped.
        """
        checked = self.registry.check(changes)
        kept = {k: v for k, v in self.overrides.items() if k not in self.registry}
        for feature in self.registry:
            if feature.locked:
                continue
            value = checked.get(feature.id, self.is_on(feature.id))
            if value != feature.default:
                kept[feature.id] = value
        return kept

    def describe(self) -> list[dict[str, object]]:
        """Each feature's words and rules with its switch, whether it is enabled, and what
        keeps it off (``blocked_by``), in the registry's order."""
        return [
            {
                **feature.described(),
                "on": self.is_on(feature.id),
                "enabled": self.is_enabled(feature.id),
                "blocked_by": self.blocked_by(feature.id),
            }
            for feature in self.registry
        ]

    def filter(
        self, items: Iterable[Item], key: Callable[[Item], str | None] = feature_of
    ) -> list[Item]:
        """The entries of a list whose feature is enabled; one that names none is always kept.

        ``key`` answers an entry's feature id (by default its ``feature``). An id the registry
        does not list is a mistake in the host's list, not a feature that is off.
        """
        return [item for item in items if (fid := key(item)) is None or self.is_enabled(fid)]
