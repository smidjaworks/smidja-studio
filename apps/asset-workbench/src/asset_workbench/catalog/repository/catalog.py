"""Reading and writing the catalog's tables.

One class over one ``Session``; the service opens the session (and its transaction)
and asks for what it needs. Every save takes a plain dict from the page, checks it
here -- the vocabulary, the foreign ids, the names -- and refuses with a code (an ``Invalid``,
a 400; a ``Missing``, a 404; an ``Exists``, a 409) rather than letting the database say it in
its own words.
"""

from __future__ import annotations

import json
from collections import defaultdict
from collections.abc import Callable, Iterable, Mapping
from typing import Any, TypedDict, cast

from pydantic import ValidationError
from sqlalchemy import delete
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, SQLModel, col, select

from sprite_workbench.web.errors import Exists, Invalid, Missing

from .. import family, seed, tag_rules, vocab
from ..db import (
    Animation,
    AnimType,
    Area,
    Asset,
    AssetType,
    Background,
    Character,
    CharacterBoard,
    CharacterItem,
    CharacterRef,
    CharacterRelation,
    CharacterReq,
    CharacterSound,
    GameInfo,
    ItemSlot,
    LayerPreset,
    LayerPresetLayer,
    Level,
    Scene,
    SceneCue,
    SceneLayer,
    SoundTake,
    StatusLog,
    TagRule,
    Template,
    TemplateAnim,
    Voice,
    VoiceLine,
    VoiceSample,
    VoiceTake,
)
from ..db.base import now
from ..db.character import VARIATION_NAME_MAX
from ..db.story import Act, Dialog, DialogLine, Quest, QuestRelation, QuestStep, QuestStepWho
from ..removal import Removal, removal
from ..rows import AreaRow
from .items import ItemFieldsSent, ItemRepository, item_row
from .mapper import link_fields, next_position, row
from .part import one_of
from .refs import checked_caption, checked_role, ref_key, ref_row
from .relations import RelationRepository
from .sound_takes import SoundTakeRepository
from .story import StoryRepository
from .tags import CATALOG_KINDS, Owner, OwnerKind, TagRepository
from .variations import VariationRepository, refused_of_variation
from .voices import VoiceRepository

# The catalog document's version, raised when an older app could not read what is written.
DUMP_VERSION = 1

# Every table in dependency order (a parent before its children): the order a restore inserts in.
TABLES: tuple[type[SQLModel], ...] = (
    AnimType,
    Template,
    TemplateAnim,
    Character,
    CharacterRef,
    CharacterBoard,
    CharacterRelation,
    CharacterReq,
    Area,
    LayerPreset,
    LayerPresetLayer,
    Background,
    Level,
    AssetType,
    Asset,
    ItemSlot,
    CharacterItem,
    Animation,
    Scene,
    SceneLayer,
    SceneCue,
    CharacterSound,
    StatusLog,
    GameInfo,
    Act,
    Quest,
    QuestStep,
    QuestStepWho,
    QuestRelation,
    Dialog,
    DialogLine,
    Voice,
    VoiceLine,
    VoiceTake,
    VoiceSample,
    SoundTake,
)

CHARACTER_FIELDS = (
    "name",
    "description",
    "role",
    "directions",
    "template_id",
    "variant_of",
    "variation_label",
    "standing_height",
    "artist",
    "license",
    "notes",
)
BACKGROUND_FIELDS = (
    "area_id",
    "name",
    "type",
    "depth",
    "w",
    "h",
    "tileable",
    "scroll",
    "variant",
    "status",
    "priority",
    "artist",
    "license",
    "notes",
)
ASSET_FIELDS = ("name", "type_id", "status", "priority", "w", "h", "artist", "license", "notes")
ANIMATION_FIELDS = (
    "status",
    "priority",
    "frames",
    "fps",
    "frame_w",
    "frame_h",
    "sheet_ref",
    "anim_name",
    "anim_ref",
    "notes",
)
SCENE_FIELDS = ("name", "status", "priority", "length_ms", "notes")
# A level's numbers: (smallest, largest) each may be.
LEVEL_LIMITS = {
    "w": (16, 65536),
    "h": (16, 65536),
    "view_w": (16, 8192),
    "view_h": (16, 8192),
    "tile": (4, 256),
    "actor_h": (4, 2048),
}
LEVEL_MAX_ITEMS = 2000
LEVEL_MAX_TILE_LAYERS = 16
# The memory a level may load, in MB, until the user sets another.
LEVEL_BUDGET_MB = 32
LEVEL_MAX_CELLS = 200_000
# What a tile layer's solid tiles are to the game: a wall, a floor stood on from above, or nothing.
TILE_COLLISIONS = ("solid", "one_way", "none")


def _ref_key_of(link: Mapping[str, object]) -> tuple[str, str, str | None]:
    """``ref_key`` of a gallery link as it is answered or sent."""
    project, set_id = link.get("project"), link.get("set_id")
    return ref_key(
        str(link.get("kind") or ""),
        str(link.get("ref") or ""),
        project if isinstance(project, str) else None,
        set_id if isinstance(set_id, str) else None,
    )


def _key_of_row(ref: CharacterRef) -> tuple[str, str, str | None]:
    """``ref_key`` of a picture as it is kept."""
    return ref_key(ref.kind, ref.ref, ref.project, ref.set_id)


def _name(data: dict, what: str) -> str:
    name = " ".join(str(data.get("name") or "").split())
    if not name:
        raise Invalid("catalog.no_name", "a {what} needs a name", what=what)
    return name


def _named(self_get, model, data: dict) -> dict:
    """A copy of ``data`` that keeps the saved name when an update does not send one."""
    data = dict(data)
    if data.get("id") and "name" not in data:
        data["name"] = self_get(model, data["id"], "item").name
    return data


def _entry_ref(value, what: str) -> str | None:
    """A library entry's id, or None when blank: what a slot's sheet and animation and a cue's track keep."""
    ref = str(value or "").strip()
    if len(ref) > 40:
        raise Invalid("catalog.not_entry_id", "{field} is a library entry id", field=what)
    return ref or None


# A voice line's name: a few words, what the game calls it by (greet, win, lose).
VOICE_MAX = 48


def _sound_fields(sound: dict) -> dict:
    """One sound as the table keeps it, refused when it is not one: an animation's or a voice
    line's (one of the two), a track, a frame from 0 and a gain in range."""
    anim_type_id = str(sound.get("anim_type_id") or "").strip() or None
    voice = " ".join(str(sound.get("voice") or "").split())[:VOICE_MAX] or None
    if (anim_type_id is None) == (voice is None):
        raise Invalid("catalog.sound_action", "a sound is an animation's or a voice line's")
    track_ref = _entry_ref(sound.get("track_ref"), "track_ref")
    if not track_ref:
        raise Invalid("catalog.sound_no_track", "a sound names a library track")
    try:
        frame = None if sound.get("frame") in (None, "") else int(sound["frame"])
        gain_db = float(sound.get("gain_db") or 0)
    except (TypeError, ValueError):
        raise Invalid(
            "catalog.sound_not_number", "a sound's frame is a whole number, its gain_db a number"
        ) from None
    if frame is not None and (frame < 0 or voice is not None):
        raise Invalid("catalog.sound_frame", "a sound starts on a frame of its animation, from 0")
    if not -60 <= gain_db <= 24:
        raise Invalid(
            "catalog.sound_gain_range",
            "a sound's gain_db is between {low} and {high}",
            low=-60,
            high=24,
        )
    return {
        "anim_type_id": anim_type_id,
        "voice": voice,
        "track_ref": track_ref,
        "frame": frame,
        "gain_db": gain_db,
    }


def _sound_row(sound: CharacterSound) -> dict:
    return {
        "id": sound.id,
        "anim_type_id": sound.anim_type_id,
        "voice": sound.voice,
        "track_ref": sound.track_ref,
        "frame": sound.frame,
        "gain_db": sound.gain_db,
    }


def _anim_name(value) -> str | None:
    """An animation's name on a sheet, or None when blank."""
    name = str(value or "").strip()
    if len(name) > 64:
        raise Invalid(
            "catalog.animation_name_too_long",
            "an animation's name is at most {max} characters",
            max=64,
        )
    return name or None


# A request body: whatever the page sends, checked field by field.
Sent = dict[str, Any]  # pyright: ignore[reportExplicitAny] -- a body takes anything


def _count(data: dict, key: str) -> int | None:
    """A whole number of at least 1, or None when left blank."""
    value = data.get(key)
    if value in (None, ""):
        return None
    try:
        number = int(value)
    except (TypeError, ValueError):
        raise Invalid("catalog.not_whole", "{field} must be a whole number", field=key) from None
    if number < 1:
        raise Invalid("catalog.below_one", "{field} must be at least 1", field=key)
    return number


def _slot_elsewhere(
    slot: Animation | None, field: str, entry_id: str, anim_name: str | None
) -> bool:
    """Whether the slot already points at another file, or another animation of the sheet."""
    if getattr(slot, field, None) not in (None, entry_id):
        return True
    return bool(
        anim_name
        and getattr(slot, field, None) == entry_id
        and getattr(slot, "anim_name", None) not in (None, anim_name)
    )


def _found_for(slot: Animation | None, found: Sent) -> Sent:
    """What the file says about itself, for what the slot leaves blank."""
    data = {
        key: found[key]
        for key in _FOUND_KEYS
        if found.get(key) and getattr(slot, key, None) is None
    }
    if found.get("source") and not getattr(slot, "source_kind", None):
        data["source"] = found["source"]
    return data


_FOUND_KEYS = ("frames", "fps", "frame_w", "frame_h")


def _scroll(value: str | float) -> float:
    try:
        scroll = float(value)
    except (TypeError, ValueError):
        raise Invalid("catalog.scroll_not_number", "scroll is a number") from None
    if not 0 <= scroll <= 4:
        raise Invalid("catalog.scroll_range", "scroll is between {low} and {high}", low=0, high=4)
    return scroll


def _check_background_fields(data: Sent) -> None:
    """Check and clean, in place, what a background is saved with."""
    if "type" in data:
        one_of(data["type"], vocab.BACKGROUND_TYPES, "type")
    if "status" in data:
        one_of(data["status"], vocab.STATUSES, "status")
    if "priority" in data:
        one_of(data["priority"], vocab.PRIORITIES, "priority")
    for key in ("w", "h"):
        if key in data:
            data[key] = _count(data, key)
    if "depth" in data:
        data["depth"] = int(data["depth"] or 0)
    if "tileable" in data:
        data["tileable"] = bool(data["tileable"])
    if data.get("scroll") is not None:
        data["scroll"] = _scroll(data["scroll"])


def _whole_between(raw: str | float, field: str, low: int, high: int) -> int:
    try:
        value = int(raw)
    except (TypeError, ValueError):
        raise Invalid("catalog.not_whole", "{field} must be a whole number", field=field) from None
    if not low <= value <= high:
        raise Invalid(
            "catalog.out_of_range",
            "{field} is between {low} and {high}",
            field=field,
            low=low,
            high=high,
        )
    return value


def _level_export(sent: Sent, doc: Sent) -> Sent:
    folder = str(sent.get("folder") or "").strip()
    if len(folder) > 1024:
        raise Invalid(
            "level.folder_too_long", "the game folder is at most {max} characters", max=1024
        )
    engine = str(sent.get("engine") or "").strip()
    return {
        "folder": folder,
        "engine": engine or (doc.get("export") or {}).get("engine") or "godot",
        "live": bool(sent.get("live")) and bool(folder),
    }


def _tile_cells(
    layer: Sent, tile: int
) -> tuple[int, dict[tuple[int, int], tuple[int, int]], list[tuple[int, int]]]:
    """A tile layer's tile size, painted cells and solid tiles, checked."""
    try:
        src = int(tile if layer.get("src") is None else layer["src"])
        cells = {(int(c[0]), int(c[1])): (int(c[2]), int(c[3])) for c in layer.get("cells") or []}
        solid = sorted({(int(t[0]), int(t[1])) for t in layer.get("solid") or []})
    except (TypeError, ValueError, IndexError):
        raise Invalid(
            "level.cells_malformed",
            "a tile layer's cells are [x, y, tile x, tile y] and its solid tiles [tile x, tile y], whole numbers",
        ) from None
    if not 1 <= src <= 1024:
        raise Invalid(
            "level.tile_size_range",
            "a tileset's tile is between {low} and {high} px",
            low=1,
            high=1024,
        )
    if any(min(*at, *t) < 0 or max(at) > 16383 or max(t) > 1023 for at, t in cells.items()):
        raise Invalid(
            "level.cell_range",
            "a cell is at 0 to {max_at} and names a tile at 0 to {max_tile}",
            max_at=16383,
            max_tile=1023,
        )
    return src, cells, solid


def _standing_height(data: Sent) -> int | None:
    """Blank clears it; the game's pixels are whole numbers, and 4096 is as tall as edit goes."""
    height = _count(data, "standing_height")
    if height is not None and height > 4096:
        raise Invalid(
            "catalog.standing_height_too_large",
            "standing_height must be at most {max}",
            max=4096,
        )
    return height


def _check_slot_fields(data: Sent) -> None:
    """Check and clean, in place, what an animation slot is saved with."""
    if "status" in data:
        one_of(data["status"], vocab.STATUSES, "status")
    if "priority" in data:
        one_of(data["priority"], vocab.PRIORITIES, "priority")
    for key in ("frames", "fps", "frame_w", "frame_h"):
        if key in data:
            data[key] = _count(data, key)
    for key in ("sheet_ref", "anim_ref"):
        if key in data:
            data[key] = _entry_ref(data[key], key)
    if "anim_name" in data:
        data["anim_name"] = _anim_name(data["anim_name"])


class CatalogRepository(
    StoryRepository,
    RelationRepository,
    ItemRepository,
    VariationRepository,
    VoiceRepository,
    SoundTakeRepository,
):
    def __init__(self, session: Session) -> None:
        self._s = session

    # ---- helpers ----------------------------------------------------------------

    def _flush(self, what: str, name: str = "") -> None:
        try:
            self._s.flush()
        except IntegrityError as error:
            self._s.rollback()
            if "UNIQUE" in str(error.orig):
                if name:
                    raise Invalid(
                        "catalog.name_taken",
                        "there is already a {what} named {name!r}",
                        what=what,
                        name=name,
                    ) from None
                raise Invalid("catalog.duplicate", "there is already a {what}", what=what) from None
            raise Invalid(
                "catalog.unsaveable",
                "that {what} cannot be saved: {reason}",
                what=what,
                reason=str(error.orig),
            ) from None

    def _apply(self, item: SQLModel, data: dict, fields) -> None:
        for field in fields:
            if field in data:
                setattr(item, field, data[field])
        if hasattr(item, "updated"):
            item.updated = now()

    def _tags(self, kind: OwnerKind, owner_id: str, tags: Iterable[str] | None) -> None:
        if tags is None:
            return
        TagRepository(self._s).set_tags(Owner(kind, owner_id), tags)

    def _log(self, kind: str, owner_id: str, label: str, before: str, after: str) -> None:
        if before != after:
            self._s.add(
                StatusLog(
                    owner_kind=kind,
                    owner_id=owner_id,
                    label=label[:160],
                    from_status=before,
                    to_status=after,
                )
            )

    # ---- reading everything --------------------------------------------------------

    def tags_by_owner(self) -> dict[tuple[str, str], list[str]]:
        """``{(kind, id): [tag names, sorted]}`` of the catalog's characters, backgrounds and
        assets."""
        found: dict[tuple[str, str], list[str]] = defaultdict(list)
        repo = TagRepository(self._s)
        for kind in CATALOG_KINDS:
            for owner_id, names in repo.tags_of(kind).items():
                found[(kind, owner_id)] = sorted(names)
        return found

    def load(self) -> dict:
        """Every table as plain data, ready for the coverage arithmetic and the page."""
        s = self._s
        tags = self.tags_by_owner()
        extras: dict[str, dict[str, str]] = defaultdict(dict)
        for req in s.exec(select(CharacterReq)).all():
            extras[req.character_id][req.anim_type_id] = req.mode
        references: dict[str, list[dict]] = defaultdict(list)
        for ref in s.exec(select(CharacterRef).order_by(col(CharacterRef.position))).all():
            references[ref.character_id].append(ref_row(ref, self._sets))
        boards: dict[str, list[dict]] = defaultdict(list)
        for board in s.exec(select(CharacterBoard).order_by(col(CharacterBoard.position))).all():
            boards[board.character_id].append(
                {
                    "project": board.project,
                    "board_id": board.board_id,
                    "item_ids": json.loads(board.item_ids),
                }
            )
        sounds: dict[str, list[dict]] = defaultdict(list)
        for sound in s.exec(select(CharacterSound).order_by(col(CharacterSound.position))).all():
            sounds[sound.character_id].append(_sound_row(sound))
        template_ids: dict[str, list[str]] = defaultdict(list)
        for link in s.exec(select(TemplateAnim)).all():
            template_ids[link.template_id].append(link.anim_type_id)
        layers: dict[str, list[dict]] = defaultdict(list)
        for layer in s.exec(
            select(LayerPresetLayer).order_by(col(LayerPresetLayer.position))
        ).all():
            layers[layer.preset_id].append(row(layer))
        characters = s.exec(select(Character).order_by(col(Character.name))).all()
        own = {c.id: c.standing_height for c in characters}
        names = {c.id: c.name for c in characters}
        items = self.items_by_character()
        # A variation without a height of its own stands as tall as its original.
        heights = {c.id: c.standing_height or own.get(c.variant_of) for c in characters}
        return {
            "anim_types": [
                row(a)
                for a in s.exec(
                    select(AnimType).order_by(col(AnimType.position), col(AnimType.name))
                ).all()
            ],
            "templates": [
                row(t, anim_type_ids=template_ids[t.id])
                for t in s.exec(select(Template).order_by(col(Template.name))).all()
            ],
            "characters": [
                row(
                    c,
                    "portrait",
                    self._sets,
                    tags=tags[("character", c.id)],
                    extras=dict(extras[c.id]),
                    references=references[c.id],
                    boards=boards[c.id],
                    sounds=sounds[c.id],
                    effective_height=heights.get(c.id),
                    items=items[c.id],
                    full_name=family.full_name(c.name, names.get(c.variant_of or "")),
                )
                for c in characters
            ],
            "animations": [row(a, "source", self._sets) for a in s.exec(select(Animation)).all()],
            "scenes": self._scenes(),
            "areas": [
                row(a)
                for a in s.exec(select(Area).order_by(col(Area.position), col(Area.name))).all()
            ],
            "backgrounds": [
                row(b, "source", self._sets, tags=tags[("background", b.id)])
                for b in s.exec(
                    select(Background).order_by(col(Background.depth), col(Background.name))
                ).all()
            ],
            "layer_presets": [
                row(p, layers=layers[p.id])
                for p in s.exec(select(LayerPreset).order_by(col(LayerPreset.name))).all()
            ],
            "levels": [self._level_row(level) for level in s.exec(select(Level)).all()],
            **self.story_rows(),
            "asset_types": [
                row(t)
                for t in s.exec(
                    select(AssetType).order_by(col(AssetType.position), col(AssetType.name))
                ).all()
            ],
            "tag_rules": self.tag_rules(),
            "assets": [
                item_row(a, tags=tags[("asset", a.id)], sets=self._sets)
                for a in s.exec(select(Asset).order_by(col(Asset.name))).all()
            ],
            "item_slots": self.item_slot_rows(),
            "item_type_id": seed.item_type_id(),
            "game": self.game(),
            "character_relations": self.relation_rows(),
        }

    def game(self) -> dict:
        """How the game is seen; nothing set reads as null."""
        info = self._s.get(GameInfo, 1)
        return {"view": info.view if info else None}

    def save_game(self, data: dict) -> dict:
        """Sets what was sent of the game's own facts (its view; null forgets it)."""
        info = self._s.get(GameInfo, 1) or GameInfo(id=1)
        if "view" in data:
            view = data["view"]
            if view is not None and view not in vocab.VIEWS:
                raise Invalid(
                    "catalog.view_unknown",
                    "the view must be one of {allowed}",
                    allowed=", ".join(vocab.VIEWS),
                )
            info.view = view
        self._s.add(info)
        self._flush("game")
        return {"view": info.view}

    def is_empty(self) -> bool:
        """True while nothing has been added: only the seeded lists exist."""
        for model in (Character, Area, Background, Asset, Animation, Scene):
            if self._s.exec(select(model).limit(1)).first() is not None:
                return False
        return True

    # ---- animation types and templates -----------------------------------------------

    def anim_type_names(self) -> list[str]:
        """The animation types' names, in the order they are listed."""
        stmt = select(AnimType.name).order_by(col(AnimType.position), col(AnimType.name))
        return list(self._s.exec(stmt).all())

    def save_anim_type(self, data: dict) -> dict:
        data = _named(self._get, AnimType, data)
        name = _name(data, "animation type")
        item = (
            self._get(AnimType, data["id"], "animation type")
            if data.get("id")
            else AnimType(name=name, category="movement")
        )
        if not data.get("id"):
            item.position = next_position(self._s.exec(select(AnimType)).all())
        item.name = name
        if "category" in data or not data.get("id"):
            item.category = one_of(
                data.get("category", item.category), vocab.ANIM_CATEGORIES, "category"
            )
        if "loops" in data:
            item.loops = bool(data["loops"])
        for key in ("frames", "fps"):
            if key in data:
                setattr(item, key, _count(data, key))
        self._s.add(item)
        self._flush("animation type", name)
        return row(item)

    def remove_anim_type(self, anim_type_id: str) -> None:
        self._s.delete(self._get(AnimType, anim_type_id, "animation type"))
        self._flush("animation type")

    def reorder_anim_types(self, ids: list[str]) -> None:
        known = {a.id: a for a in self._s.exec(select(AnimType)).all()}
        if set(ids) != set(known):
            raise Invalid(
                "catalog.order_incomplete", "the order must name every animation type once"
            )
        for position, anim_id in enumerate(ids):
            known[anim_id].position = position

    def save_template(self, data: dict) -> dict:
        data = _named(self._get, Template, data)
        name = _name(data, "template")
        item = (
            self._get(Template, data["id"], "template") if data.get("id") else Template(name=name)
        )
        item.name = name
        if "notes" in data:
            item.notes = str(data["notes"] or "")
        self._s.add(item)
        self._flush("template", name)
        if "anim_type_ids" in data:
            wanted = list(dict.fromkeys(data["anim_type_ids"] or []))
            for anim_id in wanted:
                self._get(AnimType, anim_id, "animation type")
            self._s.exec(delete(TemplateAnim).where(col(TemplateAnim.template_id) == item.id))
            for anim_id in wanted:
                self._s.add(TemplateAnim(template_id=item.id, anim_type_id=anim_id))
            self._flush("template")
        return {"id": item.id}

    def remove_template(self, template_id: str) -> None:
        self._s.delete(self._get(Template, template_id, "template"))
        self._flush("template")

    # ---- characters -----------------------------------------------------------------

    def _check_character(self, data: dict, item: Character) -> None:
        if "role" in data:
            one_of(data["role"], vocab.ROLES, "role")
        if "directions" in data:
            data["directions"] = int(data["directions"])
            one_of(data["directions"], vocab.DIRECTION_COUNTS, "directions")
        if "standing_height" in data:
            data["standing_height"] = _standing_height(data)
        if data.get("template_id"):
            self._get(Template, data["template_id"], "template")
        if data.get("variant_of"):
            self._check_variant_of(data["variant_of"], item)
        if "variation_label" in data:
            label = " ".join(str(data["variation_label"] or "").split())
            data["variation_label"] = label[:VARIATION_NAME_MAX] or None

    def _check_variant_of(self, parent_id: str, item: Character) -> None:
        parent = self._get(Character, parent_id, "character")
        if parent.id == item.id:
            raise Invalid(
                "catalog.variation_of_itself", "a character cannot be a variation of itself"
            )
        if parent.variant_of:
            raise refused_of_variation()
        if item.id and self.variations_of(item.id):
            raise Invalid(
                "catalog.variation_has_variations",
                "{name} has variations of its own, so it cannot be one",
                name=item.name,
            )

    def save_character(self, data: dict) -> dict:
        creating = not data.get("id")
        data = _named(self._get, Character, data)
        item = (
            Character(name=_name(data, "character"))
            if creating
            else self._get(Character, data["id"], "character")
        )
        data["name"] = _name(data, "character")
        if creating and "template_id" not in data:
            data["template_id"] = None
        held = cast(Character, item)
        family = data.get("variant_of", held.variant_of) or None
        # A variation shares its base's role, directions and template.
        self.shared_from_base(data, family)
        self._check_character(data, item)
        # Checked when the name or the family changes, so a pair named alike before the check
        # was kept can still be saved.
        if creating or data["name"] != held.name or family != held.variant_of:
            self.refuse_name_taken(data["name"], family, held.id)
        was_named = held.name
        self._apply(item, data, CHARACTER_FIELDS)
        if "portrait" in data:
            self._set_link(item, "portrait", data["portrait"])
        self._s.add(item)
        self._flush("character", item.name)
        self._sets.repo.claim(cast(Character, item).portrait_set, item.id)
        if not cast(Character, item).variant_of:
            self.share_with_variations(cast(Character, item))
        if not creating and was_named != data["name"]:
            self.rename_speaker(data["id"], data["name"])
        self._tags("character", item.id, data.get("tags"))
        if data.get("references") is not None:
            self._set_references(item.id, data["references"])
        if data.get("boards") is not None:
            self._set_boards(item.id, data["boards"])
        if data.get("sounds") is not None:
            self._set_sounds(item.id, data["sounds"])
        return {"id": item.id}

    def _set_sounds(self, character_id: str, sounds: list) -> None:
        """Replace a character's sounds, kept in the order sent."""
        self._s.exec(delete(CharacterSound).where(col(CharacterSound.character_id) == character_id))
        for position, sound in enumerate(sounds):
            fields = _sound_fields(sound)
            if fields["anim_type_id"]:
                self._get(AnimType, fields["anim_type_id"], "animation type")
            self._s.add(CharacterSound(character_id=character_id, position=position, **fields))
        self._s.flush()

    def anim_types_by_id(self) -> dict[str, str]:
        """The animation types' names, by their ids."""
        return {each.id: each.name for each in self._s.exec(select(AnimType)).all()}

    def add_sound(self, character_id: str, sound: dict[str, object]) -> None:
        """One more sound after those a character makes; one it makes on that action already only
        moves to the frame given."""
        fields = _sound_fields(sound)
        if fields["anim_type_id"]:
            self._get(AnimType, fields["anim_type_id"], "animation type")
        held = self._sounds_like(character_id, fields)
        if held:
            held[0].frame = fields["frame"]
            self._s.add(held[0])
        else:
            rows = select(CharacterSound).where(CharacterSound.character_id == character_id)
            position = next_position(self._s.exec(rows).all())
            self._s.add(CharacterSound(character_id=character_id, position=position, **fields))
        self._s.flush()

    def let_go_of_sound(self, character_id: str, sound: dict[str, object]) -> None:
        """Take a sound off one action of a character; its track stays."""
        for held in self._sounds_like(character_id, _sound_fields(sound)):
            self._s.delete(held)
        self._s.flush()

    def _sounds_like(self, character_id: str, fields: Mapping[str, object]) -> list[CharacterSound]:
        rows = self._s.exec(
            select(CharacterSound).where(
                CharacterSound.character_id == character_id,
                CharacterSound.track_ref == fields["track_ref"],
            )
        ).all()
        action = (fields["anim_type_id"], fields["voice"])
        return [row for row in rows if (row.anim_type_id, row.voice) == action]

    def _set_boards(self, character_id: str, links: list) -> None:
        """Replace the boards a character came from, kept in the order sent; the same board
        twice keeps the first."""
        self._s.exec(delete(CharacterBoard).where(col(CharacterBoard.character_id) == character_id))
        seen = set()
        for link in links:
            key = (link["project"], link["board_id"])
            if key in seen:
                continue
            seen.add(key)
            self._s.add(
                CharacterBoard(
                    character_id=character_id,
                    position=len(seen) - 1,
                    project=link["project"],
                    board_id=link["board_id"],
                    item_ids=json.dumps(list(dict.fromkeys(link.get("item_ids") or []))),
                )
            )
        self._s.flush()

    def _boards_of(self, character_id: str) -> list[CharacterBoard]:
        return list(
            self._s.exec(
                select(CharacterBoard)
                .where(col(CharacterBoard.character_id) == character_id)
                .order_by(col(CharacterBoard.position))
            ).all()
        )

    def add_board(self, character_id: str, link: Mapping[str, object]) -> int:
        """Link one board after those a character came from; one it has already stays as it is.
        Answers how many were added."""
        self._get(Character, character_id, "character")
        have = self._boards_of(character_id)
        project, board_id = str(link["project"]), str(link["board_id"])
        if any((b.project, b.board_id) == (project, board_id) for b in have):
            return 0
        item_ids = cast("list[str]", link.get("item_ids") or [])
        self._s.add(
            CharacterBoard(
                character_id=character_id,
                position=next_position(have),
                project=project,
                board_id=board_id,
                item_ids=json.dumps(list(dict.fromkeys(item_ids))),
            )
        )
        self._s.flush()
        return 1

    def remove_board(self, character_id: str, project: str, board_id: str) -> int:
        """Unlink one board from a character, the others as they are. Answers how many went:
        none when it was not linked any more."""
        self._get(Character, character_id, "character")
        gone = [
            b
            for b in self._boards_of(character_id)
            if (b.project, b.board_id) == (project, board_id)
        ]
        for board in gone:
            self._s.delete(board)
        self._s.flush()
        return len(gone)

    def _refs_of(self, character_id: str) -> list[CharacterRef]:
        return list(
            self._s.exec(
                select(CharacterRef)
                .where(col(CharacterRef.character_id) == character_id)
                .order_by(col(CharacterRef.position))
            ).all()
        )

    def _set_references(self, character_id: str, links: list) -> None:
        """Replace a character's gallery, kept in the order sent. A link that does not say its
        role or caption keeps the one it had (a save that only drops a picture leaves the rest
        as they are); a new one is a reference with no caption."""
        had = {_key_of_row(r): r for r in self._refs_of(character_id)}
        self._s.exec(delete(CharacterRef).where(col(CharacterRef.character_id) == character_id))
        seen: set[tuple[str, str, str | None]] = set()
        for position, link in enumerate(links):
            ref = self._new_ref(character_id, position, link)
            key = _key_of_row(ref)
            # One set sent by its id and again by its name is one picture.
            if key in seen:
                continue
            seen.add(key)
            old = had.get(key)
            if old is not None:
                ref.role = ref.role if link.get("role") else old.role
                ref.caption = ref.caption if link.get("caption") is not None else old.caption
            self._put_ref(ref)
        self._s.flush()

    def _new_ref(
        self, character_id: str, position: int, link: Mapping[str, object]
    ) -> CharacterRef:
        """A link sent, checked, as a row of the gallery that is not kept yet; one that does not
        say its role or caption is a reference with no caption."""
        fields = link_fields(link, "ref", self._sets)
        if fields["ref_kind"] is None:
            raise Invalid("catalog.reference_empty", "a reference is a link, not empty")
        return CharacterRef(
            character_id=character_id,
            position=position,
            kind=cast(str, fields["ref_kind"]),
            ref=cast(str, fields["ref_ref"]) or "",  # never empty: the link has a kind
            project=cast("str | None", fields["ref_project"]),
            set_id=cast("str | None", fields["ref_set"]),
            version=cast("int | None", fields["ref_version"]),
            role=checked_role(str(link.get("role") or vocab.DRAWN_FROM)),
            caption=checked_caption(str(link.get("caption") or "")),
        )

    def _put_ref(self, ref: CharacterRef) -> None:
        self._s.add(ref)
        self._sets.repo.claim(ref.set_id, ref.character_id)

    def update_refs(
        self, character_id: str, ids: list[str], role: str | None, caption: str | None
    ) -> int:
        """Set the role and or the caption of some of a character's pictures, by their ids.
        Answers how many changed; an id that is not one of its pictures changes nothing."""
        self._get(Character, character_id, "character")
        mine = {r.id: r for r in self._refs_of(character_id)}
        missing = [one for one in ids if one not in mine]
        if missing:
            raise Missing(
                "catalog.reference_missing",
                "{name} has no picture {id} in its gallery",
                name=cast(Character, self._s.get(Character, character_id)).name,
                id=missing[0],
            )
        changed = 0
        for one in dict.fromkeys(ids):
            ref = mine[one]
            new_role = checked_role(role) if role is not None else ref.role
            new_caption = checked_caption(caption) if caption is not None else ref.caption
            if (new_role, new_caption) != (ref.role, ref.caption):
                ref.role, ref.caption = new_role, new_caption
                self._s.add(ref)
                changed += 1
        self._s.flush()
        return changed

    def add_references(self, character_id: str, links: list[dict]) -> int:
        """Put ``links`` after the pictures a character is drawn from; one it has already stays
        where it is. Only the new ones are written, so the others keep their ids, and one whose
        frame set was removed since does not refuse them. Answers how many were added."""
        self._get(Character, character_id, "character")
        have = self._refs_of(character_id)
        seen = {_key_of_row(r) for r in have}
        first = next_position(have)
        added = 0
        for link in links:
            if _ref_key_of(link) in seen:
                continue
            ref = self._new_ref(character_id, first + added, link)
            # A set named by its folder and name is the one it has by its id.
            if _key_of_row(ref) in seen:
                continue
            seen.add(_key_of_row(ref))
            self._put_ref(ref)
            added += 1
        self._s.flush()
        return added

    def remove_refs(self, character_id: str, ids: list[str]) -> int:
        """Take some pictures out of a character's gallery, by their ids, the others as they are.
        Answers how many went; one that is not there any more is passed over."""
        self._get(Character, character_id, "character")
        gone = [r for r in self._refs_of(character_id) if r.id in set(ids)]
        for ref in gone:
            self._s.delete(ref)
        self._s.flush()
        return len(gone)

    def removal(self, kind: str, item_id: str) -> Removal:
        """What removing a character or an area takes with it (``catalog/removal.py``)."""
        return removal(self._s, kind, item_id)

    def remove_character(self, character_id: str) -> None:
        self._s.delete(self._get(Character, character_id, "character"))
        self._flush("character")
        TagRepository(self._s).prune()

    def apply_template(
        self, character_id: str, template_id: str | None, clear_overrides: bool
    ) -> None:
        character = self._get(Character, character_id, "character")
        assert isinstance(character, Character)
        if template_id:
            self._get(Template, template_id, "template")
        # A family shares one template: a variation's is set on its base, and so on every one.
        base = self._s.get(Character, character.variant_of) if character.variant_of else None
        holder = base or character
        holder.template_id = template_id or None
        holder.updated = now()
        self._s.add(holder)
        self.share_with_variations(holder)
        if clear_overrides:
            self._s.exec(delete(CharacterReq).where(col(CharacterReq.character_id) == character_id))

    def set_requirement(self, character_id: str, anim_type_id: str, mode: str) -> None:
        """``add`` or ``remove`` an animation against the template; ``default`` goes back to what it says."""
        self._get(Character, character_id, "character")
        self._get(AnimType, anim_type_id, "animation type")
        one_of(mode, ("add", "remove", "default"), "mode")
        existing = self._s.get(CharacterReq, (character_id, anim_type_id))
        if mode == "default":
            if existing is not None:
                self._s.delete(existing)
        elif existing is not None:
            existing.mode = mode
        else:
            self._s.add(
                CharacterReq(character_id=character_id, anim_type_id=anim_type_id, mode=mode)
            )

    # ---- animations (the slots) ------------------------------------------------------

    def _owner_label(self, animation: Animation) -> str:
        anim = self._s.get(AnimType, animation.anim_type_id)
        owner = (
            self._s.get(Character, animation.character_id)
            if animation.character_id
            else self._s.get(Asset, animation.asset_id)
        )
        name = owner.name if owner else "?"
        if isinstance(owner, Character) and owner.variant_of:
            base = self._s.get(Character, owner.variant_of)
            name = family.full_name(name, base.name if base else None)
        parts = [name, anim.name if anim else "?"]
        if animation.direction:
            parts.append(animation.direction)
        return " · ".join(parts)

    def _slot_for(self, data: Sent) -> Animation:
        """The slot named by (owner, animation type, direction); a new planned one if none."""
        character_id, asset_id = data.get("character_id"), data.get("asset_id")
        if bool(character_id) == bool(asset_id):
            raise Invalid(
                "catalog.animation_owner", "an animation belongs to a character or an asset"
            )
        self._get(AnimType, data.get("anim_type_id") or "", "animation type")
        direction = data.get("direction") or ""
        if direction and direction not in vocab.ALL_DIRECTIONS:
            raise Invalid("catalog.unknown_direction", "unknown direction")
        if character_id:
            self._check_direction(character_id, direction)
            owner = Animation.character_id == character_id
        else:
            self._get(Asset, cast("str", asset_id), "asset")
            owner = Animation.asset_id == asset_id
        item = self._s.exec(
            select(Animation).where(
                owner,
                Animation.anim_type_id == data["anim_type_id"],
                Animation.direction == direction,
            )
        ).first()
        if item is None:
            item = Animation(
                character_id=character_id or None,
                asset_id=asset_id or None,
                anim_type_id=data["anim_type_id"],
                direction=direction,
                status="planned",
            )
        return item

    def _check_direction(self, character_id: str, direction: str) -> None:
        character = self._get(Character, character_id, "character")
        if direction not in vocab.directions_of(character.directions) and direction:
            raise Invalid(
                "catalog.not_a_direction",
                "{name} has {count} directions; {direction!r} is not one",
                name=character.name,
                count=character.directions,
                direction=direction,
            )

    def save_animation(self, data: dict) -> dict:
        """Create or update one slot; found by id, or by (owner, animation type, direction)."""
        data = dict(data)
        _check_slot_fields(data)
        if data.get("id"):
            item = self._get(Animation, data["id"], "animation")
        else:
            item = self._slot_for(data)
        before = item.status if item in self._s else "missing"
        self._apply(item, data, ANIMATION_FIELDS)
        self._link_source(item, data)
        self._s.add(item)
        self._flush("animation")
        self._log("animation", item.id, self._owner_label(item), before, item.status)
        self._sets.repo.claim(item.source_set, item.character_id)
        return row(item, "source", self._sets)

    def save_animations(self, data: dict, directions: list[str]) -> list[dict]:
        """The same change for several directions at once (a whole cell)."""
        return [self.save_animation({**data, "direction": direction}) for direction in directions]

    def _built_from(self, same_project, set_name: str) -> list[Animation]:
        """The slots whose source is the frame set ``set_name`` of the project ``same_project``
        names: by the set's id, or by its name and folder (a link the game's sets do not hold)."""
        ids = [
            held.id
            for held in self._sets.repo.live()
            if held.name == set_name and same_project(self._sets.holder(held) or "")
        ]
        by_id = (
            self._s.exec(select(Animation).where(col(Animation.source_set).in_(ids))).all()
            if ids
            else []
        )
        by_name = self._s.exec(
            select(Animation).where(
                Animation.source_kind == "frameset",
                Animation.source_ref == set_name,
                col(Animation.source_set).is_(None),
            )
        ).all()
        named = [s for s in by_name if s.source_project and same_project(s.source_project)]
        return [*by_id, *named]

    def rename_frameset(self, same_project: Callable[[str], bool], set_name: str, to: str) -> int:
        """A frame set renamed: every link to it by name (a portrait, a reference, an animation's,
        a scene's, a background's or an asset's source) names ``to``. A link by id names the set
        whatever it is called, and is left. ``same_project(path)`` says whether a link's project
        folder is the set's. Answers how many links changed."""
        columns = (
            (Character, "portrait"),
            (Animation, "source"),
            (Scene, "source"),
            (Background, "source"),
            (Asset, "source"),
        )
        changed = 0
        for model, field in columns:
            kind, ref = getattr(model, f"{field}_kind"), getattr(model, f"{field}_ref")
            by_id = col(getattr(model, f"{field}_set"))
            for item in self._s.exec(
                select(model).where(kind == "frameset", ref == set_name, by_id.is_(None))
            ):
                project = getattr(item, f"{field}_project")
                if project and same_project(project):
                    setattr(item, f"{field}_ref", to)
                    self._s.add(item)
                    changed += 1
        refs = self._s.exec(
            select(CharacterRef).where(
                CharacterRef.kind == "frameset",
                CharacterRef.ref == set_name,
                col(CharacterRef.set_id).is_(None),
            )
        ).all()
        for link in refs:
            if link.project and same_project(link.project):
                link.ref = to
                self._s.add(link)
                changed += 1
        self._s.flush()
        return changed

    def fill_files(
        self, same_project, set_name: str, field: str, entry_id: str, anim_name: str | None = None
    ) -> list[str]:
        """A pack save or an animation's preview of a frame set: every slot whose source is that
        set, and whose ``field`` (``sheet_ref`` or ``anim_ref``) is still empty, now points at the
        new entry. A preview of the sheet animation ``anim_name`` only fills the slots that are
        that animation. A link someone set stays; the status is not touched.
        ``same_project(path)`` says whether a slot's project folder is the one saved in. Answers
        the slots it filled."""
        one_of(field, ("sheet_ref", "anim_ref"), "field")
        filled = []
        for slot in self._built_from(same_project, set_name):
            if getattr(slot, field) or (anim_name is not None and slot.anim_name != anim_name):
                continue
            setattr(slot, field, entry_id)
            slot.updated = now()
            filled.append(slot.id)
        self._s.flush()
        return filled

    def name_animation(
        self,
        same_project,
        set_name: str,
        sheet_id: str | None,
        name: str,
        previous: str | None = None,
    ) -> list[str]:
        """An animation stored on a frame set's sheet as ``name`` (renamed from ``previous``).

        The set's slots that name ``previous`` follow the rename. Its slots that name no animation
        yet, of the anim type called the same (``idle`` for an idle slot), become it, with the
        sheet when they have none; a set that feeds one anim type only (its directions) names those
        slots whatever the animation is called. A link someone set to another sheet stays. Answers the slots it named."""
        named = []
        kinds = {a.id: a.name.strip().lower() for a in self._s.exec(select(AnimType)).all()}
        built = self._built_from(same_project, set_name)
        one_type = len({slot.anim_type_id for slot in built}) == 1
        for slot in built:
            if sheet_id and slot.sheet_ref not in (None, sheet_id):
                continue
            if previous and previous != name and slot.anim_name == previous:
                slot.anim_name = name
            elif not slot.anim_name and (
                one_type or kinds.get(slot.anim_type_id) == name.strip().lower()
            ):
                slot.anim_name = name
                slot.sheet_ref = slot.sheet_ref or sheet_id
            else:
                continue
            slot.updated = now()
            named.append(slot.id)
        self._s.flush()
        return named

    def assign(
        self,
        owner: dict,
        anim_type_id: str,
        directions: list[str],
        field: str,
        entry_id: str,
        found: dict,
        *,
        replace: bool = False,
        anim_name: str | None = None,
    ) -> list[dict]:
        """A real file as an anim type's sheet or animation, for each direction named. A sheet
        comes with ``anim_name``, which of its animations the slot is: the two are its one link.

        ``owner`` is ``{"character_id"}`` or ``{"asset_id"}``. A character that does not require
        the anim type is made to (an ``add`` against its template); a slot that is missing is
        made. ``found`` is what the file says about itself (``frames``, ``fps``, ``frame_w``,
        ``frame_h``, ``source``): it fills what a slot leaves blank and never replaces what it
        has. A slot that already points at another file, or at another animation of the same
        sheet, is refused (a 409) unless ``replace``; a new link drops the old one's preview
        file. The status is not moved.
        """
        one_of(field, ("sheet_ref", "anim_ref"), "field")
        anim_name = _anim_name(anim_name) if field == "sheet_ref" else None
        self._get(AnimType, anim_type_id, "animation type")
        directions = list(dict.fromkeys(directions or [""]))
        character_id = owner.get("character_id")
        if character_id:
            self._require(self._get(Character, character_id, "character"), anim_type_id)
            where = Animation.character_id == character_id
        else:
            self._get(Asset, owner.get("asset_id") or "", "asset")
            where = Animation.asset_id == owner["asset_id"]
        existing = {
            a.direction: a
            for a in self._s.exec(
                select(Animation).where(where, Animation.anim_type_id == anim_type_id)
            ).all()
        }

        taken = [
            d or "the slot"
            for d in directions
            if _slot_elsewhere(existing.get(d), field, entry_id, anim_name)
        ]
        if taken and not replace:
            what = "sheet" if field == "sheet_ref" else "animation"
            said = (
                "{slots} already points at another {what}"
                if len(taken) == 1
                else "{slots} already point at another {what}"
            )
            raise Exists(
                "catalog.slot_taken", said, slots=", ".join(taken), count=len(taken), what=what
            )
        saved = []
        for direction in directions:
            slot = existing.get(direction)
            data = {**owner, "anim_type_id": anim_type_id, "direction": direction, field: entry_id}
            if anim_name:
                data["anim_name"] = anim_name
                if slot is not None and (slot.sheet_ref, slot.anim_name) != (entry_id, anim_name):
                    data["anim_ref"] = None
            data.update(_found_for(slot, found))
            saved.append(self.save_animation(data))
        return saved

    def _require(self, character: Character, anim_type_id: str) -> None:
        """Make sure the character requires the anim type, adding it against its template if not."""
        req = self._s.get(CharacterReq, (character.id, anim_type_id))
        in_template = (
            character.template_id is not None
            and self._s.get(TemplateAnim, (character.template_id, anim_type_id)) is not None
        )
        if req is not None and req.mode == "remove":
            self._s.delete(req)
            if not in_template:
                self._s.add(
                    CharacterReq(character_id=character.id, anim_type_id=anim_type_id, mode="add")
                )
        elif req is None and not in_template:
            self._s.add(
                CharacterReq(character_id=character.id, anim_type_id=anim_type_id, mode="add")
            )
        self._s.flush()

    def remove_animation(self, animation_id: str) -> None:
        item = self._get(Animation, animation_id, "animation")
        self._log("animation", item.id, self._owner_label(item), item.status, "missing")
        self._s.delete(item)

    # ---- scenes ---------------------------------------------------------------------

    def _scenes(self) -> list[dict]:
        layers: dict[str, list[dict]] = defaultdict(list)
        for layer in self._s.exec(select(SceneLayer).order_by(col(SceneLayer.position))).all():
            layers[layer.scene_id].append(row(layer))
        cues: dict[str, list[dict]] = defaultdict(list)
        for cue in self._s.exec(
            select(SceneCue).order_by(col(SceneCue.at_ms), col(SceneCue.position))
        ).all():
            cues[cue.scene_id].append(row(cue))
        return [
            row(s, "source", self._sets, layers=layers[s.id], cues=cues[s.id])
            for s in self._s.exec(select(Scene).order_by(col(Scene.name))).all()
        ]

    def _scene_row(self, scene: Scene) -> dict:
        return next(s for s in self._scenes() if s["id"] == scene.id)

    def _new_scene(self, data: Sent) -> Scene:
        character_id, asset_id = data.get("character_id"), data.get("asset_id")
        if bool(character_id) == bool(asset_id):
            raise Invalid("catalog.scene_owner", "a scene belongs to a character or an asset")
        if character_id:
            self._get(Character, character_id, "character")
        else:
            self._get(Asset, cast("str", asset_id), "asset")
        return Scene(
            character_id=character_id or None, asset_id=asset_id or None, name=data["name"]
        )

    def _link_source(self, item: SQLModel, data: Sent) -> None:
        if "source" in data:
            self._set_link(item, "source", data["source"])

    def save_scene(self, data: dict) -> dict:
        """Create or update a scene; sending ``layers`` or ``cues`` replaces that list, leaving it out keeps it."""
        creating = not data.get("id")
        data = _named(self._get, Scene, data)
        data["name"] = _name(data, "scene")
        item = self._new_scene(data) if creating else self._get(Scene, data["id"], "scene")
        for field, allowed in (("status", vocab.STATUSES), ("priority", vocab.PRIORITIES)):
            if field in data:
                one_of(data[field], allowed, field)
        if "length_ms" in data:
            data["length_ms"] = _count(data, "length_ms")
        before = "missing" if creating else item.status
        self._apply(item, data, SCENE_FIELDS)
        self._link_source(item, data)
        self._s.add(item)
        self._flush("scene", item.name)
        if data.get("layers") is not None:
            self._set_layers(item.id, data["layers"])
        if data.get("cues") is not None:
            self._set_cues(item.id, data["cues"])
        self._log("scene", item.id, item.name, before, item.status)
        return self._scene_row(item)

    def _set_layers(self, scene_id: str, layers: list) -> None:
        self._s.exec(delete(SceneLayer).where(col(SceneLayer.scene_id) == scene_id))
        for position, layer in enumerate(layers):
            animation_id = layer.get("animation_id") or None
            label = " ".join(str(layer.get("label") or "").split())[:64]
            if animation_id:
                self._get(Animation, animation_id, "animation")
            elif not label:
                raise Invalid("catalog.scene_layer_empty", "a scene layer is a slot or has a label")
            self._s.add(
                SceneLayer(
                    scene_id=scene_id, position=position, animation_id=animation_id, label=label
                )
            )
        self._s.flush()

    def _set_cues(self, scene_id: str, cues: list) -> None:
        self._s.exec(delete(SceneCue).where(col(SceneCue.scene_id) == scene_id))
        for position, cue in enumerate(cues):
            track_ref = _entry_ref(cue.get("track_ref"), "track_ref")
            label = " ".join(str(cue.get("label") or "").split())[:128]
            if not track_ref and not label:
                raise Invalid("catalog.cue_empty", "a sound cue names a track or has a label")
            try:
                at_ms = int(cue.get("at_ms") or 0)
                gain_db = float(cue.get("gain_db") or 0)
                frame = None if cue.get("frame") in (None, "") else int(cue["frame"])
            except (TypeError, ValueError):
                raise Invalid(
                    "catalog.cue_not_number",
                    "a cue's at_ms and frame are whole numbers, its gain_db a number",
                ) from None
            if at_ms < 0 or (frame is not None and frame < 0):
                raise Invalid("catalog.cue_before_start", "a cue starts at 0 ms or later")
            if not -60 <= gain_db <= 24:
                raise Invalid(
                    "catalog.cue_gain_range",
                    "a cue's gain_db is between {low} and {high}",
                    low=-60,
                    high=24,
                )
            self._s.add(
                SceneCue(
                    scene_id=scene_id,
                    position=position,
                    track_ref=track_ref,
                    label=label,
                    at_ms=at_ms,
                    frame=frame,
                    gain_db=gain_db,
                )
            )
        self._s.flush()

    def remove_scene(self, scene_id: str) -> None:
        item = self._get(Scene, scene_id, "scene")
        self._log("scene", item.id, item.name, item.status, "missing")
        self._s.delete(item)
        self._flush("scene")

    # ---- areas, presets, backgrounds ---------------------------------------------------

    def save_area(self, data: dict) -> dict:
        data = _named(self._get, Area, data)
        name = _name(data, "area")
        item = (
            self._get(Area, data["id"], "area")
            if data.get("id")
            else Area(name=name, position=next_position(self._s.exec(select(Area)).all()))
        )
        old = cast(Area, item).name
        item.name = name
        if "kind" in data:
            item.kind = one_of(data["kind"], vocab.AREA_KINDS, "kind")
        if "notes" in data:
            item.notes = str(data["notes"] or "")
        self._s.add(item)
        self._flush("area", name)
        if old != name:
            self.rename_background(old, name)
        return row(item)

    def remove_area(self, area_id: str) -> None:
        self._s.delete(self._get(Area, area_id, "area"))
        self._flush("area")
        # Its backgrounds went with it, and their tags with them.
        TagRepository(self._s).prune()

    def save_layer_preset(self, data: dict) -> dict:
        data = _named(self._get, LayerPreset, data)
        name = _name(data, "layer preset")
        item = (
            self._get(LayerPreset, data["id"], "layer preset")
            if data.get("id")
            else LayerPreset(name=name)
        )
        item.name = name
        self._s.add(item)
        self._flush("layer preset", name)
        if "layers" in data:
            self._s.exec(delete(LayerPresetLayer).where(col(LayerPresetLayer.preset_id) == item.id))
            for position, layer in enumerate(data["layers"] or []):
                self._s.add(
                    LayerPresetLayer(
                        preset_id=item.id,
                        name=_name(layer, "layer"),
                        type=one_of(
                            layer.get("type", "parallax"), vocab.BACKGROUND_TYPES, "layer type"
                        ),
                        position=position,
                    )
                )
            self._flush("layer preset")
        return {"id": item.id}

    def remove_layer_preset(self, preset_id: str) -> None:
        self._s.delete(self._get(LayerPreset, preset_id, "layer preset"))
        self._flush("layer preset")

    def apply_layer_preset(self, area_id: str, preset_id: str) -> list[dict]:
        """One background per layer, status missing; layers the area already has are left alone."""
        self._get(Area, area_id, "area")
        self._get(LayerPreset, preset_id, "layer preset")
        have = {
            b.name
            for b in self._s.exec(select(Background).where(Background.area_id == area_id)).all()
        }
        made = []
        layers = self._s.exec(
            select(LayerPresetLayer)
            .where(LayerPresetLayer.preset_id == preset_id)
            .order_by(col(LayerPresetLayer.position))
        ).all()
        for layer in layers:
            if layer.name in have:
                continue
            item = Background(
                area_id=area_id, name=layer.name, type=layer.type, depth=layer.position
            )
            self._s.add(item)
            made.append(item)
        self._flush("background")
        # Just made, so no tags yet; the same shape the whole-catalog read gives a background.
        return [row(b, "source", self._sets, tags=[]) for b in made]

    def save_background(self, data: dict) -> dict:
        creating = not data.get("id")
        data = _named(self._get, Background, data)
        item = (
            Background(area_id=data.get("area_id") or "", name=_name(data, "background"))
            if creating
            else self._get(Background, data["id"], "background")
        )
        data["name"] = _name(data, "background")
        if "area_id" in data:
            self._get(Area, data["area_id"], "area")
        elif creating:
            raise Invalid("catalog.background_owner", "a background belongs to an area")
        _check_background_fields(data)
        before = item.status if not creating else "missing"
        self._apply(item, data, BACKGROUND_FIELDS)
        self._link_source(item, data)
        self._s.add(item)
        self._flush("background")
        self._tags("background", item.id, data.get("tags"))
        self._log("background", item.id, item.name, before, item.status)
        return {"id": item.id}

    def remove_background(self, background_id: str) -> None:
        self._s.delete(self._get(Background, background_id, "background"))
        self._s.flush()
        TagRepository(self._s).prune()

    # ---- levels -----------------------------------------------------------------------

    def _level_row(self, level: Level) -> dict:
        data = row(level)
        try:
            doc = json.loads(data.pop("doc") or "{}")
        except ValueError:
            doc = {}
        for key in ("sprites", "props", "markers", "tiles"):
            data[key] = doc.get(key) or []
        data["export"] = {
            "folder": "",
            "engine": "godot",
            "live": False,
            **(doc.get("export") or {}),
        }
        data["budget_mb"] = int(doc.get("budget_mb") or LEVEL_BUDGET_MB)
        return data

    def area(self, area_id: str) -> AreaRow | None:
        """The area ``area_id`` as the snapshot lists it, or None when there is none."""
        found = self._s.get(Area, area_id)
        return None if found is None else cast(AreaRow, row(found))

    def level(self, area_id: str) -> dict:
        """The area's level; one that was never saved answers the defaults, unsaved (``id`` null)."""
        self._get(Area, area_id, "area")
        found = self._s.exec(select(Level).where(Level.area_id == area_id)).first()
        if found is None:
            return {**self._level_row(Level(area_id=area_id)), "id": None}
        return self._level_row(found)

    def save_level(self, data: dict) -> dict:
        """Make or change an area's level: its numbers, and the lists sent (each replaced whole)."""
        area_id = str(data.get("area_id") or "")
        self._get(Area, area_id, "area")
        item = self._s.exec(select(Level).where(Level.area_id == area_id)).first() or Level(
            area_id=area_id
        )
        for key, (low, high) in LEVEL_LIMITS.items():
            if data.get(key) is not None:
                setattr(item, key, _whole_between(data[key], key, low, high))
        try:
            doc = json.loads(item.doc or "{}")
        except ValueError:
            doc = {}
        if data.get("sprites") is not None:
            doc["sprites"] = self._level_sprites(data["sprites"])
        if data.get("props") is not None:
            doc["props"] = self._level_props(data["props"])
        if data.get("markers") is not None:
            doc["markers"] = self._level_markers(data["markers"])
        if data.get("tiles") is not None:
            doc["tiles"] = self._level_tiles(area_id, data["tiles"], item.tile)
        if data.get("budget_mb") is not None:
            doc["budget_mb"] = _whole_between(data["budget_mb"], "budget_mb", 1, 65536)
        if data.get("export") is not None:
            doc["export"] = _level_export(data["export"], doc)
        item.doc = json.dumps(doc, separators=(",", ":"))
        item.updated = now()
        self._s.add(item)
        self._flush("level")
        return self._level_row(item)

    def _level_sprites(self, sprites) -> list[dict]:
        if len(sprites) > LEVEL_MAX_ITEMS:
            raise Invalid(
                "level.too_many",
                "a level holds at most {max} {things}",
                max=LEVEL_MAX_ITEMS,
                things="sprites",
            )
        out = []
        for sprite in sprites:
            # A slot removed since the page read it leaves its sprite in place, pointing at nothing.
            slot = sprite.get("animation_id") or None
            if slot is not None and self._s.get(Animation, slot) is None:
                slot = None
            try:
                scale = float(1 if sprite.get("scale") is None else sprite["scale"])
                x, y = int(sprite.get("x") or 0), int(sprite.get("y") or 0)
            except (TypeError, ValueError):
                raise Invalid(
                    "level.sprite_not_number",
                    "a sprite's x and y are whole numbers, its scale a number",
                ) from None
            if not 0.05 <= scale <= 20:
                raise Invalid(
                    "level.sprite_scale_range",
                    "a sprite's scale is between {low} and {high}",
                    low=0.05,
                    high=20,
                )
            out.append(
                {
                    "animation_id": slot,
                    "name": " ".join(str(sprite.get("name") or "").split())[:64],
                    "x": x,
                    "y": y,
                    "scale": scale,
                    "flip": bool(sprite.get("flip")),
                }
            )
        return out

    def _level_props(self, props) -> list[dict]:
        """Props as kept: a library entry's id (not checked here: the library is not the catalog's), where,
        how big, and whether they stand in front of the characters and are stood on."""
        if len(props) > LEVEL_MAX_ITEMS:
            raise Invalid(
                "level.too_many",
                "a level holds at most {max} {things}",
                max=LEVEL_MAX_ITEMS,
                things="props",
            )
        out = []
        for prop in props:
            picture = str(prop.get("picture") or "").strip() or None
            if picture is not None and len(picture) > 64:
                raise Invalid("level.prop_not_entry", "a prop's picture is a library entry's id")
            try:
                scale = float(1 if prop.get("scale") is None else prop["scale"])
                x, y = int(prop.get("x") or 0), int(prop.get("y") or 0)
            except (TypeError, ValueError):
                raise Invalid(
                    "level.prop_not_number",
                    "a prop's x and y are whole numbers, its scale a number",
                ) from None
            if not 0.01 <= scale <= 20:
                raise Invalid(
                    "level.prop_scale_range",
                    "a prop's scale is between {low} and {high}",
                    low=0.01,
                    high=20,
                )
            out.append(
                {
                    "picture": picture,
                    "name": " ".join(str(prop.get("name") or "").split())[:64],
                    "x": x,
                    "y": y,
                    "scale": scale,
                    "flip": bool(prop.get("flip")),
                    "front": bool(prop.get("front")),
                    "solid": bool(prop.get("solid")),
                }
            )
        return out

    def _level_markers(self, markers) -> list[dict]:
        if len(markers) > LEVEL_MAX_ITEMS:
            raise Invalid(
                "level.too_many",
                "a level holds at most {max} {things}",
                max=LEVEL_MAX_ITEMS,
                things="markers",
            )
        out = []
        for marker in markers:
            try:
                x, y = int(marker.get("x") or 0), int(marker.get("y") or 0)
            except (TypeError, ValueError):
                raise Invalid(
                    "level.marker_not_number", "a marker's x and y are whole numbers"
                ) from None
            out.append({"name": _name(marker, "marker")[:64], "x": x, "y": y})
        return out

    def _layer_tileset(self, layer: Sent, area_id: str) -> str | None:
        """A tileset is one of the area's tileset backgrounds; one removed since leaves the cells, drawn as nothing."""
        tileset = layer.get("tileset_id") or None
        if tileset is None:
            return None
        found = self._s.get(Background, tileset)
        if found is None:
            return None
        if found.area_id != area_id or found.type != "tileset":
            raise Invalid(
                "level.tileset_elsewhere",
                "a tile layer's tileset is a tileset background of the same area",
            )
        return tileset

    def _level_tiles(self, area_id: str, layers, tile: int) -> list[dict]:
        if len(layers) > LEVEL_MAX_TILE_LAYERS:
            raise Invalid(
                "level.too_many",
                "a level holds at most {max} {things}",
                max=LEVEL_MAX_TILE_LAYERS,
                things="tile layers",
            )
        out, total = [], 0
        for layer in layers:
            tileset = self._layer_tileset(layer, area_id)
            collision = layer.get("collision") or "none"
            if collision not in TILE_COLLISIONS:
                raise Invalid(
                    "level.collision_unknown",
                    "a tile layer's collision is one of {allowed}",
                    allowed=", ".join(TILE_COLLISIONS),
                )
            src, cells, solid = _tile_cells(layer, tile)
            total += len(cells)
            if total > LEVEL_MAX_CELLS:
                raise Invalid(
                    "level.too_many",
                    "a level holds at most {max} {things}",
                    max=LEVEL_MAX_CELLS,
                    things="painted cells",
                )
            out.append(
                {
                    "name": _name(layer, "tile layer")[:64],
                    "tileset_id": tileset,
                    "src": src,
                    "collision": collision,
                    "cells": [
                        [x, y, *cells[(x, y)]]
                        for x, y in sorted(cells, key=lambda at: (at[1], at[0]))
                    ],
                    "solid": [list(t) for t in solid if min(t) >= 0],
                }
            )
        return out

    # ---- asset types and assets -----------------------------------------------------

    def save_asset_type(self, data: dict) -> dict:
        data = _named(self._get, AssetType, data)
        name = _name(data, "asset type")
        creating = not data.get("id")
        item = (
            AssetType(name=name, position=next_position(self._s.exec(select(AssetType)).all()))
            if creating
            else self._get(AssetType, data["id"], "asset type")
        )
        item.name = name
        if "parent_id" in data:
            parent_id = data["parent_id"] or None
            if parent_id:
                self._get(AssetType, parent_id, "asset type")
                seen, cursor = {item.id}, parent_id
                while cursor:
                    if cursor in seen:
                        raise Invalid(
                            "catalog.type_under_itself", "an asset type cannot sit under itself"
                        )
                    seen.add(cursor)
                    parent = self._s.get(AssetType, cursor)
                    cursor = parent.parent_id if parent else None
            item.parent_id = parent_id
        if "default_status" in data:
            item.default_status = one_of(data["default_status"], vocab.STATUSES, "status")
        self._s.add(item)
        self._flush("asset type")
        return row(item)

    def remove_asset_type(self, type_id: str) -> None:
        # Its children go with it (the tree's cascade); the assets filed under any of them stay, untyped.
        self._s.delete(self._get(AssetType, type_id, "asset type"))
        self._flush("asset type")

    def save_asset(self, data: dict) -> dict:
        creating = not data.get("id")
        data = _named(self._get, Asset, data)
        data["name"] = _name(data, "asset")
        item = Asset(name=data["name"]) if creating else self._get(Asset, data["id"], "asset")
        if data.get("type_id"):
            kind = self._get(AssetType, data["type_id"], "asset type")
            if creating and "status" not in data:
                data["status"] = kind.default_status
        for field, allowed in (("status", vocab.STATUSES), ("priority", vocab.PRIORITIES)):
            if field in data:
                one_of(data[field], allowed, field)
        for key in ("w", "h"):
            if key in data:
                data[key] = _count(data, key)
        before = item.status if not creating else "missing"
        self._apply(item, data, ASSET_FIELDS)
        self.item_fields(item, cast("ItemFieldsSent", data))
        self._link_source(item, data)
        self._s.add(item)
        self._flush("asset", item.name)
        self._tags("asset", item.id, data.get("tags"))
        self._log("asset", item.id, item.name, before, item.status)
        return {"id": item.id}

    def remove_asset(self, asset_id: str) -> None:
        self._s.delete(self._get(Asset, asset_id, "asset"))
        self._s.flush()
        TagRepository(self._s).prune()

    # ---- history ------------------------------------------------------------------

    def history(self, kind: str, owner_id: str, limit: int = 50) -> list[dict]:
        found = self._s.exec(
            select(StatusLog)
            .where(StatusLog.owner_kind == kind, StatusLog.owner_id == owner_id)
            .order_by(col(StatusLog.at).desc(), col(StatusLog.id))
            .limit(limit)
        ).all()
        return [row(entry) for entry in found]

    # ---- auto-tag rules ---------------------------------------------------------------

    def save_tag_rule(self, data: dict) -> dict:
        """A rule's tag is read as the game's: an old spelling saves as the tag kept for it."""
        fields = tag_rules.checked(data)
        tags = TagRepository(self._s)
        before = None
        (tag_id,) = tags.resolve([fields.pop("tag")])
        item = self._get(TagRule, data["id"], "tag rule") if data.get("id") else None
        if item is None:
            last = self._s.exec(select(TagRule).order_by(col(TagRule.position).desc())).first()
            item = TagRule(position=(last.position + 1) if last else 0, tag_id=tag_id, **fields)
            self._s.add(item)
        else:
            before = item.tag_id
            for key, value in {**fields, "tag_id": tag_id}.items():
                setattr(item, key, value)
        self._flush("tag rule")
        if before is not None:
            tags.prune([before])
        return self._rule_row(item)

    def remove_tag_rule(self, rule_id: str) -> None:
        rule = self._get(TagRule, rule_id, "tag rule")
        assert isinstance(rule, TagRule)
        tag_id = rule.tag_id
        self._s.delete(rule)
        self._flush("tag rule")
        TagRepository(self._s).prune([tag_id])

    def _rule_row(self, rule: TagRule, names: Mapping[str, str] | None = None) -> Sent:
        """A rule as the page reads it: its tag by name."""
        data: Sent = row(rule)
        data.pop("tag_id", None)
        name = names.get(rule.tag_id) if names is not None else None
        if name is None:
            name = TagRepository(self._s).names([rule.tag_id]).get(rule.tag_id, "")
        return {**data, "tag": name}

    def tag_rules(self) -> list[Sent]:
        rules = self._s.exec(select(TagRule).order_by(col(TagRule.position))).all()
        names = TagRepository(self._s).names()
        return [self._rule_row(r, names) for r in rules]

    # ---- dump and restore --------------------------------------------------------------

    def dump(self) -> dict:
        """Every catalog table; the tags as ``{owner_kind, owner_id, tag}`` and the auto-tag
        rules with their tag by name, as the document has always written them."""
        tables: dict[str, list[Sent]] = {
            str(model.__tablename__): [
                item.model_dump() for item in self._s.exec(select(model)).all()
            ]
            for model in TABLES
        }
        repo = TagRepository(self._s)
        tables["tags"] = [
            {"owner_kind": kind, "owner_id": owner_id, "tag": name}
            for kind in CATALOG_KINDS
            for owner_id, names in repo.tags_of(kind).items()
            for name in names
        ]
        tables["tag_rules"] = self.tag_rules()
        return {"format": "asset-workbench-catalog", "version": DUMP_VERSION, "tables": tables}

    def restore(self, document: dict) -> None:
        """Replace everything with a dump's contents; nothing changes if any of it is wrong."""
        if not isinstance(document, dict) or document.get("format") != "asset-workbench-catalog":
            raise Invalid("catalog.dump.not_a_dump", "that is not a catalog dump")
        version = document.get("version")
        if isinstance(version, int) and version > DUMP_VERSION:
            raise Invalid("catalog.dump.newer", "that dump was made by a newer version of the app")
        tables = document.get("tables")
        if not isinstance(tables, dict):
            raise Invalid("catalog.dump.no_tables", "that dump has no tables")
        built: list[tuple[type[SQLModel], list[SQLModel]]] = []
        for model in TABLES:
            table = str(model.__tablename__)
            rows: list[SQLModel] = []
            for entry in _entries_of(tables, table):
                try:
                    # Validated: a table model made by its constructor takes any type.
                    rows.append(model.model_validate(entry))
                except ValidationError as error:
                    raise _bad_row(table, _why(error)) from None
            built.append((model, rows))
        rules, tags = _dumped_rules(tables), _dumped_tags(tables)
        # The frame sets are not in a dump; deleting the characters sets theirs to null.
        whose = self._sets.repo.keep_characters()
        self._s.exec(delete(TagRule))
        for model in reversed(TABLES):
            self._s.exec(delete(model))
        # The tables have no ORM relationships, so the unit of work cannot order the inserts:
        # a table is flushed whole before the tables that point at it.
        for _model, rows in built:
            self._s.add_all(rows)
            self._flush("catalog")
        characters = {cast(Character, c).id for c in dict(built).get(Character, [])}
        self._sets.repo.give_characters(whose, characters)
        self._restore_tags(rules, tags, dict(built))

    def _restore_tags(
        self,
        rules: list[DumpedRule],
        tags: Mapping[tuple[OwnerKind, str], list[str]],
        built: Mapping[type[SQLModel], list[SQLModel]],
    ) -> None:
        """A dump's rules and tags, their names read as the game's tags. A tag of an item the
        dump does not hold (one an old file kept after its item went) is left out."""
        repo = TagRepository(self._s)
        for rule in rules:
            (tag_id,) = repo.resolve([rule["tag"]], strict=False)
            self._s.add(
                TagRule(
                    id=rule["id"],
                    position=rule["position"],
                    field=rule["field"],
                    op=rule["op"],
                    value=rule["value"],
                    tag_id=tag_id,
                )
            )
        self._flush("catalog")
        held = {
            kind: {getattr(r, "id") for r in built.get(model, [])}  # noqa: B009
            for kind, model in (
                ("character", Character),
                ("background", Background),
                ("asset", Asset),
            )
        }
        for (kind, owner_id), names in tags.items():
            if owner_id in held[kind]:
                repo.set_tags(Owner(kind, owner_id), names, strict=False)
        repo.prune()


def _why(error: ValidationError) -> str:
    """The first thing wrong with a row, as "field: what"."""
    first = error.errors()[0]
    return f"{'.'.join(map(str, first['loc']))}: {first['msg']}"


def _bad_row(table: str, reason: str) -> Invalid:
    return Invalid(
        "catalog.dump.bad_row",
        "a {table} row in the dump is wrong: {reason}",
        table=table,
        reason=reason,
    )


class DumpedRule(TypedDict):
    """An auto-tag rule as the catalog document writes it: its tag by name."""

    id: str
    position: int
    field: str
    op: str
    value: str
    tag: str


def _entries_of(tables: Mapping[str, object], table: str) -> list[Mapping[str, object]]:
    """The rows of ``table`` in a dump, none when it has no such table (an older one's); a table
    that is there and is no list, or a row that is not an object, is refused."""
    if table not in tables:
        return []
    entries = tables[table]
    if not isinstance(entries, list):
        raise _bad_row(table, "the table is not a list")
    found: list[Mapping[str, object]] = []
    for entry in entries:
        if not isinstance(entry, Mapping):
            raise _bad_row(table, "a row is not an object")
        found.append({str(k): v for k, v in entry.items()})
    return found


def _dumped_rules(tables: Mapping[str, object]) -> list[DumpedRule]:
    """A dump's auto-tag rules, each with its tag by name."""
    found: list[DumpedRule] = []
    for entry in _entries_of(tables, "tag_rules"):
        texts = [entry.get(key) for key in ("id", "field", "op", "value", "tag")]
        position = entry.get("position")
        if not all(isinstance(t, str) for t in texts) or not isinstance(position, int):
            raise _bad_row("tag_rules", "a rule has an id, position, field, op, value and tag")
        rule_id, field, op, value, tag = (str(t) for t in texts)
        found.append(
            {
                "id": rule_id,
                "position": position,
                "field": field,
                "op": op,
                "value": value,
                "tag": tag,
            }
        )
    return found


def _dumped_tags(tables: Mapping[str, object]) -> dict[tuple[OwnerKind, str], list[str]]:
    """A dump's tags, by item."""
    found: dict[tuple[OwnerKind, str], list[str]] = defaultdict(list)
    kinds: dict[str, OwnerKind] = {kind: kind for kind in CATALOG_KINDS}
    for entry in _entries_of(tables, "tags"):
        kind, tag = kinds.get(str(entry.get("owner_kind"))), entry.get("tag")
        if kind is None or not isinstance(tag, str):
            raise _bad_row("tags", "a tag names a character, background or asset and the tag")
        found[(kind, str(entry.get("owner_id")))].append(tag)
    return found
