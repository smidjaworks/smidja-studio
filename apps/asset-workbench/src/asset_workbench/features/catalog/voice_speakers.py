"""Qwen3-TTS's built-in speakers, as its makers describe them, for whoever chooses one.

The voice server says which it has (``Health.speakers``); one it has that is not told of here is
offered by its name alone.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import TypedDict


class Speaker(TypedDict):
    id: str
    name: str
    # What it sounds like, and the language it is at home in; "" when it is not told of here.
    sounds: str
    language: str


SPEAKERS: tuple[Speaker, ...] = (
    {"id": "ryan", "name": "Ryan", "sounds": "a dynamic man, strong rhythm", "language": "english"},
    {
        "id": "aiden",
        "name": "Aiden",
        "sounds": "a sunny American man, clear",
        "language": "english",
    },
    {
        "id": "ono_anna",
        "name": "Ono Anna",
        "sounds": "a playful woman, light and nimble",
        "language": "japanese",
    },
    {
        "id": "vivian",
        "name": "Vivian",
        "sounds": "a bright young woman, a little edgy",
        "language": "chinese",
    },
    {
        "id": "serena",
        "name": "Serena",
        "sounds": "a warm, gentle young woman",
        "language": "chinese",
    },
    {
        "id": "uncle_fu",
        "name": "Uncle Fu",
        "sounds": "a seasoned man, low and mellow",
        "language": "chinese",
    },
    {
        "id": "dylan",
        "name": "Dylan",
        "sounds": "a young Beijing man, clear and natural",
        "language": "chinese",
    },
    {
        "id": "eric",
        "name": "Eric",
        "sounds": "a lively Chengdu man, a little husky",
        "language": "chinese",
    },
    {
        "id": "sohee",
        "name": "Sohee",
        "sounds": "a warm woman, rich in emotion",
        "language": "korean",
    },
)


def speakers_of(has: Iterable[str]) -> list[Speaker]:
    """The speakers the server ``has``, those told of here first."""
    names = set(has)
    known = [speaker for speaker in SPEAKERS if speaker["id"] in names]
    others = sorted(names - {speaker["id"] for speaker in known})
    return [
        *known,
        *(
            Speaker(id=name, name=name.replace("_", " ").title(), sounds="", language="")
            for name in others
        ),
    ]
