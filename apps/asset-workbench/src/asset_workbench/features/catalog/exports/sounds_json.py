"""The list of a game's sounds, ``sounds.json`` (``export_model.GameSounds``), taken apart into its
sounds and put together again."""

from __future__ import annotations

import json
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from typing import Literal, cast

from export_model import (
    SOUNDS_VERSION,
    CharacterSounds,
    Cue,
    DialogLine,
    GameSound,
    GameSounds,
    MemberSounds,
    SpokenLine,
)

SOUNDS = "sounds.json"

# Whose a sound is in the game: the character's folder and the variation's ("" for the base);
# nobody's and the dialogs' are ("", "").
Member = tuple[str, str]
NOBODY: Member = ("", "")

# Which part of the list a sound is in.
Shelf = Literal["actions", "named", "lines", "game", "dialogs"]


@dataclass(frozen=True)
class Entry:
    """A sound as ``sounds.json`` files it: in ``group``, the action or the dialog it is of, or by
    its ``name``."""

    shelf: Shelf
    member: Member
    group: str
    name: str
    said: GameSound


@dataclass
class Listed:
    """What a ``sounds.json`` holds: its sounds, the actions each variation follows, and the id and
    the name of each dialog."""

    entries: list[Entry] = field(default_factory=list[Entry])
    follows: dict[Member, list[str]] = field(default_factory=dict[Member, list[str]])
    dialogs: dict[str, tuple[str, str]] = field(default_factory=dict[str, tuple[str, str]])


def read_sounds(existing: Mapping[str, object]) -> Listed:
    """The list as it is; an empty one for a file that is not one, which is then written anew."""
    if existing.get("version") != SOUNDS_VERSION:
        return Listed()
    try:
        return _taken_apart(cast("GameSounds", existing))
    except (AttributeError, KeyError, TypeError):
        return Listed()


def _taken_apart(document: GameSounds) -> Listed:
    listed = Listed()
    for character, base in document["characters"].items():
        members = {"": cast("MemberSounds", base), **base.get("variations", {})}
        for variation, held in members.items():
            listed.entries += _entries((character, variation), held)
            if "follows" in held:
                listed.follows[character, variation] = list(held["follows"])
    for name, said in document["game"].items():
        listed.entries.append(Entry("game", NOBODY, "", name, said))
    for key, dialog in document["dialogs"].items():
        listed.dialogs[key] = (dialog["id"], dialog["name"])
        listed.entries += [
            Entry("dialogs", NOBODY, key, line["line"], line) for line in dialog["lines"]
        ]
    # Each is asked for its id when the list is put together again.
    if not all(isinstance(entry.said["id"], str) for entry in listed.entries):  # pyright: ignore[reportUnnecessaryIsInstance]
        raise TypeError("a sound's id is its path")
    return listed


def _entries(member: Member, held: MemberSounds) -> list[Entry]:
    cues = [(action, cue) for action, each in held["actions"].items() for cue in each]
    return [
        *(Entry("actions", member, action, action, cue) for action, cue in cues),
        *(Entry("named", member, "", name, said) for name, said in held["named"].items()),
        *(Entry("lines", member, "", name, said) for name, said in held["lines"].items()),
    ]


def filed(listed: Listed, order: Mapping[str, int]) -> GameSounds:
    """The document of ``listed``, in an order of its own, so the same sounds are the same file.
    ``order`` is where in its script a dialog's line is, by the sound's id."""
    document: GameSounds = {
        "version": SOUNDS_VERSION,
        "characters": {},
        "game": {},
        "dialogs": {},
    }

    def place_of(entry: Entry) -> tuple[Member, str, str, int, str]:
        frame = cast("Mapping[str, object]", entry.said).get("frame")
        at = frame if isinstance(frame, int) else order.get(entry.said["id"], 0)
        return (entry.member, entry.shelf, entry.group, at, entry.name)

    for entry in sorted(listed.entries, key=place_of):
        _put(document, entry, listed.dialogs)
    for member, actions in listed.follows.items():
        _follow(document, member, actions)
    return document


def _put(document: GameSounds, entry: Entry, dialogs: Mapping[str, tuple[str, str]]) -> None:
    if entry.shelf == "game":
        document["game"][entry.name] = entry.said
    elif entry.shelf == "dialogs":
        dialog_id, name = dialogs[entry.group]
        dialog = document["dialogs"].setdefault(
            entry.group, {"id": dialog_id, "name": name, "lines": []}
        )
        dialog["lines"].append(cast("DialogLine", entry.said))
    elif entry.shelf == "named":
        _node(document, entry.member)["named"][entry.name] = entry.said
    elif entry.shelf == "lines":
        _node(document, entry.member)["lines"][entry.name] = cast("SpokenLine", entry.said)
    else:
        cues = _node(document, entry.member)["actions"].setdefault(entry.group, [])
        cues.append(cast("Cue", entry.said))


def _node(document: GameSounds, member: Member) -> MemberSounds:
    character, variation = member
    empty: CharacterSounds = {"actions": {}, "named": {}, "lines": {}}
    base = document["characters"].setdefault(character, empty)
    if not variation:
        return base
    own: MemberSounds = {"actions": {}, "named": {}, "lines": {}}
    return base.setdefault("variations", {}).setdefault(variation, own)


def _follow(document: GameSounds, member: Member, actions: Iterable[str]) -> None:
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
