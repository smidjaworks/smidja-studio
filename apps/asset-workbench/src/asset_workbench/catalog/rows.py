"""The catalog's rows as ``CatalogRepository.load()`` answers them, for what reads them.

Each mirrors its entity (``db/``), its link columns folded into one link and what the load adds
beside them (a character's tags, extras, items, ...). ``Snapshot`` names the tables the coverage
arithmetic and the game export read; the load answers more, which they leave alone.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import TypedDict, cast

from sprite_workbench.web.errors import Missing

from .repository.items import HeldRow, ItemRow
from .repository.mapper import LinkRow
from .repository.refs import RefRow


class CharacterRow(TypedDict):
    id: str
    name: str
    description: str
    role: str
    directions: int
    template_id: str | None
    variant_of: str | None
    variation_label: str | None
    standing_height: int | None
    portrait: LinkRow | None
    artist: str
    license: str
    notes: str
    created: str
    updated: str
    tags: list[str]
    # Animation type id -> "add" or "remove", on top of its template.
    extras: dict[str, str]
    references: list[RefRow]
    boards: list[dict[str, object]]
    sounds: list[dict[str, object]]
    effective_height: int | None
    items: list[HeldRow]
    full_name: str


class TemplateRow(TypedDict):
    id: str
    name: str
    notes: str
    anim_type_ids: list[str]


class AnimTypeRow(TypedDict):
    id: str
    name: str
    category: str
    loops: bool
    frames: int | None
    fps: int | None
    position: int


class AnimationRow(TypedDict):
    id: str
    character_id: str | None
    asset_id: str | None
    anim_type_id: str
    direction: str
    status: str
    priority: str
    source: LinkRow | None
    frames: int | None
    fps: int | None
    frame_w: int | None
    frame_h: int | None
    sheet_ref: str | None
    anim_name: str | None
    anim_ref: str | None
    notes: str
    created: str
    updated: str


class AreaRow(TypedDict):
    id: str
    name: str
    kind: str
    notes: str
    position: int


class BackgroundRow(TypedDict):
    id: str
    area_id: str
    name: str
    type: str
    depth: int
    w: int | None
    h: int | None
    tileable: bool
    scroll: float | None
    variant: str
    status: str
    priority: str
    source: LinkRow | None
    artist: str
    license: str
    notes: str
    created: str
    updated: str
    tags: list[str]


class AssetTypeRow(TypedDict):
    id: str
    name: str
    parent_id: str | None
    default_status: str
    position: int


class Snapshot(TypedDict):
    """The tables of a loaded catalog that coverage and the game export read."""

    anim_types: list[AnimTypeRow]
    templates: list[TemplateRow]
    characters: list[CharacterRow]
    animations: list[AnimationRow]
    areas: list[AreaRow]
    backgrounds: list[BackgroundRow]
    asset_types: list[AssetTypeRow]
    assets: list[ItemRow]


def find_character(snapshot: Mapping[str, object], character_id: object) -> CharacterRow | None:
    """The character ``character_id`` of a loaded catalog, or None where its absence is fine."""
    characters = cast("list[CharacterRow]", snapshot.get("characters") or [])
    return next((c for c in characters if c["id"] == character_id), None)


def character_of(snapshot: Mapping[str, object], character_id: str) -> CharacterRow:
    """The character ``character_id`` of a loaded catalog; ``character.missing`` without one."""
    found = find_character(snapshot, character_id)
    if found is None:
        raise Missing("character.missing", "no character {id}", id=character_id)
    return found
