"""The board tools that fill the catalog (docs/spec/agent-tools.md): ``create_character``,
``add_variation``, ``tag`` and ``list_tags``, called over the routes of a real workbench as an
agent calls them; and refused on the copy a chat turn proposes to, since each writes at once."""

from __future__ import annotations

from conftest import get_json, post_json, refused

from asset_workbench.features.core.board_tools import TOOLS, Scratch, caller_on


def _call(base, name, args):
    status, body = post_json(base, f"/agent/tools/{name}", args)
    assert status == 200, body
    return body


def _character(base, character_id):
    return next(c for c in get_json(base, "/catalog.json")["characters"] if c["id"] == character_id)


def test_a_character_is_made_with_its_tags_and_a_name_held_is_refused(workbench):
    made = _call(
        workbench.base,
        "create_character",
        {"name": "Ember", "role": "npc", "description": "a fire mage", "tags": ["Fire", "mage"]},
    )
    result = made["result"]
    assert (result["name"], result["role"], result["tags"]) == ("Ember", "npc", ["fire", "mage"])
    assert f'character {result["id"]} "Ember" made (npc); tags fire, mage' == made["text"]
    kept = _character(workbench.base, result["id"])
    assert kept["description"] == "a fire mage" and kept["tags"] == ["fire", "mage"]

    status, body = post_json(workbench.base, "/agent/tools/create_character", {"name": " ember "})
    assert (status, body["code"]) == (400, "catalog.name_taken"), body
    assert len(get_json(workbench.base, "/catalog.json")["characters"]) == 1


def test_a_character_made_as_a_variation_takes_its_bases_role(workbench):
    base = _call(workbench.base, "create_character", {"name": "Fox", "role": "player"})["result"]
    made = _call(
        workbench.base, "create_character", {"name": "Ice", "role": "boss", "variant_of": "fox"}
    )["result"]
    assert (made["name"], made["role"], made["variation_of"]) == ("Fox · Ice", "player", "Fox")
    assert _character(workbench.base, made["id"])["variant_of"] == base["id"]


def test_a_variation_is_made_once_and_owns_what_it_was_given(workbench):
    _call(workbench.base, "create_character", {"name": "Snow Fox"})
    made = _call(
        workbench.base,
        "add_variation",
        {"character": "snow fox", "name": "Fire form", "own": ["Walk"]},
    )
    result = made["result"]
    assert (result["name"], result["variation_of"]) == ("Snow Fox · Fire form", "Snow Fox")
    assert result["own"] == ["walk"]
    assert "it follows Snow Fox's animations; its own walk" in made["text"]

    status, body = post_json(
        workbench.base, "/agent/tools/add_variation", {"character": "Snow Fox", "name": "fire form"}
    )
    assert (status, body["code"]) == (400, "catalog.name_taken"), body
    status, body = post_json(
        workbench.base,
        "/agent/tools/add_variation",
        {"character": "Snow Fox · Fire form", "name": "Ash"},
    )
    assert (status, body["code"]) == (400, "catalog.variation_of_variation"), body
    status, body = post_json(
        workbench.base, "/agent/tools/add_variation", {"character": "nobody", "name": "Ash"}
    )
    assert (status, body["code"]) == (404, "agent.character.missing"), body


def test_tags_are_added_and_removed_never_replaced(workbench):
    fox = _call(workbench.base, "create_character", {"name": "Fox", "tags": ["hero", "fox"]})
    _, cloak = post_json(workbench.base, "/catalog/assets/save", {"name": "Cloak"})

    done = _call(
        workbench.base,
        "tag",
        {
            "owners": [{"kind": "character", "name": "fox"}, {"kind": "asset", "id": cloak["id"]}],
            "add": ["winter"],
            "remove": ["fox"],
        },
    )
    rows = {row["kind"]: row for row in done["result"]["owners"]}
    assert rows["character"]["tags"] == ["hero", "winter"]
    assert rows["asset"] == {
        "kind": "asset",
        "id": cloak["id"],
        "name": "Cloak",
        "tags": ["winter"],
        "added": ["winter"],
    }
    assert _character(workbench.base, fox["result"]["id"])["tags"] == ["hero", "winter"]

    listed = _call(workbench.base, "list_tags", {})
    totals = {row["tag"]: row["total"] for row in listed["result"]["tags"]}
    assert totals == {"winter": 2, "hero": 1}
    assert listed["text"].splitlines()[0] == "winter · 2"


def test_a_thing_to_tag_the_game_has_not_changes_nothing(workbench):
    fox = _call(workbench.base, "create_character", {"name": "Fox"})["result"]
    owners = [{"kind": "character", "id": fox["id"]}, {"kind": "background", "name": "Cave"}]
    status, body = post_json(workbench.base, "/agent/tools/tag", {"owners": owners, "add": ["x"]})
    assert (status, body["code"]) == (404, "tags.owner_missing"), body
    assert body["params"] == {"kind": "background", "name": "Cave"}
    assert _character(workbench.base, fox["id"])["tags"] == []

    status, body = post_json(workbench.base, "/agent/tools/tag", {"owners": [{"kind": "asset"}]})
    assert (status, body["code"]) == (400, "tags.owner_unnamed"), body


class _Cast:
    """A live part with one character, enough for a name to be found before a refusal."""

    client = "test"

    def characters(self):
        return [{"id": "c1", "name": "Fox", "role": "npc", "references": [], "sheets": []}]


def test_a_proposed_turn_makes_no_character_variation_or_tag():
    caller = caller_on(Scratch(_Cast()))  # pyright: ignore[reportArgumentType] -- a fake live
    for code, tool, args in (
        ("character.ask_first", "create_character", {"name": "Ember"}),
        ("variation.ask_first", "add_variation", {"character": "Fox", "name": "Ice"}),
        ("tags.ask_first", "tag", {"owners": [{"kind": "character", "id": "c1"}], "add": ["x"]}),
    ):
        refused(code, TOOLS.call, tool, args, caller)
