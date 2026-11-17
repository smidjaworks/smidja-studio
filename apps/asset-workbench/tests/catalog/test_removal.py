"""What removing a character or an area takes with it, counted before anyone is asked
(``GET /catalog/removal``): the one table the catalog and the levels place both show."""

from __future__ import annotations

import json
import urllib.error

from conftest import get_json, post_json, put_json


def _counts(rows):
    return {row["what"]: row["count"] for row in rows}


def _removal(wb, kind, item_id):
    return get_json(wb.base, f"/catalog/removal?kind={kind}&id={item_id}")


def _character(wb, name, **body):
    _, made = post_json(
        wb.base, "/catalog/characters/save", {"name": name, "role": "npc", "directions": 1, **body}
    )
    return made


def _slot(wb, character_id, kind="idle"):
    kinds = {a["name"]: a["id"] for a in get_json(wb.base, "/catalog.json")["anim_types"]}
    _, saved = post_json(
        wb.base,
        "/catalog/animations/save",
        {"character_id": character_id, "anim_type_id": kinds[kind], "direction": ""},
    )
    return saved["animations"][0]["id"]


def _step(wb, **body):
    _, quest = post_json(wb.base, "/story/quests/save", {"name": "the miller's key"})
    _, step = post_json(
        wb.base,
        "/story/steps/save",
        {"quest_id": quest["id"], "goal": "talk to the miller", **body},
    )
    return step


def test_a_character_takes_its_slots_and_scenes_and_leaves_the_story_without_it(workbench):
    tinker = _character(workbench, "Old Tinker")
    _character(workbench, "Young Tinker", variant_of=tinker["id"])
    slot = _slot(workbench, tinker["id"])
    post_json(
        workbench.base, "/catalog/scenes/save", {"character_id": tinker["id"], "name": "hammering"}
    )
    step = _step(workbench, who=[tinker["id"]])
    _, dialog = post_json(workbench.base, "/story/dialogs/save", {"step_id": step["id"]})
    for text in ("Old Tinker: Keys are for people who pay.", "old tinker: Off with you."):
        post_json(workbench.base, "/story/lines/save", {"dialog_id": dialog["id"], "text": text})
    level = post_json(workbench.base, "/levels/new", {"name": "mill yard"})[1]["area_id"]
    post_json(
        workbench.base,
        "/levels/save",
        {"area_id": level, "sprites": [{"animation_id": slot, "name": "tinker", "x": 1, "y": 2}]},
    )
    _, hammer = post_json(workbench.base, "/catalog/assets/save", {"name": "Hammer"})
    hand = {s["name"]: s["id"] for s in get_json(workbench.base, "/catalog.json")["item_slots"]}
    post_json(
        workbench.base,
        "/catalog/characters/items/save",
        {"character_id": tinker["id"], "slot_id": hand["main hand"], "asset_id": hammer["id"]},
    )
    card = {"id": "c", "kind": "character", "ref": tinker["id"], "name": "Old Tinker"}
    put_json(workbench.base, "/board/board.json", {"items": [{**card, "x": 0, "y": 0}]})

    found = _removal(workbench, "character", tinker["id"])

    assert (found["kind"], found["id"], found["name"]) == ("character", tinker["id"], "Old Tinker")
    assert _counts(found["goes"]) == {
        "animations": 1,
        "scenes": 1,
        "items": 1,
        "sounds": 0,
        "relations": 0,
    }
    assert _counts(found["loses"]) == {
        "variations": 1,
        "story_steps": 1,
        "dialog_lines": 2,
        "level_sprites": 1,
        "board_cards": 1,
    }
    # Asking removed nothing.
    assert len(get_json(workbench.base, "/catalog.json")["characters"]) == 2


def test_an_area_takes_its_level_and_what_was_placed_and_leaves_its_steps_no_place(workbench):
    area = post_json(workbench.base, "/levels/new", {"name": "Whispering Woods"})[1]["area_id"]
    post_json(
        workbench.base,
        "/catalog/backgrounds/save",
        {"area_id": area, "name": "far hills", "type": "parallax"},
    )
    backgrounds = [
        b for b in get_json(workbench.base, "/catalog.json")["backgrounds"] if b["area_id"] == area
    ]
    slot = _slot(workbench, _character(workbench, "Moss Imp")["id"])
    sprite = {"animation_id": slot, "name": "imp", "x": 300, "y": 296}
    post_json(
        workbench.base,
        "/levels/save",
        {
            "area_id": area,
            "sprites": [sprite, {**sprite, "x": 400}],
            "markers": [{"name": "spawn", "x": 32, "y": 288}],
        },
    )
    _step(workbench, area_id=area)

    found = _removal(workbench, "area", area)

    assert found["name"] == "Whispering Woods"
    assert _counts(found["goes"]) == {
        "level": 1,
        "backgrounds": len(backgrounds),
        "sprites": 2,
        "props": 0,
        "markers": 1,
        "tile_layers": 0,
    }
    assert len(backgrounds) >= 1
    assert _counts(found["loses"]) == {"story_steps": 1}


def test_an_area_never_drawn_as_a_level_has_no_level_to_lose(workbench):
    _, area = post_json(workbench.base, "/catalog/areas/save", {"name": "Moss Cave"})

    found = _removal(workbench, "area", area["id"])

    assert _counts(found["goes"])["level"] == 0 and _counts(found["loses"]) == {"story_steps": 0}


def _refused(wb, path):
    try:
        get_json(wb.base, path)
    except urllib.error.HTTPError as error:
        return error.code, json.loads(error.read())
    raise AssertionError(f"{path} was answered")


def test_an_unknown_item_or_kind_is_refused(workbench):
    status, missing = _refused(workbench, "/catalog/removal?kind=character&id=nobody")
    assert status == 404 and missing["code"] == "catalog.missing"
    status, refused = _refused(workbench, "/catalog/removal?kind=quest&id=1")
    assert status == 400 and refused["code"] == "catalog.not_one_of"
