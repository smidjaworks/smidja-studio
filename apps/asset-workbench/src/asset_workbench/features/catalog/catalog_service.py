"""The catalog behind the routes: the open game's.

The file and its sessions belong to ``catalog_database.py``; this is the catalog's logic
over the repository a request was given.
"""

from __future__ import annotations

from collections.abc import Callable, Collection, Mapping
from typing import Any, NamedTuple, cast

from sprite_workbench.web.errors import Exists, Invalid, Missing

from ...catalog import coverage, seed
from ...catalog.removal import Removal, checked_kind
from ...catalog.repository import CatalogRepository
from ...catalog.repository.items import HeldRow, HeldSent, ItemSlotRow, ItemSlotSent
from ...catalog.repository.relations import RelationRow
from ...catalog.repository.sounds import SoundRow, SoundTakeRow
from ...catalog.repository.variations import NewVariation, VariationSent
from ...catalog.rows import AreaRow, Snapshot
from ...exports import handoff
from .voice_service import RecordedLine, VoiceService

# Does this link still point at something? link -> bool; the route knows the library and the frame sets.
# A slot as the catalog answers it: many keys of many kinds, read with .get.
Slot = dict[str, Any]  # pyright: ignore[reportExplicitAny] -- a row takes anything
LinkCheck = Callable[[Slot], bool]


def _with_health(data: dict, check: LinkCheck | None) -> dict:
    """Tell every link whether its target still exists; nothing is removed on its own."""
    if check is None:
        return data
    stages = getattr(check, "stages", None)

    def mark(link):
        if not link:
            return link
        marked = {**link, "ok": bool(check(link))}
        # Only a slot's frame set has stages; the others are pictures.
        found = stages(link) if stages is not None and marked["ok"] else None
        return {**marked, "stages": found} if found is not None else marked

    for key, field in (
        ("characters", "portrait"),
        ("animations", "source"),
        ("scenes", "source"),
        ("backgrounds", "source"),
        ("assets", "source"),
    ):
        for item in data[key]:
            item[field] = mark(item.get(field))
    for character in data["characters"]:
        character["references"] = [mark(link) for link in character.get("references", [])]
    for slot in data["animations"]:
        _mark_slot(slot, check)
    return data


def _mark_slot(slot: Slot, check: LinkCheck) -> None:
    """Whether a slot's sheet and animation files are still there, and what that says of its stages."""
    # A slot's own files say whether its sheet and animation stages are done, before any guess
    # from the library's provenance; one whose entry is gone is not done, and shows broken.
    stages = (slot.get("source") or {}).get("stages")
    for field, ok_key, stage in (
        ("sheet_ref", "sheet_ok", "sheet"),
        ("anim_ref", "anim_ok", "animation"),
    ):
        if slot.get(field):
            slot[ok_key] = bool(check({"kind": "library", "ref": slot[field]}))
            if stages is not None:
                stages[stage] = slot[ok_key]
    # A slot naming one of its sheet's animations is done when the sheet still carries it.
    animations = getattr(check, "animations", None)
    if slot.get("anim_name") and slot.get("sheet_ref") and animations is not None:
        names = animations(slot["sheet_ref"]) if slot.get("sheet_ok") else None
        slot["anim_name_ok"] = bool(names) and slot["anim_name"] in names
        if stages is not None:
            stages["animation"] = slot["anim_name_ok"]


class SoundsRead(NamedTuple):
    """What the catalog holds of what is heard: the sounds nobody says, their takes, and the lines;
    ``spoken`` are the tracks a voice take became, in use or not."""

    rows: list[SoundRow]
    takes: list[SoundTakeRow]
    lines: list[RecordedLine]
    spoken: Collection[str] = ()


class CatalogService:
    """The catalog over one repository, which is over the request's session.

    ``repo`` is ``None`` while there is no file and the request only reads: every read then
    answers its ``empty()``. A write is given a repository (the session made the file).
    """

    def __init__(self, repo: CatalogRepository | None) -> None:
        self._repo = repo

    def exists(self) -> bool:
        return self._repo is not None

    def _read(self, work: Callable[[CatalogRepository], object], empty: Callable[[], object]):
        """Run ``work`` on the repository; ``empty()`` stands in while there is no file yet."""
        return empty() if self._repo is None else work(self._repo)

    @property
    def _writer(self) -> CatalogRepository:
        """The repository, for a request that writes (its session made the file and will commit)."""
        if self._repo is None:
            raise RuntimeError("a write needs the writing session")
        return self._repo

    # ---- reads -----------------------------------------------------------------------

    def snapshot(self, check: LinkCheck | None = None) -> dict:
        data = self._read(lambda repo: repo.load(), seed.empty_catalog)
        return _with_health(data, check)

    def rows(self) -> Snapshot:
        """The tables of the snapshot that coverage reads, as their rows."""
        return cast(Snapshot, self.snapshot())

    def sounds(self) -> SoundsRead:
        """The game's sounds nobody says and their takes, and every line somebody does."""
        if self._repo is None:
            return SoundsRead([], [], [])
        lines = VoiceService(self._repo).recorded()
        spoken = [track for take in self._repo.takes() if (track := take["library_id"])]
        return SoundsRead(self._repo.sounds(), self._repo.sound_takes(), lines, spoken)

    def coverage(self) -> coverage.Coverage:
        return coverage.coverage(self.rows())

    def gaps(
        self, scope: str = "project", priority: str | None = None, statuses: list[str] | None = None
    ) -> coverage.Listing:
        return coverage.listing(self.rows(), scope, priority, statuses)

    def summary(self, loaded: dict[str, object] | None = None) -> coverage.Summary:
        """The numbers of ``loaded``, a snapshot already read; read now without one."""
        return coverage.summary(self.rows() if loaded is None else cast(Snapshot, loaded))

    def history(self, kind: str, owner_id: str) -> list[dict]:
        return self._read(lambda repo: repo.history(kind, owner_id), list)

    def export(self, title: str, fmt: str, group: str, include: str, scope: str) -> tuple[str, str]:
        """The hand-off as (text, file extension)."""
        if fmt not in ("md", "csv"):
            raise Invalid("catalog.export.format_unknown", "format is md or csv")
        if group not in ("character", "area", "none"):
            raise Invalid("catalog.export.group_unknown", "group is character, area or none")
        if include not in ("gaps", "all"):
            raise Invalid("catalog.export.include_unknown", "include is gaps or all")
        data = self.rows()
        listing = coverage.listing(data, scope, include_done=include == "all")
        if fmt == "csv":
            return handoff.to_csv(listing), "csv"
        directions = {c["id"]: c["directions"] for c in data["characters"]}
        return handoff.to_markdown(title, listing, directions, group), "md"

    def dump(self) -> dict:
        return self._read(
            lambda repo: repo.dump(),
            lambda: {"format": "asset-workbench-catalog", "version": 1, "tables": {}},
        )

    def has_content(self) -> bool:
        return self._read(lambda repo: not repo.is_empty(), lambda: False)

    # ---- writes: the dump ----------------------------------------------------------------

    def restore(self, document: dict, *, overwrite: bool = False) -> None:
        """Replace the catalog with a dump. Refused while there is anything to lose, unless told to."""
        if not overwrite and self.has_content():
            raise Exists(
                "catalog.has_content",
                "the catalog already has content; replace it only when asked to",
            )
        self._writer.restore(document)

    # ---- writes: what the page saves and removes ------------------------------------------
    # Each takes what the page sent (a save with an ``id`` updates and keeps every field it
    # does not mention; without one it creates) and answers what the repository answers.

    def save_anim_type(self, data: dict) -> dict:
        return self._writer.save_anim_type(data)

    def remove_anim_type(self, anim_type_id: str) -> None:
        self._writer.remove_anim_type(anim_type_id)

    def reorder_anim_types(self, ids: list[str]) -> None:
        self._writer.reorder_anim_types(ids)

    def save_game(self, data: dict) -> dict:
        return self._writer.save_game(data)

    def save_template(self, data: dict) -> dict:
        return self._writer.save_template(data)

    def remove_template(self, template_id: str) -> None:
        self._writer.remove_template(template_id)

    def save_character(self, data: dict) -> dict:
        return self._writer.save_character(data)

    def add_references(self, character_id: str, links: list[dict]) -> int:
        return self._writer.add_references(character_id, links)

    def update_refs(
        self, character_id: str, ids: list[str], role: str | None, caption: str | None
    ) -> int:
        return self._writer.update_refs(character_id, ids, role, caption)

    def remove_refs(self, character_id: str, ids: list[str]) -> int:
        return self._writer.remove_refs(character_id, ids)

    def add_board(self, character_id: str, link: Mapping[str, object]) -> int:
        return self._writer.add_board(character_id, link)

    def remove_board(self, character_id: str, project: str, board_id: str) -> int:
        return self._writer.remove_board(character_id, project, board_id)

    def removal(self, kind: str, item_id: str, cards: Callable[[str], int]) -> Removal:
        """What removing the character or the area ``item_id`` takes with it and leaves without
        it, for every place that asks before removing one. ``cards`` counts a character's cards
        on the game's boards, which the catalog does not hold."""
        if self._repo is None:
            raise Missing("catalog.missing", "no such {what}", what=checked_kind(kind))
        found = self._repo.removal(kind, item_id)
        if kind == "character":
            found["loses"].append({"what": "board_cards", "count": cards(item_id)})
        return found

    def remove_character(self, character_id: str) -> None:
        self._writer.remove_character(character_id)

    def save_character_relation(self, data: Mapping[str, object]) -> RelationRow:
        """A tie between two characters, made or changed (``catalog/repository/relations.py``)."""
        return self._writer.save_character_relation(data)

    def relate_characters(self, data: Mapping[str, object]) -> RelationRow:
        """A tie made, or the one the two already have changed: the tie from one to the other, or
        the one back when it holds both ways. What a model calls, since it cannot know the id."""
        ends = (str(data.get("from_id") or ""), str(data.get("to_id") or ""))
        found = self._writer.tie_of(*ends, both_ways=bool(data.get("mutual")))
        if found is None:
            return self._writer.save_character_relation(data)
        ends = {"from_id": found.from_id, "to_id": found.to_id}
        return self._writer.save_character_relation({**data, **ends, "id": found.id})

    def remove_character_relation(self, relation_id: str) -> None:
        self._writer.remove_character_relation(relation_id)

    def apply_template(
        self, character_id: str, template_id: str | None, clear_overrides: bool
    ) -> None:
        self._writer.apply_template(character_id, template_id, clear_overrides)

    def set_requirement(self, character_id: str, anim_type_id: str, mode: str) -> None:
        self._writer.set_requirement(character_id, anim_type_id, mode)

    def save_animation(self, data: dict) -> dict:
        return self._writer.save_animation(data)

    def save_animations(self, data: dict, directions: list[str]) -> list[dict]:
        """The same change for each direction (a whole cell)."""
        return self._writer.save_animations(data, directions)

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
        return self._writer.assign(
            owner,
            anim_type_id,
            directions,
            field,
            entry_id,
            found,
            replace=replace,
            anim_name=anim_name,
        )

    def remove_animation(self, animation_id: str) -> None:
        self._writer.remove_animation(animation_id)

    def save_scene(self, data: dict) -> dict:
        return self._writer.save_scene(data)

    def remove_scene(self, scene_id: str) -> None:
        self._writer.remove_scene(scene_id)

    def save_area(self, data: dict) -> dict:
        return self._writer.save_area(data)

    def remove_area(self, area_id: str) -> None:
        self._writer.remove_area(area_id)

    def save_layer_preset(self, data: dict) -> dict:
        return self._writer.save_layer_preset(data)

    def remove_layer_preset(self, preset_id: str) -> None:
        self._writer.remove_layer_preset(preset_id)

    def apply_layer_preset(self, area_id: str, preset_id: str) -> list[dict]:
        return self._writer.apply_layer_preset(area_id, preset_id)

    def save_tag_rule(self, data: dict) -> dict:
        return self._writer.save_tag_rule(data)

    def remove_tag_rule(self, rule_id: str) -> None:
        self._writer.remove_tag_rule(rule_id)

    def tag_rules(self) -> list[dict]:
        return self._read(lambda repo: repo.tag_rules(), list)

    def save_background(self, data: dict) -> dict:
        return self._writer.save_background(data)

    def remove_background(self, background_id: str) -> None:
        self._writer.remove_background(background_id)

    def area(self, area_id: str) -> AreaRow:
        """The area ``area_id``; ``catalog.area_missing`` when there is none."""
        found = self._read(lambda repo: repo.area(area_id), lambda: None)
        if found is None:
            raise Missing("catalog.area_missing", "no such area")
        return cast(AreaRow, found)

    def level(self, area_id: str) -> dict:
        def missing():
            raise Missing("catalog.area_missing", "no such area")

        return self._read(lambda repo: repo.level(area_id), missing)

    def save_level(self, data: dict) -> dict:
        return self._writer.save_level(data)

    # ---- the story -------------------------------------------------------------------

    def save_act(self, data: dict) -> dict:
        return self._writer.save_act(data)

    def remove_act(self, act_id: str) -> None:
        self._writer.remove_act(act_id)

    def reorder_acts(self, ids: list[str]) -> None:
        self._writer.reorder_acts(ids)

    def save_quest(self, data: dict) -> dict:
        return self._writer.save_quest(data)

    def remove_quest(self, quest_id: str) -> None:
        self._writer.remove_quest(quest_id)

    def reorder_quests(self, act_id: str, ids: list[str]) -> None:
        self._writer.reorder_quests(act_id, ids)

    def save_step(self, data: dict) -> dict:
        return self._writer.save_step(data)

    def remove_step(self, step_id: str) -> None:
        self._writer.remove_step(step_id)

    def reorder_steps(self, quest_id: str, ids: list[str]) -> None:
        self._writer.reorder_steps(quest_id, ids)

    def save_relation(self, data: dict) -> dict:
        return self._writer.save_relation(data)

    def remove_relation(self, relation_id: str) -> None:
        self._writer.remove_relation(relation_id)

    def save_dialog(self, data: dict) -> dict:
        return self._writer.save_dialog(data)

    def remove_dialog(self, dialog_id: str) -> None:
        self._writer.remove_dialog(dialog_id)

    def save_line(self, data: dict) -> dict:
        return self._writer.save_line(data)

    def remove_line(self, line_id: str) -> None:
        self._writer.remove_line(line_id)

    def reorder_lines(self, dialog_id: str, ids: list[str]) -> None:
        self._writer.reorder_lines(dialog_id, ids)

    def save_asset_type(self, data: dict) -> dict:
        return self._writer.save_asset_type(data)

    def remove_asset_type(self, type_id: str) -> None:
        self._writer.remove_asset_type(type_id)

    def save_asset(self, data: dict) -> dict:
        return self._writer.save_asset(data)

    def remove_asset(self, asset_id: str) -> None:
        self._writer.remove_asset(asset_id)

    # ---- writes: the game's slots, a character's items and variations ----------------------

    def save_item_slot(self, data: ItemSlotSent) -> ItemSlotRow:
        return self._writer.save_item_slot(data)

    def remove_item_slot(self, slot_id: str) -> None:
        self._writer.remove_item_slot(slot_id)

    def save_character_item(self, data: HeldSent) -> HeldRow | None:
        return self._writer.save_character_item(data)

    def make_variation(self, data: VariationSent) -> NewVariation:
        return self._writer.make_variation(data)
