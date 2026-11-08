"""One feature: what it is called, where it sits, and whether it can be turned.

``kind`` is the host's word for what the feature is (a place of the page, a step, a tool, a
pipeline kind); the library never reads it. ``parent`` and ``requires`` say what must be
enabled for this one to be: a tool under its step, a place that needs another.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Feature:
    id: str
    kind: str
    label: str
    # The version the feature came in, as the host spells its versions.
    added_in: str
    hint: str = ""
    # Enabled only while this feature is enabled too.
    parent: str | None = None
    # Enabled only while every one of these is enabled too.
    requires: tuple[str, ...] = ()
    # Works, but may still change or go: the host marks it so.
    experimental: bool = False
    # On unless the settings say otherwise.
    default: bool = True
    # Always at its default: no change may turn it.
    locked: bool = False

    def needs(self) -> tuple[str, ...]:
        """The features this one is enabled only with: its parent first, then what it requires."""
        return ((self.parent,) if self.parent else ()) + tuple(self.requires)

    def described(self) -> dict[str, object]:
        """The feature's own words and rules, as a host sends them to its page."""
        return {
            "id": self.id,
            "kind": self.kind,
            "label": self.label,
            "hint": self.hint,
            "added_in": self.added_in,
            "parent": self.parent,
            "requires": list(self.requires),
            "experimental": self.experimental,
            "default": self.default,
            "locked": self.locked,
        }
