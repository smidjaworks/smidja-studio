"""A frame set is a row of its game's catalog (ADR 0007): the set lists answer its id, a link
kept by id follows a rename, a removed set's links say so, and a reused name starts clean."""

from __future__ import annotations

from pathlib import Path

from conftest import get_json, make_set, post_json


def sets_by_name(base: str) -> dict[str, dict]:
    return {s["name"]: s for s in get_json(base, "/build/frames/sets")["sets"]}


def portrait_of(base: str, character_id: str) -> dict:
    (held,) = [c for c in get_json(base, "/catalog.json")["characters"] if c["id"] == character_id]
    return held["portrait"]


def fox_with_portrait(base: str, set_id: str) -> str:
    status, fox = post_json(
        base,
        "/catalog/characters/save",
        {"name": "Fox", "portrait": {"kind": "frameset", "set_id": set_id}},
    )
    assert status == 200, fox
    return fox["id"]


def test_a_listed_set_has_a_row_and_a_mirror_names_what_it_was_made_from(workbench):
    folder = Path(workbench.project)
    post_json(workbench.base, "/catalog/characters/save", {"name": "Nobody"})  # the catalog file
    make_set(folder, "walk")

    walk = sets_by_name(workbench.base)["walk"]
    status, mirrored = post_json(
        workbench.base, "/build/frames/mirror", {"name": "walk-left", "source": "walk"}
    )

    assert walk["id"] and walk["made_from_set"] is None
    assert status == 200, mirrored
    left = sets_by_name(workbench.base)["walk-left"]
    assert left["id"] not in (None, walk["id"]) and mirrored["id"] == left["id"]
    assert (left["made_from_set"], left["from"]) == (walk["id"], "walk")


def test_a_link_by_id_follows_a_rename_and_gives_the_set_its_character(workbench):
    folder = Path(workbench.project)
    post_json(workbench.base, "/catalog/characters/save", {"name": "Nobody"})
    make_set(folder, "walk")
    walk = sets_by_name(workbench.base)["walk"]
    fox = fox_with_portrait(workbench.base, walk["id"])

    status, renamed = post_json(
        workbench.base, "/build/frames/sets/walk/rename", {"to": "fox-walk"}
    )

    assert status == 200, renamed
    portrait = portrait_of(workbench.base, fox)
    assert (portrait["set_id"], portrait["ref"], portrait["ok"]) == (walk["id"], "fox-walk", True)
    assert sets_by_name(workbench.base)["fox-walk"]["character_id"] == fox


def test_a_removed_sets_links_say_removed_and_a_new_set_of_its_name_is_another(workbench):
    folder = Path(workbench.project)
    post_json(workbench.base, "/catalog/characters/save", {"name": "Nobody"})
    make_set(folder, "walk")
    old = sets_by_name(workbench.base)["walk"]["id"]
    fox = fox_with_portrait(workbench.base, old)

    status, _ = post_json(workbench.base, "/build/frames/sets/walk", {}, method="DELETE")
    make_set(folder, "walk")
    again = sets_by_name(workbench.base)["walk"]

    assert status == 200
    assert again["id"] != old and again["character_id"] is None
    portrait = portrait_of(workbench.base, fox)
    assert (portrait["set_id"], portrait["removed"], portrait["ok"]) == (old, True, False)
    status, refused = post_json(
        workbench.base,
        "/catalog/characters/save",
        {"id": fox, "portrait": {"kind": "frameset", "set_id": old}},
    )
    assert (status, refused["code"]) == (404, "frameset.removed")


def test_a_link_sent_by_name_is_kept_by_the_sets_id(workbench):
    folder = Path(workbench.project)
    post_json(workbench.base, "/catalog/characters/save", {"name": "Nobody"})
    make_set(folder, "walk")
    walk = sets_by_name(workbench.base)["walk"]

    status, fox = post_json(
        workbench.base,
        "/catalog/characters/save",
        {"name": "Fox", "portrait": {"kind": "frameset", "ref": "walk", "project": str(folder)}},
    )

    assert status == 200, fox
    assert portrait_of(workbench.base, fox["id"])["set_id"] == walk["id"]
