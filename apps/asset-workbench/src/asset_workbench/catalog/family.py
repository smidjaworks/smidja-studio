"""A character's family: a base and its variations, as plain data.

A variation is a character row whose ``variant_of`` is its base (a variation of a variation is
refused). It is named by a short label of its own ("Fire form"); out of its family it reads as
"Snow Fox Noble · Fire form". The page says it with the same rule (one helper each side).
Nothing here touches the database.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Protocol, TypeVar

# Between a base's name and a variation's own.
SEPARATOR = " · "


class Member(Protocol):
    id: str
    name: str
    variant_of: str | None


MemberT = TypeVar("MemberT", bound=Member)


def in_order(characters: Iterable[MemberT]) -> list[MemberT]:
    """Characters by name, each base before its variations."""
    members = list(characters)
    names = {each.id: each.name for each in members}

    def key(each: MemberT) -> tuple[str, bool, str]:
        base = names.get(each.variant_of or "", each.name)
        return base.casefold(), each.variant_of is not None, each.name.casefold()

    return sorted(members, key=key)


def full_name(name: str, base_name: str | None) -> str:
    """A variation's name out of its family: "<base> · <name>"; a name that already starts with
    the base's (a recolour from before variations, "Fox · Ice") is not prefixed twice. A base's
    full name is its name."""
    if not base_name or name.startswith(base_name + SEPARATOR):
        return name
    return f"{base_name}{SEPARATOR}{name}"


def base_of(character: Mapping[str, object], ids: Iterable[str]) -> str | None:
    """The id of the base ``character`` is a variation of, when that base is in ``ids``."""
    parent = character.get("variant_of")
    return parent if isinstance(parent, str) and parent in set(ids) else None


def label_of(base: Mapping[str, object]) -> str:
    """What a base is called among its variations: its ``variation_label``, else "base"."""
    label = base.get("variation_label")
    return label if isinstance(label, str) and label.strip() else "base"
