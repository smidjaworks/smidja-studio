"""The list of a game's sounds, ``sounds.json`` (``export_model.GameSounds``), taken apart into its
sounds and put together again."""

from __future__ import annotations

import json
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import cast

from export_model import (
    SOUNDS_VERSION,
    CharacterSounds,
    Cue,
    GameSound,
    GameSounds,
    MemberSounds,
)

SOUNDS = "sounds.json"

# Whose a sound is in the game: the character's folder and the variation's ("" for the base);
# nobody's are ("", "").
Member = tuple[str, str]
NOBODY: Member = ("", "")


@dataclass(frozen=True)
class Entry:
    """A sound as ``sounds.json`` files it."""

    member: Member
    action: str | None
    name: str
    said: GameSound


def read_sounds(existing: Mapping[str, object]) -> tuple[list[Entry], dict[Member, list[str]]]:
    """The sounds a ``sounds.json`` holds, and the actions each variation follows; none for a file
    that is not one, which is then written anew."""
    if existing.get("version") != SOUNDS_VERSION:
        return [], {}
    document = cast("GameSounds", existing)
    entries: list[Entry] = []
    follows: dict[Member, list[str]] = {}
    try:
        for character, base in document["characters"].items():
            members = {"": cast("MemberSounds", base), **base.get("variations", {})}
            for variation, held in members.items():
                entries += _entries((character, variation), held)
                if "follows" in held:
                    follows[character, variation] = list(held["follows"])
        entries += [Entry(NOBODY, None, name, said) for name, said in document["game"].items()]
        # Asked of each entry when it is filed again.
        if not all(isinstance(entry.said["id"], str) for entry in entries):  # pyright: ignore[reportUnnecessaryIsInstance]
            return [], {}
    except (AttributeError, KeyError, TypeError):
        return [], {}
    return entries, follows


def _entries(member: Member, held: MemberSounds) -> list[Entry]:
    return [
        *(
            Entry(member, action, action, cue)
            for action, cues in held["actions"].items()
            for cue in cues
        ),
        *(Entry(member, None, name, said) for name, said in held["named"].items()),
    ]


def filed(entries: Iterable[Entry]) -> GameSounds:
    """The document of ``entries``, in an order of its own, so the same sounds are the same file."""
    document: GameSounds = {"version": SOUNDS_VERSION, "characters": {}, "game": {}}
    for entry in sorted(entries, key=_order):
        if entry.member == NOBODY:
            document["game"][entry.name] = entry.said
        elif entry.action is None:
            _node(document, entry.member)["named"][entry.name] = entry.said
        else:
            cues = _node(document, entry.member)["actions"].setdefault(entry.action, [])
            cues.append(cast("Cue", entry.said))
    return document


def _order(entry: Entry) -> tuple[Member, str, int, str]:
    frame = cast("Mapping[str, object]", entry.said).get("frame")
    return (entry.member, entry.action or "", frame if isinstance(frame, int) else 0, entry.name)


def _node(document: GameSounds, member: Member) -> MemberSounds:
    character, variation = member
    empty: CharacterSounds = {"actions": {}, "named": {}}
    base = document["characters"].setdefault(character, empty)
    if not variation:
        return base
    return base.setdefault("variations", {}).setdefault(variation, {"actions": {}, "named": {}})


def follow(document: GameSounds, member: Member, actions: Iterable[str]) -> None:
    """Say which of its base's sounds a variation makes: on the ``actions`` it follows, where it
    has none of its own."""
    character, variation = member
    base = document["characters"].get(character)
    if base is None:
        return
    own = base.get("variations", {}).get(variation)
    follows = [a for a in actions if a in base["actions"] and not (own and a in own["actions"])]
    if follows:
        _node(document, member)["follows"] = sorted(set(follows))


def sounds_text(document: GameSounds) -> str:
    return json.dumps(document, indent=2)
