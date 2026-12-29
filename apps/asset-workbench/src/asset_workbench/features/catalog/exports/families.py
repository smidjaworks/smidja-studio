"""Each character's place in its family, as a game export writes it: a base and the variations of
it, which of the base's animations a variation follows, and which it does not need."""

from __future__ import annotations

from collections import defaultdict
from typing import NotRequired, TypedDict

from ....catalog import coverage, family
from ....catalog.repository.mapper import LinkRow
from ....catalog.rows import CharacterRow, Snapshot


class Place(TypedDict):
    """A character's place in its family (``families``): a base's ``followers``, a variation's
    ``base_id``, ``follows`` and ``not_needed``."""

    character: str
    variation: str
    is_variation: bool
    portrait: LinkRow | None
    followers: NotRequired[dict[str, list[str]]]
    base_id: NotRequired[str]
    follows: NotRequired[list[str]]
    not_needed: NotRequired[list[str]]


def _own_label(variation: CharacterRow, base: CharacterRow) -> str:
    """A variation's name in its family: its own, without a "<base> · " it was named with."""
    return variation["name"].removeprefix(base["name"] + family.SEPARATOR)


def families(snapshot: Snapshot) -> dict[str, Place]:
    """Each character's place in its family, by id: ``character`` (the base's name, what the id
    starts with), ``variation`` (its folder's name; empty for a character with no variations),
    ``is_variation``, ``portrait``, and for a variation ``base_id``, ``follows`` (the types it
    follows) and ``not_needed`` (the types it does not need); for a base ``followers`` (the
    variations following each type, by type)."""
    characters = {c["id"]: c for c in snapshot["characters"]}
    templates = {t["id"]: t for t in snapshot["templates"]}
    own: dict[str, set[str]] = defaultdict(set)
    for animation in snapshot["animations"]:
        if character_id := animation.get("character_id"):
            own[character_id].add(animation["anim_type_id"])
    kin: dict[str, list[CharacterRow]] = defaultdict(list)
    for character in characters.values():
        kin[family.base_of(character, characters) or ""].append(character)
    followers: dict[str, dict[str, list[str]]] = {}
    found: dict[str, Place] = {
        base["id"]: {
            "character": base["name"],
            "variation": family.label_of(base) if kin.get(base["id"]) else "",
            "is_variation": False,
            "portrait": base.get("portrait"),
            "followers": followers.setdefault(base["id"], defaultdict(list)),
        }
        for base in kin.pop("", [])
    }
    for base_id, variations in kin.items():
        if base_id not in found:
            continue  # a variation of a variation, from before they were refused
        base = characters[base_id]
        base_required = coverage.required_types(base, templates)
        for variation in variations:
            required = coverage.required_of(variation, base, templates)
            follows = sorted(required & base_required - own[variation["id"]])
            found[variation["id"]] = {
                "character": base["name"],
                "variation": _own_label(variation, base),
                "is_variation": True,
                "portrait": variation.get("portrait"),
                "base_id": base_id,
                "follows": follows,
                "not_needed": sorted(base_required - required),
            }
            for type_id in follows:
                followers[base_id][type_id].append(variation["id"])
    return found
