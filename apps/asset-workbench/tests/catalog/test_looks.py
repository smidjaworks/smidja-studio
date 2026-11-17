"""A character's looks (docs/spec/catalog.md, Looks and items): the game's slots, a look's items in
them, what a look costs in animations, its routes, the migration that brought them and their
export names."""

from __future__ import annotations

import pytest
import sqlalchemy as sa
from alembic import command
from alembic.config import Config
from conftest import PerCall, get_json, post_json

from asset_workbench.catalog import coverage, seed
from asset_workbench.catalog.db import MIGRATIONS, open_engine
from asset_workbench.catalog.repository import CatalogRepository
from asset_workbench.catalog.repository.looks import look_slug
from asset_workbench.features.catalog.catalog_service import CatalogService
from asset_workbench.features.catalog.exports import game
from asset_workbench.services.catalog_database import CatalogDatabase


@pytest.fixture
def catalog(tmp_path):
    service = PerCall(
        CatalogDatabase(tmp_path / "catalog.sqlite3"),
        lambda s: CatalogService(None if s is None else CatalogRepository(s)),
    )
    yield service
    service.close()


def slots_by_name(catalog):
    return {s["name"]: s["id"] for s in catalog.snapshot()["item_slots"]}


def fox(catalog, directions=1):
    """Fox, who requires idle and walk; a staff, a cloak and a circlet; and her look."""
    types = {a["name"]: a["id"] for a in catalog.snapshot()["anim_types"]}
    template = catalog.save_template(
        {"name": "Hero", "anim_type_ids": [types["idle"], types["walk"]]}
    )
    character = catalog.save_character(
        {"name": "Snow Fox", "directions": directions, "template_id": template["id"]}
    )["id"]
    items = {
        name: catalog.save_asset({"name": name})["id"]
        for name in ("Frost staff", "Cloak", "Circlet", "Robe")
    }
    look = catalog.save_look({"character_id": character, "name": "with the frost staff"})
    return character, look["id"], items, types


def look_of(catalog, look_id):
    return next(k for k in catalog.snapshot()["looks"] if k["id"] == look_id)


# ---- the seeded lists ----------------------------------------------------------------------


def test_a_new_catalog_offers_the_slots_and_the_kinds_of_item(catalog):
    data = catalog.snapshot()

    assert [s["name"] for s in data["item_slots"]] == [
        "main hand",
        "off hand",
        "head",
        "shoulders",
        "back",
        "waist",
        "outfit",
    ]
    by_name = {s["name"]: s for s in data["item_slots"]}
    assert (by_name["main hand"]["point"], by_name["main hand"]["layer"]) == ("hand", "front")
    assert by_name["shoulders"]["layer"] == by_name["back"]["layer"] == "behind"
    assert by_name["outfit"]["drawn_only"] is True and by_name["outfit"]["point"] is None
    kinds = {t["name"]: t for t in data["asset_types"]}
    assert {kinds[n]["parent_id"] for n in ("Weapon", "Accessory", "Outfit")} == {
        kinds["Item"]["id"]
    }


def test_the_first_write_keeps_the_seeded_slot_ids_the_empty_read_showed(catalog):
    before = catalog.snapshot()["item_slots"]

    catalog.save_area({"name": "Woods"})

    assert catalog.snapshot()["item_slots"] == before


# ---- the migration ------------------------------------------------------------------------


def _config(connection):
    config = Config()
    config.set_main_option("script_location", str(MIGRATIONS))
    config.attributes["connection"] = connection
    return config


def test_the_migration_keeps_every_scene_layers_slot_and_goes_back(tmp_path):
    engine = open_engine(tmp_path / "c.sqlite3")
    try:
        with engine.begin() as connection:
            command.upgrade(_config(connection), "0024")
            idle = seed.anim_types()[0]["id"]
            for sql in (
                "INSERT INTO characters (id, name, description, role, directions, artist, license,"
                " notes, created, updated) VALUES ('c1', 'Fox', '', 'player', 1, '', '', '', 'x', 'x')",
                "INSERT INTO animations (id, character_id, anim_type_id, direction, status,"
                f" priority, notes, created, updated) VALUES ('a1', 'c1', '{idle}', '', 'planned',"
                " 'must', '', 'x', 'x')",
                "INSERT INTO scenes (id, character_id, name, status, priority, notes, created,"
                " updated) VALUES ('s1', 'c1', 'swing', 'planned', 'must', '', 'x', 'x')",
                "INSERT INTO scene_layers (id, scene_id, position, animation_id, label)"
                " VALUES ('l1', 's1', 0, 'a1', '')",
            ):
                connection.execute(sa.text(sql))
        with engine.begin() as connection:
            command.upgrade(_config(connection), "head")
        with engine.connect() as connection:
            layer = "SELECT animation_id FROM scene_layers WHERE id = 'l1'"
            assert connection.execute(sa.text(layer)).scalar() == "a1"
            assert connection.execute(sa.text("SELECT count(*) FROM item_slots")).scalar() == 7
            assert connection.execute(sa.text("SELECT count(*) FROM animations")).scalar() == 1
        with engine.begin() as connection:
            command.downgrade(_config(connection), "0024")
        with engine.connect() as connection:
            assert connection.execute(sa.text(layer)).scalar() == "a1"
            names = sa.inspect(connection).get_table_names()
            assert "character_looks" not in names and "item_slots" not in names
    finally:
        engine.dispose()


# ---- looks and their slots -----------------------------------------------------------------


def test_a_look_is_named_for_its_exports_from_its_name():
    assert look_slug("with the frost staff") == "frost-staff"
    assert look_slug("Crystal Wand!") == "crystal-wand"


def test_a_slug_another_of_her_looks_has_is_refused(catalog):
    character, _look, _items, _types = fox(catalog)

    with pytest.raises(ValueError) as refused:
        catalog.save_look({"character_id": character, "name": "frost staff"})

    assert refused.value.code == "catalog.look_slug_taken"
    other = catalog.save_character({"name": "Fire Mage"})["id"]
    assert (
        catalog.save_look({"character_id": other, "name": "frost staff"})["slug"] == "frost-staff"
    )


def test_one_look_of_hers_is_the_default(catalog):
    character, first, _items, _types = fox(catalog)
    second = catalog.save_look({"character_id": character, "name": "with a wand"})["id"]

    catalog.save_look({"id": first, "is_default": True})
    catalog.save_look({"id": second, "is_default": True})

    assert [look_of(catalog, i)["is_default"] for i in (first, second)] == [False, True]


def test_an_item_takes_its_usual_how_and_side_else_the_slots(catalog):
    _character, look, items, _types = fox(catalog)
    slots = slots_by_name(catalog)
    catalog.save_asset(
        {"id": items["Circlet"], "usually": "drawn_in", "grip": {"x": 0.5, "y": 0.9}}
    )

    catalog.save_look_slot(
        {"look_id": look, "slot_id": slots["shoulders"], "asset_id": items["Cloak"]}
    )
    catalog.save_look_slot(
        {"look_id": look, "slot_id": slots["head"], "asset_id": items["Circlet"]}
    )

    held = {f["slot_id"]: f for f in look_of(catalog, look)["slots"]}
    assert (held[slots["shoulders"]]["how"], held[slots["shoulders"]]["layer"]) == (
        "attached",
        "behind",
    )
    assert held[slots["head"]]["how"] == "drawn_in"
    circlet = next(a for a in catalog.snapshot()["assets"] if a["id"] == items["Circlet"])
    assert circlet["grip"] == {"x": 0.5, "y": 0.9} and circlet["usually"] == "drawn_in"


def test_an_outfit_is_never_attached(catalog):
    _character, look, items, _types = fox(catalog)
    outfit = slots_by_name(catalog)["outfit"]

    with pytest.raises(ValueError) as refused:
        catalog.save_look_slot(
            {"look_id": look, "slot_id": outfit, "asset_id": items["Robe"], "how": "attached"}
        )
    catalog.save_look_slot({"look_id": look, "slot_id": outfit, "asset_id": items["Robe"]})

    assert refused.value.code == "catalog.look_slot_drawn_only"
    assert look_of(catalog, look)["slots"][0]["how"] == "drawn_in"


def test_one_item_per_slot_and_none_empties_it(catalog):
    _character, look, items, _types = fox(catalog)
    hand = slots_by_name(catalog)["main hand"]

    catalog.save_look_slot({"look_id": look, "slot_id": hand, "asset_id": items["Frost staff"]})
    catalog.save_look_slot({"look_id": look, "slot_id": hand, "asset_id": items["Circlet"]})
    assert [f["asset_id"] for f in look_of(catalog, look)["slots"]] == [items["Circlet"]]
    catalog.save_look_slot({"look_id": look, "slot_id": hand})

    assert look_of(catalog, look)["slots"] == []


def test_removing_her_takes_her_looks_and_removing_an_item_empties_its_slot(catalog):
    character, look, items, types = fox(catalog)
    head = slots_by_name(catalog)["head"]
    catalog.save_look_slot(
        {"look_id": look, "slot_id": head, "asset_id": items["Circlet"], "how": "drawn_in"}
    )
    catalog.save_animation({"look_id": look, "anim_type_id": types["walk"], "status": "planned"})

    catalog.remove_asset(items["Circlet"])
    assert look_of(catalog, look)["slots"] == []
    catalog.remove_character(character)

    data = catalog.snapshot()
    assert data["looks"] == [] and data["animations"] == []


# ---- what a look costs ---------------------------------------------------------------------


def test_an_attached_look_follows_the_base_and_a_drawn_in_one_owes_each_animation(catalog):
    character, look, items, types = fox(catalog, directions=2)
    slots = slots_by_name(catalog)
    catalog.save_animation(
        {
            "character_id": character,
            "anim_type_id": types["idle"],
            "directions": None,
            "direction": "left",
            "status": "approved",
        }
    )
    catalog.save_look_slot(
        {"look_id": look, "slot_id": slots["main hand"], "asset_id": items["Frost staff"]}
    )

    row = catalog.coverage()["rows"][0]
    (attached,) = row["looks"]
    assert attached["drawn"] is False and attached["total"] == 0 and attached["attached"] == 1
    assert attached["cells"][types["idle"]]["follows"] is True
    assert attached["cells"][types["idle"]]["status"] == row["cells"][types["idle"]]["status"]
    assert not [i for i in catalog.gaps()["items"] if i["kind"] == "look_slot"]

    catalog.save_look_slot(
        {"look_id": look, "slot_id": slots["head"], "asset_id": items["Circlet"], "how": "drawn_in"}
    )
    catalog.save_animation(
        {"look_id": look, "anim_type_id": types["walk"], "direction": "left", "status": "approved"}
    )

    (drawn,) = catalog.coverage()["rows"][0]["looks"]
    assert drawn["drawn"] is True and (drawn["done"], drawn["total"]) == (1, 4)
    assert "follows" not in drawn["cells"][types["idle"]]
    owed = [i for i in catalog.gaps(f"character:{character}")["items"] if i["kind"] == "look_slot"]
    assert len(owed) == 3 and {i["look_id"] for i in owed} == {look}
    assert owed[0]["owner"] == "Snow Fox · with the frost staff"


def test_the_matrix_of_a_catalog_with_no_looks_is_as_it_was():
    data = seed.empty_catalog()

    assert coverage.coverage(data)["rows"] == []


def test_a_look_slot_is_drawn_in_her_directions(catalog):
    _character, look, _items, types = fox(catalog, directions=2)

    with pytest.raises(ValueError):
        catalog.save_animation({"look_id": look, "anim_type_id": types["walk"], "direction": "up"})


# ---- export names ---------------------------------------------------------------------------


def test_a_looks_animation_is_exported_as_the_base_and_its_slug():
    opts = {"pattern": "{character}/{animation}_{direction}", "engine": "plain"}
    animation = {"id": "a1", "anim_type_id": "t", "direction": "down", "status": "approved"}
    look = {"id": "k1", "slug": "frost-staff", "character_id": "c1"}

    row = game._row(animation, {"name": "walk"}, "Snow Fox", opts, look)
    manifest = game._manifest(
        {}, [{**row, "folder": "x", "frames": 4, "cell": [8, 8]}], {"frame_data": False}
    )

    assert row["id"] == "snow_fox/walk_down@frost-staff"
    assert row["animation"] == "walk@frost-staff"
    assert "walk@frost-staff" in manifest["snow_fox"]


# ---- over HTTP --------------------------------------------------------------------------------


def test_looks_and_slots_over_http(workbench):
    base = workbench.base
    _, character = post_json(base, "/catalog/characters/save", {"name": "Snow Fox"})
    _, staff = post_json(base, "/catalog/assets/save", {"name": "Frost staff", "slot_id": None})
    status, look = post_json(
        base,
        "/catalog/looks/save",
        {"character_id": character["id"], "name": "with the frost staff"},
    )
    assert status == 200 and look["slug"] == "frost-staff"
    data = get_json(base, "/catalog.json")
    slots = {s["name"]: s["id"] for s in data["item_slots"]}

    status, filled = post_json(
        base,
        "/catalog/looks/slots/save",
        {"look_id": look["id"], "slot_id": slots["main hand"], "asset_id": staff["id"]},
    )
    assert status == 200 and filled["filled"]["how"] == "attached"
    status, refused = post_json(
        base,
        "/catalog/looks/slots/save",
        {
            "look_id": look["id"],
            "slot_id": slots["outfit"],
            "asset_id": staff["id"],
            "how": "attached",
        },
    )
    assert status == 400 and refused["code"] == "catalog.look_slot_drawn_only"
    status, slot = post_json(base, "/catalog/item-slots/save", {"name": "tail", "point": "tail"})
    assert status == 200 and slot["layer"] == "front"
    assert post_json(base, "/catalog/item-slots/remove", {"id": slot["id"]})[0] == 200
    row = get_json(base, "/catalog/coverage.json")["rows"][0]
    assert [k["look_id"] for k in row["looks"]] == [look["id"]]
    assert post_json(base, "/catalog/looks/remove", {"id": look["id"]})[1] == {
        "removed": look["id"]
    }
    assert get_json(base, "/catalog.json")["looks"] == []


def test_give_item_puts_an_item_in_a_look_made_for_it(workbench):
    base = workbench.base
    post_json(base, "/catalog/characters/save", {"name": "Snow Fox"})
    post_json(base, "/catalog/assets/save", {"name": "Cloak"})

    status, body = post_json(
        base,
        "/agent/tools/give_item",
        {"character": "snow fox", "look": "in the cloak", "slot": "shoulders", "item": "Cloak"},
    )

    assert status == 200, body
    assert body["result"]["made"] is True and body["result"]["slug"] == "cloak"
    assert (body["result"]["how"], body["result"]["layer"]) == ("attached", "behind")
    status, missing = post_json(
        base,
        "/agent/tools/give_item",
        {"character": "nobody", "look": "x", "slot": "head", "item": "Cloak"},
    )
    assert status == 404 and missing["code"] == "look.not_found"
