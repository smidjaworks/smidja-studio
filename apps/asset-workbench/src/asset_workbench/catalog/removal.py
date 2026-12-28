"""What removing a character or an area takes with it, counted before anyone is asked.

The catalog's foreign keys decide what happens (a cascade goes, a ``SET NULL`` is left without
it); this module only counts those rows, so every place that removes one (the catalog, the levels
place) shows the same table. ``goes`` is deleted with the item; ``loses`` stays and is left
without it. A count is ``{what, count}``: ``what`` is a word the page has a sentence for.
"""

from __future__ import annotations

import json
from typing import Literal, TypedDict

from sqlalchemy import ColumnElement, func, or_
from sqlmodel import Session, SQLModel, col, select

from sprite_workbench.web.errors import Invalid, Missing

from .db import (
    Animation,
    Area,
    Background,
    Character,
    CharacterItem,
    CharacterRelation,
    CharacterSound,
    DialogLine,
    Level,
    QuestStep,
    QuestStepWho,
    Scene,
    Sound,
    SoundTake,
    Voice,
    VoiceLine,
    VoiceTake,
)

KINDS = ("character", "area")
Kind = Literal["character", "area"]


class Count(TypedDict):
    what: str
    count: int


class Removal(TypedDict):
    kind: Kind
    id: str
    name: str
    goes: list[Count]
    loses: list[Count]


def _rows(session: Session, model: type[SQLModel], *where: ColumnElement[bool]) -> int:
    return session.exec(select(func.count()).select_from(model).where(*where)).one()


def _docs(session: Session, *where: ColumnElement[bool]) -> list[dict]:
    """The levels' documents (``{sprites, props, markers, tiles}``), as kept."""
    return [
        json.loads(doc or "{}") or {} for doc in session.exec(select(Level.doc).where(*where)).all()
    ]


def _ties(session: Session, character_id: str) -> int:
    """The ties it has either way (each goes with either character)."""
    return _rows(
        session,
        CharacterRelation,
        or_(
            col(CharacterRelation.from_id) == character_id,
            col(CharacterRelation.to_id) == character_id,
        ),
    )


def _borrowed(session: Session, character_id: str) -> int:
    """Its variations that speak with its voice, having none of their own."""
    speaks = select(Voice.character_id).where(col(Voice.in_use))
    if character_id not in session.exec(speaks).all():
        return 0
    return _rows(
        session,
        Character,
        col(Character.variant_of) == character_id,
        col(Character.id).not_in(speaks),
    )


def _counts(pairs: list[tuple[str, int]]) -> list[Count]:
    return [{"what": what, "count": count} for what, count in pairs]


def _character(session: Session, character: Character) -> Removal:
    """Its slots, scenes, items, sounds, ties, spoken lines, recordings, the sounds to be made for
    it and their takes go (cascades); its variations (kept unlinked, and without its voice), story steps, dialog lines
    and the sprites placed in levels stay, without it."""
    owned = col(Animation.character_id) == character.id
    slots = set(session.exec(select(Animation.id).where(owned)).all())
    sounds = select(Sound.id).where(col(Sound.character_id) == character.id)
    placed = sum(
        1
        for doc in _docs(session)
        for sprite in doc.get("sprites") or []
        if isinstance(sprite, dict) and sprite.get("animation_id") in slots
    )
    return {
        "kind": "character",
        "id": character.id,
        "name": character.name,
        "goes": _counts(
            [
                ("animations", len(slots)),
                ("scenes", _rows(session, Scene, col(Scene.character_id) == character.id)),
                (
                    "items",
                    _rows(session, CharacterItem, col(CharacterItem.character_id) == character.id),
                ),
                (
                    "sounds",
                    _rows(
                        session, CharacterSound, col(CharacterSound.character_id) == character.id
                    ),
                ),
                ("relations", _ties(session, character.id)),
                (
                    "voice_lines",
                    _rows(session, VoiceLine, col(VoiceLine.character_id) == character.id),
                ),
                (
                    "recordings",
                    _rows(session, VoiceTake, col(VoiceTake.character_id) == character.id),
                ),
                ("made_sounds", _rows(session, Sound, col(Sound.character_id) == character.id)),
                (
                    "sound_takes",
                    _rows(session, SoundTake, col(SoundTake.sound_id).in_(sounds)),
                ),
            ]
        ),
        "loses": _counts(
            [
                (
                    "variations",
                    _rows(session, Character, col(Character.variant_of) == character.id),
                ),
                (
                    "story_steps",
                    _rows(session, QuestStepWho, col(QuestStepWho.character_id) == character.id),
                ),
                (
                    "dialog_lines",
                    _rows(session, DialogLine, col(DialogLine.speaker_id) == character.id),
                ),
                ("borrowed_voices", _borrowed(session, character.id)),
                ("level_sprites", placed),
            ]
        ),
    }


def _area(session: Session, area: Area) -> Removal:
    """Its backgrounds and its level go (cascades), with everything placed in the level; the
    story steps that happen there stay, without a place."""
    docs = _docs(session, col(Level.area_id) == area.id)
    held = {
        key: sum(len(doc.get(key) or []) for doc in docs)
        for key in ("sprites", "props", "markers", "tiles")
    }
    return {
        "kind": "area",
        "id": area.id,
        "name": area.name,
        "goes": _counts(
            [
                ("level", len(docs)),
                ("backgrounds", _rows(session, Background, col(Background.area_id) == area.id)),
                ("sprites", held["sprites"]),
                ("props", held["props"]),
                ("markers", held["markers"]),
                ("tile_layers", held["tiles"]),
            ]
        ),
        "loses": _counts(
            [("story_steps", _rows(session, QuestStep, col(QuestStep.area_id) == area.id))]
        ),
    }


def checked_kind(kind: str) -> str:
    """``kind``, refused unless it is one a removal is counted for."""
    if kind not in KINDS:
        raise Invalid(
            "catalog.not_one_of",
            "{field} must be one of {allowed}",
            field="kind",
            allowed=", ".join(KINDS),
        )
    return kind


def removal(session: Session, kind: str, item_id: str) -> Removal:
    """What removing the character or the area ``item_id`` takes with it. An unknown kind is
    refused, an unknown item is missing."""
    found = session.get(Character if checked_kind(kind) == "character" else Area, item_id)
    if found is None:
        raise Missing("catalog.missing", "no such {what}", what=kind)
    if isinstance(found, Character):
        return _character(session, found)
    return _area(session, found)
