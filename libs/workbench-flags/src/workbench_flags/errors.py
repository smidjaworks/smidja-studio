"""What the registry and a change to the switches refuse.

Each names the feature it is about (``feature``), so a host can say no in its own words and
codes; the English here is for a traceback, not for a person.
"""

from __future__ import annotations


class FeatureError(Exception):
    """Anything the flags refuse."""

    def __init__(self, message: str, feature: str | None = None) -> None:
        super().__init__(message)
        self.feature = feature


class UnknownFeature(FeatureError, KeyError):
    """A change, or a question, names a feature the registry does not have."""

    def __init__(self, feature: str) -> None:
        super().__init__(f"no feature {feature!r}", feature)

    def __str__(self) -> str:  # KeyError would quote the message again
        return self.args[0]


class LockedFeature(FeatureError, ValueError):
    """A change tries to turn a locked feature."""

    def __init__(self, feature: str) -> None:
        super().__init__(f"{feature} is always on; it cannot be turned", feature)


class NotAFlag(FeatureError, TypeError):
    """A change gives a feature something other than true or false."""

    def __init__(self, feature: str) -> None:
        super().__init__(f"{feature} must be true or false", feature)


class BadRegistry(FeatureError, ValueError):
    """The features listed do not hold together: a repeated id, a parent or a requirement
    that is not listed, or one that leads back to itself."""
