"""What removing a character or an area takes with it, counted before anyone is asked
(``GET /catalog/removal``): the one table every place that removes one shows."""

from __future__ import annotations

import json
import urllib.error

from conftest import get_json, make_character, post_json, put_json


def _counts(rows):
    return {row["what"]: row["count"] for row in rows}


def _removal(wb, kind, item_id):
    return get_json(wb.base, f"/catalog/removal?kind={kind}&id={item_id}")


def _slot(wb, character_id, kind="idle"):
    kinds = {a["name"]: a["id"] for a in get_json(wb.base, "/catalog.json")["anim_types"]}
    post_json(
        wb.base,
        "/catalog/animations/save",
        {"character_id": character_id, "anim_type_id": kinds[kind], "direction": ""},
    )


def _step(wb, **body):
    _, quest = post_json(wb.base, "/story/quests/save", {"name": "the miller's key"})
    _, step = post_json(
        wb.base,
        "/story/steps/save",
        {"quest_id": quest["id"], "goal": "talk to the miller", **body},
    )
    return step


def test_a_character_takes_its_slots_and_scenes_and_leaves_the_story_without_it(workbench):
    tinker = make_character(workbench.base, "Old Tinker")
    make_character(workbench.base, "Young Tinker", variant_of=tinker["id"])
    _slot(workbench, tinker["id"])
    post_json(
        workbench.base, "/catalog/scenes/save", {"character_id": tinker["id"], "name": "hammering"}
    )
    step = _step(workbench, who=[tinker["id"]])
    _, dialog = post_json(workbench.base, "/story/dialogs/save", {"step_id": step["id"]})
    for text in ("Old Tinker: Keys are for people who pay.", "old tinker: Off with you."):
        post_json(workbench.base, "/story/lines/save", {"dialog_id": dialog["id"], "text": text})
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
        "voice_lines": 0,
        "recordings": 0,
        "made_sounds": 0,
        "sound_takes": 0,
    }
    assert _counts(found["loses"]) == {
        "variations": 1,
        "story_steps": 1,
        "dialog_lines": 2,
        "board_cards": 1,
        "borrowed_voices": 0,
    }
    # Asking removed nothing.
    assert len(get_json(workbench.base, "/catalog.json")["characters"]) == 2


def test_an_area_takes_its_backgrounds_and_leaves_its_steps_no_place(workbench):
    _, made = post_json(workbench.base, "/catalog/areas/save", {"name": "Whispering Woods"})
    area = made["id"]
    for name in ("far hills", "near trees"):
        post_json(
            workbench.base,
            "/catalog/backgrounds/save",
            {"area_id": area, "name": name, "type": "parallax"},
        )
    _step(workbench, area_id=area)

    found = _removal(workbench, "area", area)

    assert found["name"] == "Whispering Woods"
    assert _counts(found["goes"]) == {"backgrounds": 2}
    assert _counts(found["loses"]) == {"story_steps": 1}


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
